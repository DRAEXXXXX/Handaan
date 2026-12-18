import * as admin from 'firebase-admin';
import { HttpsError, onCall } from 'firebase-functions/v2/https';
import { requireAuthorizedAdmin } from '../security/admin_auth';
import {
  EncryptedPayload,
  EnvelopeEncryptionService,
} from '../security/kms_encryption';
import { AdminAuditService } from '../services/admin_audit_service';

const ALLOWED_REVIEW_STATUSES = [
  'submitted',
  'under_review',
  'approved',
  'rejected',
  'requires_additional_information',
] as const;

type ReviewDecisionAction =
  | 'mark_under_review'
  | 'approve'
  | 'reject'
  | 'request_additional_info';

function requireString(val: unknown, field: string, maxLen = 500): string {
  if (typeof val !== 'string' || val.trim().length === 0) {
    throw new HttpsError('invalid-argument', `${field} is required.`);
  }
  const trimmed = val.trim();
  if (trimmed.length > maxLen) {
    throw new HttpsError('invalid-argument', `${field} exceeds maximum length.`);
  }
  return trimmed;
}

function isEncryptedPayload(val: unknown): val is EncryptedPayload {
  return (
    Boolean(val) &&
    typeof val === 'object' &&
    (val as Record<string, unknown>).alg === 'AES-256-GCM' &&
    typeof (val as Record<string, unknown>).ciphertext === 'string'
  );
}

async function decryptIfEncrypted(
  encryption: EnvelopeEncryptionService,
  val: unknown,
): Promise<string> {
  if (typeof val === 'string') return val;
  if (isEncryptedPayload(val)) {
    return encryption.decryptString(val);
  }
  return '';
}

async function resolveAuthorizedDocumentAccess(
  app: admin.app.App,
  ref: unknown,
): Promise<Record<string, unknown> | null> {
  if (!ref || typeof ref !== 'object') return null;
  const r = ref as Record<string, unknown>;
  const fileName = String(r.fileName ?? '');
  const storagePath = String(r.storagePath ?? '');
  const sizeBytes = Number(r.sizeBytes ?? 0);

  if (!storagePath) return null;

  // Cloudinary URL stored directly
  if (storagePath.startsWith('https://')) {
    return {
      fileName,
      sizeBytes,
      accessUrl: storagePath,
      expiresAtMs: Date.now() + 10 * 60 * 1000,
    };
  }

  // Firebase Cloud Storage path -> issue short-lived V4 signed URL (10 minutes)
  try {
    const expiresAtMs = Date.now() + 10 * 60 * 1000;
    const [signedUrl] = await app
      .storage()
      .bucket()
      .file(storagePath)
      .getSignedUrl({
        action: 'read',
        expires: expiresAtMs,
      });
    return {
      fileName,
      sizeBytes,
      accessUrl: signedUrl,
      expiresAtMs,
    };
  } catch {
    return {
      fileName,
      sizeBytes,
      accessUrl: null,
      expiresAtMs: null,
    };
  }
}

function mapActionToStatus(
  action: string,
): { newStatus: string; requiresReason: boolean } {
  switch (action as ReviewDecisionAction) {
    case 'mark_under_review':
      return { newStatus: 'under_review', requiresReason: false };
    case 'approve':
      return { newStatus: 'approved', requiresReason: false };
    case 'reject':
      return { newStatus: 'rejected', requiresReason: true };
    case 'request_additional_info':
      return {
        newStatus: 'requires_additional_information',
        requiresReason: true,
      };
    default:
      throw new HttpsError(
        'invalid-argument',
        'Invalid review action specified.',
      );
  }
}

export function buildAdminReviewFunctions(
  app: admin.app.App,
  encryption: EnvelopeEncryptionService,
) {
  const db = app.firestore();
  const audit = new AdminAuditService(db);

  /**
   * Retrieves customer verification queue summaries organized by verificationStatus.
   */
  const getVerificationQueue = onCall(async (request) => {
    await requireAuthorizedAdmin(app, request, {
      requiredPermission: 'review_verifications',
    });

    const data = (request.data ?? {}) as Record<string, unknown>;
    const statusFilter =
      typeof data.status === 'string' &&
      (ALLOWED_REVIEW_STATUSES as readonly string[]).includes(data.status)
        ? data.status
        : null;

    let query: admin.firestore.Query<admin.firestore.DocumentData> = db
      .collection('account_verifications')
      .orderBy('submittedAt', 'desc');

    if (statusFilter) {
      query = query.where('verificationStatus', '==', statusFilter);
    }

    const snap = await query.limit(100).get();
    const items = await Promise.all(
      snap.docs.map(async (doc) => {
        const d = doc.data();
        const uid = String(d.uid ?? doc.id);
        const userSnap = await db.collection('users').doc(uid).get();
        const userData = userSnap.data() ?? {};
        const customerName = `${userData.firstName ?? ''} ${userData.surname ?? ''}`.trim();

        return {
          uid,
          customerName: customerName || String(userData.username ?? uid),
          verificationStatus: String(d.verificationStatus ?? 'submitted'),
          submittedAtMs: d.submittedAt?.toMillis?.() ?? null,
          reviewedAtMs: d.reviewedAt?.toMillis?.() ?? null,
        };
      }),
    );

    return { items };
  });

  /**
   * Retrieves decrypted customer verification details and time-limited document access
   * for authorized administrators and logs document access.
   */
  const getVerificationDetails = onCall(async (request) => {
    const caller = await requireAuthorizedAdmin(app, request, {
      requiredPermission: 'review_verifications',
    });

    const data = (request.data ?? {}) as Record<string, unknown>;
    const targetUid = requireString(data.targetUid, 'Target Customer UID', 128);

    const [verificationSnap, userSnap] = await Promise.all([
      db.collection('account_verifications').doc(targetUid).get(),
      db.collection('users').doc(targetUid).get(),
    ]);

    if (!verificationSnap.exists) {
      throw new HttpsError(
        'not-found',
        'Customer verification submission not found.',
      );
    }

    const v = verificationSnap.data()!;
    const u = userSnap.data() ?? {};

    const [
      residentialAddress,
      primaryContactNumber,
      backupContactNumber,
      billingAddress,
      idDocAccess,
      faceDocAccess,
    ] = await Promise.all([
      decryptIfEncrypted(
        encryption,
        v.encryptedResidentialAddress ?? v.residentialAddress,
      ),
      decryptIfEncrypted(
        encryption,
        v.encryptedPrimaryContactNumber ?? v.primaryContactNumber,
      ),
      decryptIfEncrypted(
        encryption,
        v.encryptedBackupContactNumber ?? v.backupContactNumber,
      ),
      decryptIfEncrypted(
        encryption,
        v.encryptedBillingAddress ?? v.billingAddress,
      ),
      resolveAuthorizedDocumentAccess(app, v.identificationDocumentReference),
      resolveAuthorizedDocumentAccess(app, v.faceVerificationReference),
    ]);

    await audit.record({
      actingAdminUid: caller.uid,
      actingAdminRole: caller.role,
      actionPerformed: 'VERIFICATION_DETAILS_ACCESSED',
      targetRecordId: targetUid,
      targetRecordType: 'customer_verification',
      previousStatus: String(v.verificationStatus ?? 'unknown'),
      newStatus: String(v.verificationStatus ?? 'unknown'),
      reason: 'Authorized administrative review inspection',
    });

    return {
      uid: targetUid,
      customerName: `${u.firstName ?? ''} ${u.surname ?? ''}`.trim(),
      email: u.email ?? '',
      username: u.username ?? '',
      verificationStatus: v.verificationStatus ?? 'submitted',
      residentialAddress,
      primaryContactNumber,
      backupContactNumber,
      billingAddress,
      identificationDocument: idDocAccess,
      faceVerification: faceDocAccess,
      rejectionReason: v.rejectionReason ?? null,
      submittedAtMs: v.submittedAt?.toMillis?.() ?? null,
      reviewedAtMs: v.reviewedAt?.toMillis?.() ?? null,
    };
  });

  /**
   * Processes a customer verification review decision (Under Review, Approve,
   * Reject, or Request Additional Information) and records an audit log.
   */
  const reviewCustomerVerification = onCall(async (request) => {
    const caller = await requireAuthorizedAdmin(app, request, {
      requiredPermission: 'review_verifications',
    });

    const data = (request.data ?? {}) as Record<string, unknown>;
    const targetUid = requireString(data.targetUid, 'Target Customer UID', 128);
    const action = requireString(data.action, 'Review Action', 40);
    const reason = typeof data.reason === 'string' ? data.reason.trim() : '';

    if (targetUid === caller.uid) {
      throw new HttpsError(
        'permission-denied',
        'Administrators cannot review or approve their own verification submission.',
      );
    }

    const { newStatus, requiresReason } = mapActionToStatus(action);
    if (requiresReason && reason.length === 0) {
      throw new HttpsError(
        'invalid-argument',
        'A reason is required when rejecting or requesting additional information.',
      );
    }

    const verificationRef = db.collection('account_verifications').doc(targetUid);
    const userRef = db.collection('users').doc(targetUid);

    let previousStatus = 'unknown';

    await db.runTransaction(async (tx) => {
      const [verSnap, userSnap] = await Promise.all([
        tx.get(verificationRef),
        tx.get(userRef),
      ]);

      if (!verSnap.exists || !userSnap.exists) {
        throw new HttpsError(
          'not-found',
          'Customer verification or profile record not found.',
        );
      }

      previousStatus = String(verSnap.data()!.verificationStatus ?? 'submitted');

      tx.update(verificationRef, {
        verificationStatus: newStatus,
        reviewedByUid: caller.uid,
        rejectionReason: reason || null,
        reviewedAt: admin.firestore.FieldValue.serverTimestamp(),
        updatedAt: admin.firestore.FieldValue.serverTimestamp(),
      });

      const userUpdates: Record<string, unknown> = {
        verificationStatus: newStatus,
        updatedAt: admin.firestore.FieldValue.serverTimestamp(),
      };
      if (newStatus === 'approved') {
        userUpdates.accountStatus = 'verified';
      }
      tx.update(userRef, userUpdates);
    });

    await audit.record({
      actingAdminUid: caller.uid,
      actingAdminRole: caller.role,
      actionPerformed: `CUSTOMER_VERIFICATION_${action.toUpperCase()}`,
      targetRecordId: targetUid,
      targetRecordType: 'customer_verification',
      previousStatus,
      newStatus,
      reason,
    });

    return {
      uid: targetUid,
      previousStatus,
      verificationStatus: newStatus,
    };
  });

  /**
   * Retrieves vendor application queue summaries organized by applicationStatus.
   */
  const getVendorApplicationQueue = onCall(async (request) => {
    await requireAuthorizedAdmin(app, request, {
      requiredPermission: 'review_vendor_applications',
    });

    const data = (request.data ?? {}) as Record<string, unknown>;
    const statusFilter =
      typeof data.status === 'string' &&
      (ALLOWED_REVIEW_STATUSES as readonly string[]).includes(data.status)
        ? data.status
        : null;

    let query: admin.firestore.Query<admin.firestore.DocumentData> = db
      .collection('vendor_applications')
      .orderBy('submittedAt', 'desc');

    if (statusFilter) {
      query = query.where('applicationStatus', '==', statusFilter);
    }

    const snap = await query.limit(100).get();
    const items = await Promise.all(
      snap.docs.map(async (doc) => {
        const d = doc.data();
        const uid = String(d.uid ?? doc.id);
        const userSnap = await db.collection('users').doc(uid).get();
        const userData = userSnap.data() ?? {};
        const applicantName = `${userData.firstName ?? ''} ${userData.surname ?? ''}`.trim();

        let businessName = '';
        if (d.businessDetails && typeof d.businessDetails === 'object') {
          businessName = String(
            (d.businessDetails as Record<string, unknown>).legalBusinessName ?? '',
          );
        } else if (isEncryptedPayload(d.encryptedBusinessDetails)) {
          const decrypted = await encryption.decryptString(
            d.encryptedBusinessDetails,
          );
          const parsed = JSON.parse(decrypted) as Record<string, unknown>;
          businessName = String(parsed.legalBusinessName ?? '');
        }

        return {
          applicationId: String(d.applicationId ?? doc.id),
          uid,
          businessName: businessName || 'Unnamed Business',
          applicantName: applicantName || String(userData.username ?? uid),
          serviceCategories: Array.isArray(d.serviceCategories)
            ? d.serviceCategories
            : [],
          applicationStatus: String(d.applicationStatus ?? 'submitted'),
          submittedAtMs: d.submittedAt?.toMillis?.() ?? null,
          reviewedAtMs: d.reviewedAt?.toMillis?.() ?? null,
        };
      }),
    );

    return { items };
  });

  /**
   * Retrieves authorized 5-section details for a vendor application.
   */
  const getVendorApplicationDetails = onCall(async (request) => {
    const caller = await requireAuthorizedAdmin(app, request, {
      requiredPermission: 'review_vendor_applications',
    });

    const data = (request.data ?? {}) as Record<string, unknown>;
    const applicationId = requireString(data.applicationId, 'Application ID', 128);

    const appSnap = await db.collection('vendor_applications').doc(applicationId).get();
    if (!appSnap.exists) {
      throw new HttpsError('not-found', 'Vendor application not found.');
    }

    const d = appSnap.data()!;
    const uid = String(d.uid ?? applicationId);
    const userSnap = await db.collection('users').doc(uid).get();
    const u = userSnap.data() ?? {};

    let businessDetails: Record<string, unknown> = {};
    if (d.businessDetails && typeof d.businessDetails === 'object') {
      businessDetails = d.businessDetails as Record<string, unknown>;
    } else if (isEncryptedPayload(d.encryptedBusinessDetails)) {
      businessDetails = JSON.parse(
        await encryption.decryptString(d.encryptedBusinessDetails),
      ) as Record<string, unknown>;
    }

    let contactDetails: Record<string, unknown> = {};
    if (d.contactDetails && typeof d.contactDetails === 'object') {
      contactDetails = d.contactDetails as Record<string, unknown>;
    } else if (isEncryptedPayload(d.encryptedContactDetails)) {
      contactDetails = JSON.parse(
        await encryption.decryptString(d.encryptedContactDetails),
      ) as Record<string, unknown>;
    }

    let taxTin = String(d.taxTin ?? '');
    if (isEncryptedPayload(d.encryptedTaxInformation)) {
      const parsedTax = JSON.parse(
        await encryption.decryptString(d.encryptedTaxInformation),
      ) as Record<string, unknown>;
      taxTin = String(parsedTax.taxTin ?? '');
    }

    const portfolioRefs = Array.isArray(d.portfolioReferences)
      ? d.portfolioReferences
      : [];
    const complianceRefs = Array.isArray(d.complianceDocumentReferences)
      ? d.complianceDocumentReferences
      : [];

    const [portfolioDocuments, complianceDocuments] = await Promise.all([
      Promise.all(
        portfolioRefs.map((ref) => resolveAuthorizedDocumentAccess(app, ref)),
      ),
      Promise.all(
        complianceRefs.map((ref) => resolveAuthorizedDocumentAccess(app, ref)),
      ),
    ]);

    await audit.record({
      actingAdminUid: caller.uid,
      actingAdminRole: caller.role,
      actionPerformed: 'VENDOR_APPLICATION_DETAILS_ACCESSED',
      targetRecordId: applicationId,
      targetRecordType: 'vendor_application',
      previousStatus: String(d.applicationStatus ?? 'unknown'),
      newStatus: String(d.applicationStatus ?? 'unknown'),
      reason: 'Authorized administrative review inspection',
    });

    return {
      applicationId,
      uid,
      applicantName: `${u.firstName ?? ''} ${u.surname ?? ''}`.trim(),
      applicantVerificationStatus: u.verificationStatus ?? 'not_submitted',
      applicationStatus: d.applicationStatus ?? 'submitted',
      businessDetails,
      contactDetails,
      serviceCategories: d.serviceCategories ?? [],
      serviceSpecialties: d.serviceSpecialties ?? [],
      portfolioDocuments: portfolioDocuments.filter(Boolean),
      complianceDocuments: complianceDocuments.filter(Boolean),
      taxTin,
      payoutOnboardingReference: d.payoutOnboardingReference ?? {},
      termsAcceptance: d.termsAcceptance ?? {},
      rejectionReason: d.rejectionReason ?? null,
      submittedAtMs: d.submittedAt?.toMillis?.() ?? null,
      reviewedAtMs: d.reviewedAt?.toMillis?.() ?? null,
    };
  });

  /**
   * Processes a vendor application review decision (Under Review, Approve,
   * Reject, or Request Additional Information) and records an audit log.
   */
  const reviewVendorApplication = onCall(async (request) => {
    const caller = await requireAuthorizedAdmin(app, request, {
      requiredPermission: 'review_vendor_applications',
    });

    const data = (request.data ?? {}) as Record<string, unknown>;
    const applicationId = requireString(data.applicationId, 'Application ID', 128);
    const action = requireString(data.action, 'Review Action', 40);
    const reason = typeof data.reason === 'string' ? data.reason.trim() : '';

    const { newStatus, requiresReason } = mapActionToStatus(action);
    if (requiresReason && reason.length === 0) {
      throw new HttpsError(
        'invalid-argument',
        'A reason is required when rejecting or requesting additional information.',
      );
    }

    const appRef = db.collection('vendor_applications').doc(applicationId);
    let targetUid = '';
    let previousStatus = 'unknown';

    await db.runTransaction(async (tx) => {
      const appSnap = await tx.get(appRef);
      if (!appSnap.exists) {
        throw new HttpsError('not-found', 'Vendor application not found.');
      }

      const appData = appSnap.data()!;
      targetUid = String(appData.uid ?? applicationId);
      previousStatus = String(appData.applicationStatus ?? 'submitted');

      if (targetUid === caller.uid) {
        throw new HttpsError(
          'permission-denied',
          'Administrators cannot review or approve their own vendor application.',
        );
      }

      const userRef = db.collection('users').doc(targetUid);
      const userSnap = await tx.get(userRef);
      if (!userSnap.exists) {
        throw new HttpsError('not-found', 'Applicant customer profile not found.');
      }

      const userData = userSnap.data()!;
      if (newStatus === 'approved' && userData.verificationStatus !== 'approved') {
        throw new HttpsError(
          'failed-precondition',
          'Cannot approve vendor application because customer verification is not approved.',
        );
      }

      tx.update(appRef, {
        applicationStatus: newStatus,
        reviewedByUid: caller.uid,
        rejectionReason: reason || null,
        reviewedAt: admin.firestore.FieldValue.serverTimestamp(),
        updatedAt: admin.firestore.FieldValue.serverTimestamp(),
      });

      const userUpdates: Record<string, unknown> = {
        vendorApplicationStatus: newStatus,
        updatedAt: admin.firestore.FieldValue.serverTimestamp(),
      };
      if (newStatus === 'approved') {
        userUpdates.role = 'vendor';
      }
      tx.update(userRef, userUpdates);
    });

    await audit.record({
      actingAdminUid: caller.uid,
      actingAdminRole: caller.role,
      actionPerformed: `VENDOR_APPLICATION_${action.toUpperCase()}`,
      targetRecordId: applicationId,
      targetRecordType: 'vendor_application',
      previousStatus,
      newStatus,
      reason,
    });

    return {
      applicationId,
      uid: targetUid,
      previousStatus,
      applicationStatus: newStatus,
    };
  });

  return {
    getVerificationQueue,
    getVerificationDetails,
    reviewCustomerVerification,
    getVendorApplicationQueue,
    getVendorApplicationDetails,
    reviewVendorApplication,
  };
}
