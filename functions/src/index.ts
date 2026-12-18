import * as admin from 'firebase-admin';
import { EnvelopeEncryptionService } from './security/kms_encryption';
import { buildAuthFunctions } from './functions/auth_functions';
import { buildProfileFunctions } from './functions/profile_functions';
import { buildVendorFunctions } from './functions/vendor_functions';
import { buildAdminManagementFunctions } from './functions/admin_management_functions';
import { buildAdminReviewFunctions } from './functions/admin_review_functions';

if (admin.apps.length === 0) {
  admin.initializeApp();
}

const app = admin.app();
const encryption = new EnvelopeEncryptionService();

const authFunctions = buildAuthFunctions(app, encryption);
const profileFunctions = buildProfileFunctions(app, encryption);
const vendorFunctions = buildVendorFunctions(app, encryption);
const adminManagementFunctions = buildAdminManagementFunctions(app);
const adminReviewFunctions = buildAdminReviewFunctions(app, encryption);

export const {
  registerCustomer,
  resolveUsername,
  issueTwoFactorChallenge,
  verifyTwoFactorCode,
  clearTwoFactorChallenge,
  getTwoFactorStatus,
} = authFunctions;

export const {
  getCustomerProfile,
  updateCustomerProfile,
  submitCustomerVerification,
} = profileFunctions;

export const {
  submitVendorApplication,
  updateVendorApplication,
  getVendorApplicationStatus,
} = vendorFunctions;

export const {
  createAdminInvitation,
  acceptAdminInvitation,
  cancelAdminInvitation,
  getAdminAccounts,
  updateAdminStatus,
  getAdminAuditLogs,
} = adminManagementFunctions;

export const {
  getVerificationQueue,
  getVerificationDetails,
  reviewCustomerVerification,
  getVendorApplicationQueue,
  getVendorApplicationDetails,
  reviewVendorApplication,
} = adminReviewFunctions;
