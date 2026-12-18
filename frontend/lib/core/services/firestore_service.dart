import 'package:cloud_firestore/cloud_firestore.dart';

import '../models/account_verification.dart';
import '../models/user_account.dart';
import '../models/vendor_application.dart';

/// Handles Firestore persistence for customer profiles, username registry,
/// account verification records, and vendor applications on the Spark plan.
class FirestoreService {
  FirestoreService({FirebaseFirestore? firestore}) : _dbOverride = firestore;

  final FirebaseFirestore? _dbOverride;
  FirebaseFirestore get _db => _dbOverride ?? FirebaseFirestore.instance;

  static const String _policyVersion = '2026-12-01';

  CollectionReference<Map<String, dynamic>> get _users =>
      _db.collection('users');
  CollectionReference<Map<String, dynamic>> get _usernames =>
      _db.collection('usernames');
  CollectionReference<Map<String, dynamic>> get _verifications =>
      _db.collection('account_verifications');
  CollectionReference<Map<String, dynamic>> get _vendorApplications =>
      _db.collection('vendor_applications');

  String normalizeUsername(String raw) => raw.trim().toLowerCase();

  /// Checks whether [username] is available (case-insensitive).
  Future<bool> isUsernameAvailable(String username) async {
    final normalized = normalizeUsername(username);
    if (normalized.isEmpty) return false;
    final snap = await _usernames.doc(normalized).get();
    return !snap.exists;
  }

  /// Resolves an email address from a registered [username].
  Future<String?> resolveEmailByUsername(String username) async {
    final normalized = normalizeUsername(username);
    if (normalized.isEmpty) return null;
    final snap = await _usernames.doc(normalized).get();
    if (!snap.exists) return null;
    return snap.data()?['email'] as String?;
  }

  /// Creates the initial customer profile and reserves the username atomically.
  Future<void> createCustomerProfile({
    required String uid,
    required String firstName,
    required String surname,
    required String email,
    required String username,
    required bool acceptedTerms,
    required bool marketingOptIn,
  }) async {
    final normalizedUsername = normalizeUsername(username);
    final batch = _db.batch();

    batch.set(_users.doc(uid), {
      'uid': uid,
      'firstName': firstName.trim(),
      'surname': surname.trim(),
      'username': username.trim(),
      'usernameLower': normalizedUsername,
      'email': email.trim().toLowerCase(),
      'role': UserRole.customer.value,
      'accountStatus': 'unverified',
      'verificationStatus': VerificationStatus.notSubmitted.value,
      'vendorApplicationStatus': VendorApplicationStatus.notApplied.value,
      'advertisementConsent': {
        'accepted': marketingOptIn,
        'policyVersion': _policyVersion,
        'updatedAt': FieldValue.serverTimestamp(),
      },
      'termsAcceptance': {
        'accepted': acceptedTerms,
        'policyVersion': _policyVersion,
        'acceptedAt': FieldValue.serverTimestamp(),
      },
      'createdAt': FieldValue.serverTimestamp(),
      'updatedAt': FieldValue.serverTimestamp(),
    });

    batch.set(_usernames.doc(normalizedUsername), {
      'uid': uid,
      'email': email.trim().toLowerCase(),
      'username': username.trim(),
      'createdAt': FieldValue.serverTimestamp(),
    });

    await batch.commit();
  }

  Future<UserAccount?> fetchUserProfile(String uid) async {
    final doc = await _users.doc(uid).get();
    if (!doc.exists) return null;
    return UserAccount.fromFirestore(doc);
  }

  Stream<UserAccount?> watchUserProfile(String uid) {
    return _users.doc(uid).snapshots().map(
          (doc) => doc.exists ? UserAccount.fromFirestore(doc) : null,
        );
  }

  Future<void> updateCustomerProfile(
    String uid, {
    bool? advertisementConsent,
  }) async {
    final updates = <String, dynamic>{
      'updatedAt': FieldValue.serverTimestamp(),
    };
    if (advertisementConsent != null) {
      updates['advertisementConsent'] = {
        'accepted': advertisementConsent,
        'policyVersion': _policyVersion,
        'updatedAt': FieldValue.serverTimestamp(),
      };
    }
    await _users.doc(uid).update(updates);
  }

  Future<AccountVerification?> fetchAccountVerification(String uid) async {
    final doc = await _verifications.doc(uid).get();
    if (!doc.exists) return null;
    return AccountVerification.fromFirestore(doc);
  }

  /// Persists customer verification submission with `submitted` status.
  Future<void> submitAccountVerification({
    required String uid,
    required String residentialAddress,
    required String primaryContactNumber,
    required String backupContactNumber,
    required String billingAddress,
    required UploadedDocumentRef identificationDocumentReference,
    required UploadedDocumentRef faceVerificationReference,
  }) async {
    final batch = _db.batch();

    batch.set(_verifications.doc(uid), {
      'uid': uid,
      'residentialAddress': residentialAddress.trim(),
      'primaryContactNumber': primaryContactNumber.trim(),
      'backupContactNumber': backupContactNumber.trim(),
      'billingAddress': billingAddress.trim(),
      'identificationDocumentReference': identificationDocumentReference.toMap(),
      'faceVerificationReference': faceVerificationReference.toMap(),
      'verificationStatus': VerificationStatus.submitted.value,
      'submittedAt': FieldValue.serverTimestamp(),
      'updatedAt': FieldValue.serverTimestamp(),
    });

    batch.update(_users.doc(uid), {
      'verificationStatus': VerificationStatus.submitted.value,
      'updatedAt': FieldValue.serverTimestamp(),
    });

    await batch.commit();
  }

  Future<VendorApplication?> fetchVendorApplication(String uid) async {
    final doc = await _vendorApplications.doc(uid).get();
    if (!doc.exists) return null;
    return VendorApplication.fromFirestore(doc);
  }

  /// Persists the 5-step vendor application linked to a verified customer.
  Future<void> submitVendorApplication({
    required String uid,
    required String legalBusinessName,
    required String businessEntityType,
    required String businessOperatingAddress,
    required int yearsInOperation,
    required int numberOfStaff,
    required Map<String, dynamic> primaryContact,
    required Map<String, dynamic> onsiteCoordinator,
    required List<String> serviceCategories,
    required List<String> serviceSpecialties,
    required List<UploadedDocumentRef> portfolioReferences,
    required UploadedDocumentRef businessPermitReference,
    required String taxTin,
    required String payoutMethod,
    required String payoutAccountName,
    required String payoutAccountNumber,
    required bool taxAcknowledged,
    required bool termsAccepted,
  }) async {
    final batch = _db.batch();

    final maskedAccount = payoutAccountNumber.trim().length > 4
        ? '****${payoutAccountNumber.trim().substring(payoutAccountNumber.trim().length - 4)}'
        : '****';

    batch.set(_vendorApplications.doc(uid), {
      'applicationId': uid,
      'uid': uid,
      'businessDetails': {
        'legalBusinessName': legalBusinessName.trim(),
        'businessEntityType': businessEntityType,
        'businessOperatingAddress': businessOperatingAddress.trim(),
        'yearsInOperation': yearsInOperation,
        'numberOfStaff': numberOfStaff,
      },
      'contactDetails': {
        'primaryContact': primaryContact,
        'onsiteCoordinator': onsiteCoordinator,
      },
      'serviceCategories': serviceCategories,
      'serviceSpecialties': serviceSpecialties,
      'portfolioReferences': portfolioReferences.map((f) => f.toMap()).toList(),
      'complianceDocumentReferences': [businessPermitReference.toMap()],
      'taxTin': taxTin.trim(),
      'taxAcknowledged': taxAcknowledged,
      'payoutOnboardingReference': {
        'payoutMethod': payoutMethod,
        'maskedAccount': maskedAccount,
        'status': 'submitted',
      },
      'termsAcceptance': {
        'accepted': termsAccepted,
        'policyVersion': _policyVersion,
        'acceptedAt': FieldValue.serverTimestamp(),
      },
      'applicationStatus': VendorApplicationStatus.submitted.value,
      'submittedAt': FieldValue.serverTimestamp(),
      'createdAt': FieldValue.serverTimestamp(),
      'updatedAt': FieldValue.serverTimestamp(),
    });

    final privatePayoutDoc =
        _users.doc(uid).collection('private_payout_onboarding').doc('default');

    batch.set(privatePayoutDoc, {
      'uid': uid,
      'payoutMethod': payoutMethod,
      'accountName': payoutAccountName.trim(),
      'accountNumber': payoutAccountNumber.trim(),
      'maskedAccount': maskedAccount,
      'taxTin': taxTin.trim(),
      'taxAcknowledged': taxAcknowledged,
      'updatedAt': FieldValue.serverTimestamp(),
    });

    batch.update(_users.doc(uid), {
      'vendorApplicationStatus': VendorApplicationStatus.submitted.value,
      'updatedAt': FieldValue.serverTimestamp(),
    });

    await batch.commit();
  }
}
