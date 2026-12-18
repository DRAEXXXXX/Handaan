import * as crypto from 'node:crypto';
import * as admin from 'firebase-admin';
import { HttpsError, onCall } from 'firebase-functions/v2/https';
import {
  generateSecureInvitationToken,
  hashInvitationToken,
  requireAuthorizedAdmin,
  SYSTEM_ADMIN_DEFAULT_PERMISSIONS,
} from '../security/admin_auth';
import { AdminAuditService } from '../services/admin_audit_service';

const EMAIL_REGEX = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const INVITATION_TTL_MS = 48 * 60 * 60 * 1000;

function requireString(val: unknown, field: string, maxLen = 150): string {
  if (typeof val !== 'string' || val.trim().length === 0) {
    throw new HttpsError('invalid-argument', `${field} is required.`);
  }
  const trimmed = val.trim();
  if (trimmed.length > maxLen) {
    throw new HttpsError('invalid-argument', `${field} exceeds maximum length.`);
  }
  return trimmed;
}

export function buildAdminManagementFunctions(app: admin.app.App) {
  const db = app.firestore();
  const auth = app.auth();
  const audit = new AdminAuditService(db);

  /**
   * Super Admin only: creates a time-limited, email-bound System Admin invitation.
   */
  const createAdminInvitation = onCall(async (request) => {
    const caller = await requireAuthorizedAdmin(app, request, {
      requiredRole: 'super_admin',
    });

    const data = (request.data ?? {}) as Record<string, unknown>;
    const firstName = requireString(data.firstName, 'First Name', 100);
    const surname = requireString(data.surname, 'Surname', 100);
    const email = requireString(data.email, 'Email Address', 254).toLowerCase();

    if (!EMAIL_REGEX.test(email)) {
      throw new HttpsError('invalid-argument', 'Enter a valid email address.');
    }

    // Check if email already has a Firebase Auth account
    try {
      await auth.getUserByEmail(email);
      throw new HttpsError(
        'already-exists',
        'An account with this email address already exists.',
      );
    } catch (err: unknown) {
      if (err instanceof HttpsError) throw err;
      const code = (err as { code?: string }).code;
      if (code !== 'auth/user-not-found') {
        throw new HttpsError('internal', 'Unable to verify email availability.');
      }
    }

    // Check for an active pending invitation for the same email
    const existingInvites = await db
      .collection('admin_invitations')
      .where('email', '==', email)
      .where('status', '==', 'pending')
      .limit(1)
      .get();

    if (!existingInvites.empty) {
      const activeDoc = existingInvites.docs[0].data();
      const expiresAt = (activeDoc.expiresAt as admin.firestore.Timestamp | undefined)?.toMillis() ?? 0;
      if (Date.now() < expiresAt) {
        throw new HttpsError(
          'already-exists',
          'A pending administrative invitation already exists for this email.',
        );
      }
    }

    const invitationId = crypto.randomUUID();
    const rawToken = generateSecureInvitationToken();
    const tokenHash = hashInvitationToken(rawToken);
    const expiresAtMs = Date.now() + INVITATION_TTL_MS;

    const requestedPermissions = Array.isArray(data.permissions)
      ? data.permissions.filter(
          (p): p is string =>
            typeof p === 'string' &&
            (SYSTEM_ADMIN_DEFAULT_PERMISSIONS as readonly string[]).includes(p),
        )
      : [...SYSTEM_ADMIN_DEFAULT_PERMISSIONS];

    const permissions =
      requestedPermissions.length > 0
        ? requestedPermissions
        : [...SYSTEM_ADMIN_DEFAULT_PERMISSIONS];

    await db.collection('admin_invitations').doc(invitationId).set({
      invitationId,
      firstName,
      surname,
      email,
      role: 'system_admin',
      permissions,
      tokenHash,
      status: 'pending',
      invitedByUid: caller.uid,
      expiresAt: admin.firestore.Timestamp.fromMillis(expiresAtMs),
      createdAt: admin.firestore.FieldValue.serverTimestamp(),
      updatedAt: admin.firestore.FieldValue.serverTimestamp(),
    });

    await audit.record({
      actingAdminUid: caller.uid,
      actingAdminRole: caller.role,
      actionPerformed: 'ADMIN_INVITATION_CREATED',
      targetRecordId: invitationId,
      targetRecordType: 'admin_invitation',
      previousStatus: 'none',
      newStatus: 'pending',
      reason: `Invited ${email} as system_admin`,
    });

    return {
      invitationId,
      email,
      role: 'system_admin',
      status: 'pending',
      expiresAtMs,
      setupToken: rawToken,
    };
  });

  /**
   * Accepts a valid, unexpired, email-bound System Admin invitation,
   * sets the user's password via Firebase Admin SDK, assigns the `system_admin`
   * custom claim, and creates the active `administrators/{uid}` record.
   */
  const acceptAdminInvitation = onCall(async (request) => {
    const data = (request.data ?? {}) as Record<string, unknown>;
    const invitationId = requireString(data.invitationId, 'Invitation ID', 128);
    const email = requireString(data.email, 'Email Address', 254).toLowerCase();
    const setupToken = requireString(data.setupToken, 'Setup Token', 256);
    const password = typeof data.password === 'string' ? data.password : '';

    if (password.length < 10) {
      throw new HttpsError(
        'invalid-argument',
        'Administrator password must be at least 10 characters long.',
      );
    }

    const inviteRef = db.collection('admin_invitations').doc(invitationId);
    const inviteSnap = await inviteRef.get();
    if (!inviteSnap.exists) {
      throw new HttpsError('not-found', 'Invitation not found.');
    }

    const invite = inviteSnap.data()!;
    if (invite.status !== 'pending') {
      throw new HttpsError(
        'failed-precondition',
        `This invitation has already been ${invite.status}.`,
      );
    }

    if (String(invite.email).toLowerCase() !== email) {
      throw new HttpsError(
        'permission-denied',
        'Invitation email does not match the bound recipient.',
      );
    }

    const expiresAt = (invite.expiresAt as admin.firestore.Timestamp).toMillis();
    if (Date.now() > expiresAt) {
      await inviteRef.update({
        status: 'expired',
        updatedAt: admin.firestore.FieldValue.serverTimestamp(),
      });
      throw new HttpsError('deadline-exceeded', 'This invitation has expired.');
    }

    const providedHash = hashInvitationToken(setupToken);
    const expectedHash = String(invite.tokenHash ?? '');
    const hashMatches =
      providedHash.length === expectedHash.length &&
      crypto.timingSafeEqual(
        Buffer.from(providedHash, 'hex'),
        Buffer.from(expectedHash, 'hex'),
      );

    if (!hashMatches) {
      throw new HttpsError('permission-denied', 'Invalid invitation setup token.');
    }

    // Create Firebase Auth user only after invitation verification
    const userRecord = await auth.createUser({
      email,
      password,
      displayName: `${invite.firstName} ${invite.surname}`.trim(),
      emailVerified: true,
    });

    const uid = userRecord.uid;
    try {
      await auth.setCustomUserClaims(uid, {
        adminRole: 'system_admin',
      });

      await db.runTransaction(async (tx) => {
        const freshInvite = await tx.get(inviteRef);
        if (!freshInvite.exists || freshInvite.data()?.status !== 'pending') {
          throw new HttpsError(
            'failed-precondition',
            'Invitation is no longer available.',
          );
        }

        tx.set(db.collection('administrators').doc(uid), {
          uid,
          firstName: invite.firstName,
          surname: invite.surname,
          email,
          role: 'system_admin',
          status: 'active',
          permissions: invite.permissions ?? [...SYSTEM_ADMIN_DEFAULT_PERMISSIONS],
          invitedByUid: invite.invitedByUid,
          createdAt: admin.firestore.FieldValue.serverTimestamp(),
          updatedAt: admin.firestore.FieldValue.serverTimestamp(),
        });

        tx.update(inviteRef, {
          status: 'accepted',
          acceptedUid: uid,
          acceptedAt: admin.firestore.FieldValue.serverTimestamp(),
          updatedAt: admin.firestore.FieldValue.serverTimestamp(),
        });
      });
    } catch (err) {
      await auth.deleteUser(uid).catch(() => undefined);
      if (err instanceof HttpsError) throw err;
      throw new HttpsError('internal', 'Unable to activate administrator account.');
    }

    await audit.record({
      actingAdminUid: uid,
      actingAdminRole: 'system_admin',
      actionPerformed: 'ADMIN_INVITATION_ACCEPTED',
      targetRecordId: invitationId,
      targetRecordType: 'admin_invitation',
      previousStatus: 'pending',
      newStatus: 'accepted',
      reason: `System Admin account activated for ${email}`,
    });

    return {
      uid,
      email,
      role: 'system_admin',
      status: 'active',
    };
  });

  /**
   * Super Admin only: cancels a pending System Admin invitation.
   */
  const cancelAdminInvitation = onCall(async (request) => {
    const caller = await requireAuthorizedAdmin(app, request, {
      requiredRole: 'super_admin',
    });

    const data = (request.data ?? {}) as Record<string, unknown>;
    const invitationId = requireString(data.invitationId, 'Invitation ID', 128);
    const reason =
      typeof data.reason === 'string' && data.reason.trim().length > 0
        ? data.reason.trim()
        : 'Cancelled by Super Admin';

    const inviteRef = db.collection('admin_invitations').doc(invitationId);
    const snap = await inviteRef.get();
    if (!snap.exists) {
      throw new HttpsError('not-found', 'Invitation not found.');
    }

    const previousStatus = String(snap.data()!.status ?? 'unknown');
    if (previousStatus !== 'pending') {
      throw new HttpsError(
        'failed-precondition',
        `Cannot cancel an invitation with status "${previousStatus}".`,
      );
    }

    await inviteRef.update({
      status: 'cancelled',
      cancelledByUid: caller.uid,
      updatedAt: admin.firestore.FieldValue.serverTimestamp(),
    });

    await audit.record({
      actingAdminUid: caller.uid,
      actingAdminRole: caller.role,
      actionPerformed: 'ADMIN_INVITATION_CANCELLED',
      targetRecordId: invitationId,
      targetRecordType: 'admin_invitation',
      previousStatus,
      newStatus: 'cancelled',
      reason,
    });

    return { invitationId, status: 'cancelled' };
  });

  /**
   * Super Admin only: lists administrator accounts and invitations.
   */
  const getAdminAccounts = onCall(async (request) => {
    await requireAuthorizedAdmin(app, request, {
      requiredRole: 'super_admin',
    });

    const [adminsSnap, invitesSnap] = await Promise.all([
      db.collection('administrators').orderBy('createdAt', 'desc').get(),
      db.collection('admin_invitations').orderBy('createdAt', 'desc').get(),
    ]);

    const administrators = adminsSnap.docs.map((doc) => {
      const d = doc.data();
      return {
        uid: d.uid ?? doc.id,
        firstName: d.firstName ?? '',
        surname: d.surname ?? '',
        email: d.email ?? '',
        role: d.role ?? 'system_admin',
        status: d.status ?? 'active',
        permissions: d.permissions ?? [],
        createdAtMs: d.createdAt?.toMillis?.() ?? null,
        updatedAtMs: d.updatedAt?.toMillis?.() ?? null,
      };
    });

    const invitations = invitesSnap.docs.map((doc) => {
      const d = doc.data();
      return {
        invitationId: d.invitationId ?? doc.id,
        firstName: d.firstName ?? '',
        surname: d.surname ?? '',
        email: d.email ?? '',
        role: d.role ?? 'system_admin',
        status: d.status ?? 'pending',
        permissions: d.permissions ?? [],
        invitedByUid: d.invitedByUid ?? '',
        expiresAtMs: d.expiresAt?.toMillis?.() ?? null,
        createdAtMs: d.createdAt?.toMillis?.() ?? null,
      };
    });

    return { administrators, invitations };
  });

  /**
   * Super Admin only: suspends or reactivates a System Admin account.
   */
  const updateAdminStatus = onCall(async (request) => {
    const caller = await requireAuthorizedAdmin(app, request, {
      requiredRole: 'super_admin',
    });

    const data = (request.data ?? {}) as Record<string, unknown>;
    const targetUid = requireString(data.targetUid, 'Target Administrator UID', 128);
    const newStatus = requireString(data.status, 'Account Status', 32);
    const reason = requireString(data.reason ?? 'Status updated by Super Admin', 'Reason', 500);

    if (newStatus !== 'active' && newStatus !== 'suspended') {
      throw new HttpsError(
        'invalid-argument',
        'Status must be either "active" or "suspended".',
      );
    }

    if (targetUid === caller.uid) {
      throw new HttpsError(
        'failed-precondition',
        'Administrators cannot suspend or modify their own account status.',
      );
    }

    const adminRef = db.collection('administrators').doc(targetUid);
    const snap = await adminRef.get();
    if (!snap.exists) {
      throw new HttpsError('not-found', 'Administrator account not found.');
    }

    const target = snap.data()!;
    if (target.role === 'super_admin') {
      throw new HttpsError(
        'permission-denied',
        'Super Admin account status cannot be modified via this operation.',
      );
    }

    const previousStatus = String(target.status ?? 'active');
    if (previousStatus === newStatus) {
      return { uid: targetUid, status: newStatus };
    }

    await adminRef.update({
      status: newStatus,
      updatedByUid: caller.uid,
      updatedAt: admin.firestore.FieldValue.serverTimestamp(),
    });

    if (newStatus === 'suspended') {
      await auth.revokeRefreshTokens(targetUid);
      await auth.updateUser(targetUid, { disabled: true });
    } else {
      await auth.updateUser(targetUid, { disabled: false });
    }

    await audit.record({
      actingAdminUid: caller.uid,
      actingAdminRole: caller.role,
      actionPerformed:
        newStatus === 'suspended' ? 'ADMIN_SUSPENDED' : 'ADMIN_REACTIVATED',
      targetRecordId: targetUid,
      targetRecordType: 'administrator',
      previousStatus,
      newStatus,
      reason,
    });

    return { uid: targetUid, status: newStatus };
  });

  /**
   * Retrieves administrative audit logs scoped by role.
   * Super Admin sees all audit logs; System Admin sees logs for their own actions.
   */
  const getAdminAuditLogs = onCall(async (request) => {
    const caller = await requireAuthorizedAdmin(app, request);
    const data = (request.data ?? {}) as Record<string, unknown>;
    const limit = Math.min(Math.max(Number(data.limit ?? 50), 1), 200);

    let query: admin.firestore.Query<admin.firestore.DocumentData> = db
      .collection('admin_audit_logs')
      .orderBy('timestamp', 'desc');

    if (caller.role !== 'super_admin') {
      query = query.where('actingAdminUid', '==', caller.uid);
    }

    const snap = await query.limit(limit).get();
    const logs = snap.docs.map((doc) => {
      const d = doc.data();
      return {
        auditLogId: d.auditLogId ?? doc.id,
        actingAdminUid: d.actingAdminUid ?? '',
        actingAdminRole: d.actingAdminRole ?? '',
        actionPerformed: d.actionPerformed ?? '',
        targetRecordId: d.targetRecordId ?? '',
        targetRecordType: d.targetRecordType ?? '',
        previousStatus: d.previousStatus ?? '',
        newStatus: d.newStatus ?? '',
        reason: d.reason ?? '',
        timestampMs: d.timestamp?.toMillis?.() ?? null,
      };
    });

    return { logs };
  });

  return {
    createAdminInvitation,
    acceptAdminInvitation,
    cancelAdminInvitation,
    getAdminAccounts,
    updateAdminStatus,
    getAdminAuditLogs,
  };
}
