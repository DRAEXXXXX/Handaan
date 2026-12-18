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

function requireStringArray(val: unknown, field: string, maxItems = 50): string[] {
  if (!Array.isArray(val) || val.length === 0) {
    throw new HttpsError('invalid-argument', `${field} must have at least one selection.`);
  }
  if (val.length > maxItems) {
    throw new HttpsError('invalid-argument', `${field} exceeds maximum selections.`);
  }
  return val.map((item) => requireString(item, field, 120));
}

function validateContact(raw: unknown, label: string) {
  if (!raw || typeof raw !== 'object') {
    throw new HttpsError('invalid-argument', `${label} is required.`);
  }
  const c = raw as Record<string, unknown>;
  const fullName = requireString(c.fullName, `${label} Full Name`, 150);
  const roleTitle = requireString(c.roleTitle, `${label} Role or Title`, 100);
  const mainNumber = requireString(c.mainNumber, `${label} Main Number`, 30);
  const backupNumber = requireString(c.backupNumber, `${label} Backup Number`, 30);
  const email = requireString(c.email, `${label} Email`, 254).toLowerCase();

  if (mainNumber.replace(/\D/g, '') === backupNumber.replace(/\D/g, '')) {
    throw new HttpsError(
      'invalid-argument',
      `${label} backup number must differ from main number.`,
    );
  }
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
    throw new HttpsError('invalid-argument', `${label} email is invalid.`);
  }

  return { fullName, roleTitle, mainNumber, backupNumber, email };
}

function validateStorageRef(
  ref: unknown,
  expectedPrefix: string,
  field: string,
) {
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

  return { fileName, storagePath, sizeBytes };
}

export function buildVendorFunctions(
  app: admin.app.App,
  encryption: EnvelopeEncryptionService,
) {
  const db = app.firestore();

  const submitVendorApplication = onCall(async (request) => {
    if (!request.auth) {
      throw new HttpsError('unauthenticated', 'Authentication required.');
    }
    const uid = request.auth.uid;
    const data = (request.data ?? {}) as Record<string, unknown>;

    const userRef = db.collection('users').doc(uid);
    const userSnap = await userRef.get();
    if (!userSnap.exists) {
      throw new HttpsError('not-found', 'Customer profile does not exist.');
    }

    const userData = userSnap.data()!;
    if (userData.verificationStatus !== 'approved') {
      throw new HttpsError(
        'failed-precondition',
        'Customer account must have an approved verification status before applying as a vendor.',
      );
    }

    const existingApps = await db
      .collection('vendor_applications')
      .where('uid', '==', uid)
      .where('applicationStatus', 'in', ['submitted', 'under_review', 'approved'])
      .limit(1)
      .get();

    if (!existingApps.empty) {
      throw new HttpsError(
        'already-exists',
        'You already have an active or approved vendor application.',
      );
    }

    const legalBusinessName = requireString(
      data.legalBusinessName,
      'Legal Business Name',
      200,
    );
    const businessEntityType = requireString(
      data.businessEntityType,
      'Business Entity Type',
      100,
    );
    const businessOperatingAddress = requireString(
      data.businessOperatingAddress,
      'Business and Operating Address',
      500,
    );
    const yearsInOperation = Number(data.yearsInOperation ?? -1);
    const numberOfStaff = Number(data.numberOfStaff ?? -1);

    if (!Number.isInteger(yearsInOperation) || yearsInOperation < 0 || yearsInOperation > 200) {
      throw new HttpsError('invalid-argument', 'Years in Operation is invalid.');
    }
    if (!Number.isInteger(numberOfStaff) || numberOfStaff < 0 || numberOfStaff > 100000) {
      throw new HttpsError('invalid-argument', 'Number of Staff is invalid.');
    }

    const primaryContact = validateContact(data.primaryContact, 'Primary Contact');
    const onsiteCoordinator = validateContact(
      data.onsiteCoordinator,
      'On-Site Coordinator',
    );

    const serviceCategories = requireStringArray(
      data.serviceCategories,
      'Service Categories',
      20,
    );
    const serviceSpecialties = requireStringArray(
      data.serviceSpecialties,
      'Service Specialties',
      50,
    );

    if (!Array.isArray(data.portfolioReferences) || data.portfolioReferences.length === 0) {
      throw new HttpsError('invalid-argument', 'At least one portfolio file is required.');
    }
    const portfolioReferences = data.portfolioReferences.map((item, idx) =>
      validateStorageRef(
        item,
        `vendor_applications/${uid}/`,
        `Portfolio file #${idx + 1}`,
      ),
    );

    const compliancePermitRef = validateStorageRef(
      data.businessPermitReference,
      `vendor_applications/${uid}/`,
      'Business Permit',
    );
    const taxTin = requireString(data.taxTin, 'Tax Identification Number', 50);
    const payoutMethod = requireString(data.payoutMethod, 'Payout Method', 100);
    const payoutOnboardingRef = requireString(
      data.payoutOnboardingReference ?? 'pending_provider_onboarding',
      'Payout Onboarding Reference',
      120,
    );
    const taxAcknowledged = data.taxAcknowledged === true;
    const termsAccepted = data.termsAccepted === true;

    if (!taxAcknowledged || !termsAccepted) {
      throw new HttpsError(
        'failed-precondition',
        'Tax acknowledgment and Terms & Policies acceptance are required.',
      );
    }

    const [
      encryptedBusinessDetails,
      encryptedContactDetails,
      encryptedTaxInformation,
    ] = await Promise.all([
      encryption.encryptString(
        JSON.stringify({
          legalBusinessName,
          businessEntityType,
          businessOperatingAddress,
          yearsInOperation,
          numberOfStaff,
        }),
      ),
      encryption.encryptString(
        JSON.stringify({
          primaryContact,
          onsiteCoordinator,
        }),
      ),
      encryption.encryptString(
        JSON.stringify({
          taxTin,
          taxAcknowledged,
        }),
      ),
    ]);

    const appRef = db.collection('vendor_applications').doc(uid);

    await db.runTransaction(async (tx) => {
      tx.set(appRef, {
        applicationId: uid,
        uid,
        encryptedBusinessDetails,
        encryptedContactDetails,
        serviceCategories,
        serviceSpecialties,
        portfolioReferences,
        complianceDocumentReferences: [compliancePermitRef],
        encryptedTaxInformation,
        payoutOnboardingReference: {
          payoutMethod,
          onboardingReference: payoutOnboardingRef,
          status: 'pending_provider_onboarding',
        },
        termsAcceptance: {
          accepted: true,
          policyVersion: '2026-12-01',
          acceptedAt: admin.firestore.FieldValue.serverTimestamp(),
        },
        applicationStatus: 'submitted',
        submittedAt: admin.firestore.FieldValue.serverTimestamp(),
        reviewedAt: null,
        createdAt: admin.firestore.FieldValue.serverTimestamp(),
        updatedAt: admin.firestore.FieldValue.serverTimestamp(),
      });

      tx.update(userRef, {
        vendorApplicationStatus: 'submitted',
        updatedAt: admin.firestore.FieldValue.serverTimestamp(),
      });
    });

    return {
      applicationId: uid,
      applicationStatus: 'submitted',
    };
  });

  const updateVendorApplication = onCall(async (request) => {
    if (!request.auth) {
      throw new HttpsError('unauthenticated', 'Authentication required.');
    }
    const uid = request.auth.uid;
    const appRef = db.collection('vendor_applications').doc(uid);
    const snap = await appRef.get();
    if (!snap.exists) {
      throw new HttpsError('not-found', 'Vendor application not found.');
    }

    const status = snap.data()?.applicationStatus as string | undefined;
    if (status !== 'draft' && status !== 'rejected') {
      throw new HttpsError(
        'failed-precondition',
        'Only draft or rejected vendor applications can be updated.',
      );
    }

    const data = (request.data ?? {}) as Record<string, unknown>;
    const updates: Record<string, unknown> = {
      updatedAt: admin.firestore.FieldValue.serverTimestamp(),
    };

    if (Array.isArray(data.serviceCategories)) {
      updates.serviceCategories = requireStringArray(
        data.serviceCategories,
        'Service Categories',
        20,
      );
    }
    if (Array.isArray(data.serviceSpecialties)) {
      updates.serviceSpecialties = requireStringArray(
        data.serviceSpecialties,
        'Service Specialties',
        50,
      );
    }

    await appRef.update(updates);
    return { updated: true };
  });

  const getVendorApplicationStatus = onCall(async (request) => {
    if (!request.auth) {
      throw new HttpsError('unauthenticated', 'Authentication required.');
    }
    const uid = request.auth.uid;
    const snap = await db.collection('vendor_applications').doc(uid).get();
    if (!snap.exists) {
      return { exists: false, applicationStatus: 'not_applied' };
    }
    const data = snap.data()!;
    return {
      exists: true,
      applicationId: data.applicationId,
      applicationStatus: data.applicationStatus,
      serviceCategories: data.serviceCategories ?? [],
      serviceSpecialties: data.serviceSpecialties ?? [],
      submittedAt: data.submittedAt?.toMillis?.() ?? null,
      reviewedAt: data.reviewedAt?.toMillis?.() ?? null,
    };
  });

  return {
    submitVendorApplication,
    updateVendorApplication,
    getVendorApplicationStatus,
  };
}
