import * as crypto from 'node:crypto';
import * as admin from 'firebase-admin';
import { HttpsError, CallableRequest } from 'firebase-functions/v2/https';

export type AdminRole = 'super_admin' | 'system_admin';
export type AdminStatus = 'active' | 'suspended';

export const SYSTEM_ADMIN_DEFAULT_PERMISSIONS = [
  'review_verifications',
  'review_vendor_applications',
] as const;

/**
 * Confidential review permissions strictly reserved for authorized System Admins.
 * Super Admins must never gain unrestricted access to KYC documents, biometrics,
 * residential/contact PII, or vendor TIN/bank details.
 */
export const CONFIDENTIAL_REVIEW_PERMISSIONS = new Set<string>([
  'review_verifications',
  'review_vendor_applications',
]);

export interface VerifiedAdminContext {
  uid: string;
  email: string;
  firstName: string;
  surname: string;
  role: AdminRole;
  status: AdminStatus;
  permissions: string[];
}

export interface AdminAuthOptions {
  requiredRole?: AdminRole;
  requiredPermission?: string;
}

/**
 * Reusable backend authorization helper that validates:
 * 1. Firebase Auth identity token
 * 2. Custom claims (`adminRole`)
 * 3. Live Firestore `administrators/{uid}` record (`status === 'active'` & matching role)
 * 4. Optional role and permission requirements
 */
export async function requireAuthorizedAdmin(
  app: admin.app.App,
  request: CallableRequest<unknown>,
  options: AdminAuthOptions = {},
): Promise<VerifiedAdminContext> {
  if (!request.auth) {
    throw new HttpsError('unauthenticated', 'Administrator authentication is required.');
  }

  const uid = request.auth.uid;
  const tokenClaims = request.auth.token as Record<string, unknown>;
  const claimRole = tokenClaims.adminRole;

  if (claimRole !== 'super_admin' && claimRole !== 'system_admin') {
    throw new HttpsError(
      'permission-denied',
      'Administrator privileges are required for this operation.',
    );
  }

  const db = app.firestore();
  const adminSnap = await db.collection('administrators').doc(uid).get();
  if (!adminSnap.exists) {
    throw new HttpsError(
      'permission-denied',
      'Administrator record not found.',
    );
  }

  const data = adminSnap.data()!;
  const recordRole = data.role as AdminRole | undefined;
  const recordStatus = data.status as AdminStatus | undefined;
  const permissions = Array.isArray(data.permissions)
    ? data.permissions.filter((p): p is string => typeof p === 'string')
    : [];

  if (recordStatus !== 'active') {
    throw new HttpsError(
      'permission-denied',
      'Your administrator account is currently suspended.',
    );
  }

  if (recordRole !== claimRole) {
    throw new HttpsError(
      'permission-denied',
      'Administrator role mismatch detected.',
    );
  }

  if (options.requiredRole && recordRole !== options.requiredRole) {
    throw new HttpsError(
      'permission-denied',
      `This operation requires ${options.requiredRole} privileges.`,
    );
  }

  if (options.requiredPermission) {
    if (
      recordRole === 'super_admin' &&
      CONFIDENTIAL_REVIEW_PERMISSIONS.has(options.requiredPermission)
    ) {
      throw new HttpsError(
        'permission-denied',
        'Super Admins cannot access confidential customer verification or vendor review documents.',
      );
    }

    if (!permissions.includes(options.requiredPermission)) {
      throw new HttpsError(
        'permission-denied',
        `Missing required administrative permission: ${options.requiredPermission}.`,
      );
    }
  }

  return {
    uid,
    email: String(data.email ?? request.auth.token.email ?? ''),
    firstName: String(data.firstName ?? ''),
    surname: String(data.surname ?? ''),
    role: recordRole,
    status: recordStatus,
    permissions,
  };
}

export function hashInvitationToken(rawToken: string): string {
  return crypto.createHash('sha256').update(rawToken.trim(), 'utf8').digest('hex');
}

export function generateSecureInvitationToken(): string {
  return crypto.randomBytes(32).toString('base64url');
}
