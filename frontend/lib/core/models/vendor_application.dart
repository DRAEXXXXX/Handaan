import 'package:cloud_firestore/cloud_firestore.dart';

/// Vendor application lifecycle states, distinct from customer verification.
enum VendorApplicationStatus {
  notApplied('not_applied', 'Not Applied'),
  draft('draft', 'Draft'),
  submitted('submitted', 'Submitted'),
  underReview('under_review', 'Under Review'),
  requiresAdditionalInfo(
    'requires_additional_information',
    'Requires Additional Info',
  ),
  approved('approved', 'Approved'),
  rejected('rejected', 'Rejected');

  const VendorApplicationStatus(this.value, this.label);
  final String value;
  final String label;

  static VendorApplicationStatus fromString(String? raw) {
    return VendorApplicationStatus.values.firstWhere(
      (s) => s.value == raw,
      orElse: () => VendorApplicationStatus.notApplied,
    );
  }
}

/// Reference to an uploaded document stored in Cloudinary.
/// [storagePath] holds the Cloudinary `secure_url`.
class UploadedDocumentRef {
  const UploadedDocumentRef({
    required this.fileName,
    required this.storagePath,
    required this.sizeBytes,
  });

  final String fileName;
  final String storagePath;
  final int sizeBytes;

  factory UploadedDocumentRef.fromMap(Map<String, dynamic> map) {
    return UploadedDocumentRef(
      fileName: (map['fileName'] as String?) ?? '',
      storagePath: (map['storagePath'] as String?) ?? '',
      sizeBytes: (map['sizeBytes'] as int?) ?? 0,
    );
  }

  Map<String, dynamic> toMap() {
    return {
      'fileName': fileName,
      'storagePath': storagePath,
      'sizeBytes': sizeBytes,
    };
  }
}

/// Vendor application summary linked to an existing verified customer (`uid`).
/// Confidential business, contact, and tax fields are encrypted server-side.
class VendorApplication {
  const VendorApplication({
    required this.applicationId,
    required this.uid,
    required this.serviceCategories,
    required this.serviceSpecialties,
    required this.portfolioReferences,
    required this.complianceDocumentReferences,
    required this.status,
    this.submittedAt,
    this.reviewedAt,
    this.rejectionReason,
  });

  final String applicationId;
  final String uid;
  final List<String> serviceCategories;
  final List<String> serviceSpecialties;
  final List<UploadedDocumentRef> portfolioReferences;
  final List<UploadedDocumentRef> complianceDocumentReferences;
  final VendorApplicationStatus status;
  final DateTime? submittedAt;
  final DateTime? reviewedAt;
  final String? rejectionReason;

  factory VendorApplication.fromFirestore(
    DocumentSnapshot<Map<String, dynamic>> doc,
  ) {
    final data = doc.data() ?? <String, dynamic>{};
    final portfolioRaw = (data['portfolioReferences'] as List<dynamic>?) ?? [];
    final complianceRaw =
        (data['complianceDocumentReferences'] as List<dynamic>?) ?? [];

    return VendorApplication(
      applicationId: (data['applicationId'] as String?) ?? doc.id,
      uid: (data['uid'] as String?) ?? doc.id,
      serviceCategories: List<String>.from(
        (data['serviceCategories'] as List<dynamic>?) ?? const [],
      ),
      serviceSpecialties: List<String>.from(
        (data['serviceSpecialties'] as List<dynamic>?) ?? const [],
      ),
      portfolioReferences: portfolioRaw
          .whereType<Map<String, dynamic>>()
          .map(UploadedDocumentRef.fromMap)
          .toList(),
      complianceDocumentReferences: complianceRaw
          .whereType<Map<String, dynamic>>()
          .map(UploadedDocumentRef.fromMap)
          .toList(),
      status: VendorApplicationStatus.fromString(
        data['applicationStatus'] as String?,
      ),
      submittedAt: (data['submittedAt'] as Timestamp?)?.toDate(),
      reviewedAt: (data['reviewedAt'] as Timestamp?)?.toDate(),
      rejectionReason: data['rejectionReason'] as String?,
    );
  }
}
