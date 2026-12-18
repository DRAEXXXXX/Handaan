import 'package:cloud_firestore/cloud_firestore.dart';

import 'user_account.dart';
import 'vendor_application.dart';

/// Customer KYC verification metadata in `account_verifications/{uid}`.
/// Sensitive personal fields are encrypted server-side using AES-256-GCM.
class AccountVerification {
  const AccountVerification({
    required this.uid,
    required this.status,
    this.identificationDocumentReference,
    this.faceVerificationReference,
    this.rejectionReason,
    this.submittedAt,
    this.reviewedAt,
  });

  final String uid;
  final VerificationStatus status;
  final UploadedDocumentRef? identificationDocumentReference;
  final UploadedDocumentRef? faceVerificationReference;
  final String? rejectionReason;
  final DateTime? submittedAt;
  final DateTime? reviewedAt;

  factory AccountVerification.fromFirestore(
    DocumentSnapshot<Map<String, dynamic>> doc,
  ) {
    final data = doc.data() ?? <String, dynamic>{};
    final idRef =
        data['identificationDocumentReference'] as Map<String, dynamic>?;
    final faceRef =
        data['faceVerificationReference'] as Map<String, dynamic>?;

    return AccountVerification(
      uid: doc.id,
      status: VerificationStatus.fromString(
        data['verificationStatus'] as String?,
      ),
      identificationDocumentReference:
          idRef != null ? UploadedDocumentRef.fromMap(idRef) : null,
      faceVerificationReference:
          faceRef != null ? UploadedDocumentRef.fromMap(faceRef) : null,
      rejectionReason: data['rejectionReason'] as String?,
      submittedAt: (data['submittedAt'] as Timestamp?)?.toDate(),
      reviewedAt: (data['reviewedAt'] as Timestamp?)?.toDate(),
    );
  }
}
