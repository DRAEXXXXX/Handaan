import 'package:cloud_firestore/cloud_firestore.dart';

/// Account roles in Handaan.
enum UserRole {
  customer('customer'),
  vendor('vendor');

  const UserRole(this.value);
  final String value;

  static UserRole fromString(String? raw) {
    return UserRole.values.firstWhere(
      (r) => r.value == raw,
      orElse: () => UserRole.customer,
    );
  }
}

/// Customer identity verification lifecycle.
enum VerificationStatus {
  notSubmitted('not_submitted', 'Not Submitted'),
  submitted('submitted', 'Submitted'),
  underReview('under_review', 'Under Review'),
  requiresAdditionalInfo(
    'requires_additional_information',
    'Requires Additional Info',
  ),
  approved('approved', 'Verified'),
  rejected('rejected', 'Rejected');

  const VerificationStatus(this.value, this.label);
  final String value;
  final String label;

  bool get isVerified => this == VerificationStatus.approved;

  static VerificationStatus fromString(String? raw) {
    return VerificationStatus.values.firstWhere(
      (s) => s.value == raw,
      orElse: () => VerificationStatus.notSubmitted,
    );
  }
}

/// Persistent customer account record stored in Firestore `users/{uid}`.
class UserAccount {
  const UserAccount({
    required this.uid,
    required this.firstName,
    required this.surname,
    required this.email,
    required this.username,
    required this.role,
    required this.accountStatus,
    required this.verificationStatus,
    required this.vendorApplicationStatus,
    required this.acceptedTerms,
    required this.marketingOptIn,
    this.createdAt,
    this.updatedAt,
  });

  final String uid;
  final String firstName;
  final String surname;
  final String email;
  final String username;
  final UserRole role;
  final String accountStatus;
  final VerificationStatus verificationStatus;
  final String vendorApplicationStatus;
  final bool acceptedTerms;
  final bool marketingOptIn;
  final DateTime? createdAt;
  final DateTime? updatedAt;

  String get fullName => '$firstName $surname'.trim();
  bool get isVerifiedCustomer => verificationStatus.isVerified;
  bool get isApprovedVendor => role == UserRole.vendor;

  factory UserAccount.fromFirestore(
    DocumentSnapshot<Map<String, dynamic>> doc,
  ) {
    return UserAccount.fromMap(doc.data() ?? <String, dynamic>{}, doc.id);
  }

  factory UserAccount.fromMap(Map<String, dynamic> data, [String? docId]) {
    final termsMap = data['termsAcceptance'] as Map<String, dynamic>?;
    final adsMap = data['advertisementConsent'] as Map<String, dynamic>?;

    final rawCreatedAt = data['createdAt'];
    final rawUpdatedAt = data['updatedAt'];

    return UserAccount(
      uid: (data['uid'] as String?) ?? docId ?? '',
      firstName: (data['firstName'] as String?) ?? '',
      surname: (data['surname'] as String?) ?? '',
      email: (data['email'] as String?) ?? '',
      username: (data['username'] as String?) ?? '',
      role: UserRole.fromString(data['role'] as String?),
      accountStatus: (data['accountStatus'] as String?) ?? 'unverified',
      verificationStatus: VerificationStatus.fromString(
        data['verificationStatus'] as String?,
      ),
      vendorApplicationStatus:
          (data['vendorApplicationStatus'] as String?) ?? 'not_applied',
      acceptedTerms:
          (termsMap?['accepted'] as bool?) ??
          (data['acceptedTerms'] as bool?) ??
          false,
      marketingOptIn:
          (adsMap?['accepted'] as bool?) ??
          (data['marketingOptIn'] as bool?) ??
          false,
      createdAt: rawCreatedAt is Timestamp
          ? rawCreatedAt.toDate()
          : rawCreatedAt is int
              ? DateTime.fromMillisecondsSinceEpoch(rawCreatedAt)
              : null,
      updatedAt: rawUpdatedAt is Timestamp
          ? rawUpdatedAt.toDate()
          : rawUpdatedAt is int
              ? DateTime.fromMillisecondsSinceEpoch(rawUpdatedAt)
              : null,
    );
  }
}
