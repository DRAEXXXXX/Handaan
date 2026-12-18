import * as admin from 'firebase-admin';
import { HttpsError, onCall } from 'firebase-functions/v2/https';
import { EnvelopeEncryptionService } from '../security/kms_encryption';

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

function validateStorageRef(
  ref: unknown,
  expectedPrefix: string,
  field: string,
): Record<string, unknown> {
  if (!ref || typeof ref !== 'object') {
    throw new HttpsError('invalid-argument', `${field} reference is required.`);
  }
  const r = ref as Record<string, unknown>;
  const storagePath = requireString(r.storagePath, `${field} storagePath`, 500);
  const fileName = requireString(r.fileName, `${field} fileName`, 255);
  const sizeBytes = Number(r.sizeBytes ?? 0);

  if (!storagePath.startsWith(expectedPrefix)) {
    throw new HttpsError(
      'permission-denied',
      `${field} storagePath must belong to the authenticated user.`,
    );
  }
  if (!Number.isFinite(sizeBytes) || sizeBytes <= 0) {
    throw new HttpsError('invalid-argument', `${field} size is invalid.`);
  }

  return {
    fileName,
    storagePath,
    sizeBytes,
  };
}

export function buildProfileFunctions(
  app: admin.app.App,
  encryption: EnvelopeEncryptionService,
) {
  const db = app.firestore();

  const getCustomerProfile = onCall(async (request) => {
    if (!request.auth) {
      throw new HttpsError('unauthenticated', 'Authentication required.');
    }
    const uid = request.auth.uid;
    const snap = await db.collection('users').doc(uid).get();
    if (!snap.exists) {
      throw new HttpsError('not-found', 'Customer profile not found.');
    }

    const data = snap.data()!;
    return {
      uid: data.uid,
      firstName: data.firstName,
      surname: data.surname,
      username: data.username,
      email: data.email,
      role: data.role,
      accountStatus: data.accountStatus,
      verificationStatus: data.verificationStatus,
      vendorApplicationStatus: data.vendorApplicationStatus,
      advertisementConsent: data.advertisementConsent ?? null,
      termsAcceptance: data.termsAcceptance ?? null,
      createdAt: data.createdAt?.toMillis?.() ?? null,
      updatedAt: data.updatedAt?.toMillis?.() ?? null,
    };
  });

  const updateCustomerProfile = onCall(async (request) => {
    if (!request.auth) {
      throw new HttpsError('unauthenticated', 'Authentication required.');
    }
    const uid = request.auth.uid;
    const data = (request.data ?? {}) as Record<string, unknown>;

    const updates: Record<string, unknown> = {
      updatedAt: admin.firestore.FieldValue.serverTimestamp(),
    };

    if (typeof data.advertisementConsent === 'boolean') {
      updates.advertisementConsent = {
        accepted: data.advertisementConsent,
        policyVersion: '2026-12-01',
        updatedAt: admin.firestore.FieldValue.serverTimestamp(),
      };
    }

    await db.collection('users').doc(uid).update(updates);
    return { updated: true };
  });

  const submitCustomerVerification = onCall(async (request) => {
    if (!request.auth) {
      throw new HttpsError('unauthenticated', 'Authentication required.');
    }
    const uid = request.auth.uid;
    const data = (request.data ?? {}) as Record<string, unknown>;

    const userRef = db.collection('users').doc(uid);
    const userSnap = await userRef.get();
    if (!userSnap.exists) {
      throw new HttpsError('not-found', 'Customer profile not found.');
    }

    const residentialAddress = requireString(
      data.residentialAddress,
      'Residential Address',
      500,
    );
    const primaryContactNumber = requireString(
      data.primaryContactNumber,
      'Primary Contact Number',
      30,
    );
    const backupContactNumber = requireString(
      data.backupContactNumber,
      'Backup Contact Number',
      30,
    );
    const billingAddress = requireString(
      data.billingAddress,
      'Billing Address',
      500,
    );

    if (
      primaryContactNumber.replace(/\D/g, '') ===
      backupContactNumber.replace(/\D/g, '')
    ) {
      throw new HttpsError(
        'invalid-argument',
        'Backup contact number must differ from primary contact number.',
      );
    }

    const idDocRef = validateStorageRef(
      data.identificationDocumentReference,
      `verifications/${uid}/`,
      'Government ID',
    );
    const faceRef = validateStorageRef(
      data.faceVerificationReference,
      `verifications/${uid}/`,
      'Face Scan',
    );

    const [
      encryptedResidentialAddress,
      encryptedPrimaryContactNumber,
      encryptedBackupContactNumber,
      encryptedBillingAddress,
    ] = await Promise.all([
      encryption.encryptString(residentialAddress),
      encryption.encryptString(primaryContactNumber),
      encryption.encryptString(backupContactNumber),
      encryption.encryptString(billingAddress),
    ]);

    const verificationRef = db.collection('account_verifications').doc(uid);

    await db.runTransaction(async (tx) => {
      tx.set(verificationRef, {
        uid,
        encryptedResidentialAddress,
        encryptedPrimaryContactNumber,
        encryptedBackupContactNumber,
        encryptedBillingAddress,
        identificationDocumentReference: idDocRef,
        faceVerificationReference: faceRef,
        verificationStatus: 'submitted',
        submittedAt: admin.firestore.FieldValue.serverTimestamp(),
        reviewedAt: null,
        updatedAt: admin.firestore.FieldValue.serverTimestamp(),
      });

      tx.update(userRef, {
        verificationStatus: 'submitted',
        updatedAt: admin.firestore.FieldValue.serverTimestamp(),
      });
    });

    return {
      uid,
      verificationStatus: 'submitted',
    };
  });

  return {
    getCustomerProfile,
    updateCustomerProfile,
    submitCustomerVerification,
  };
}
