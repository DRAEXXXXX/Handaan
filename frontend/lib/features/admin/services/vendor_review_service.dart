import 'package:cloud_functions/cloud_functions.dart';

import '../../../core/services/handaan_api_client.dart';
import '../models/system_admin_ops_models.dart';
import 'verification_review_service.dart';

/// Queue summary item returned by vendor application queue endpoints.
class VendorApplicationQueueItem {
  const VendorApplicationQueueItem({
    required this.applicationId,
    required this.uid,
    required this.businessName,
    required this.applicantName,
    required this.serviceCategories,
    required this.applicationStatus,
    this.submittedAt,
    this.reviewedAt,
  });

  final String applicationId;
  final String uid;
  final String businessName;
  final String applicantName;
  final List<String> serviceCategories;
  final String applicationStatus;
  final DateTime? submittedAt;
  final DateTime? reviewedAt;

  factory VendorApplicationQueueItem.fromMap(Map<String, dynamic> map) {
    final subMs = map['submittedAtMs'] as int?;
    final revMs = map['reviewedAtMs'] as int?;
    return VendorApplicationQueueItem(
      applicationId:
          (map['application_id'] ?? map['applicationId'] ?? '').toString(),
      uid: (map['user_id'] ?? map['uid'] ?? '').toString(),
      businessName:
          (map['business_name'] ?? map['businessName'] ?? '').toString(),
      applicantName:
          (map['applicant_name'] ?? map['applicantName'] ?? '').toString(),
      serviceCategories: List<String>.from(
        ((map['service_categories'] ?? map['serviceCategories'])
                as List<dynamic>?) ??
            const [],
      ),
      applicationStatus:
          (map['application_status'] ??
                  map['applicationStatus'] ??
                  'submitted')
              .toString(),
      submittedAt: map['submitted_at'] != null
          ? DateTime.tryParse(map['submitted_at'].toString())
          : (subMs != null
                ? DateTime.fromMillisecondsSinceEpoch(subMs)
                : null),
      reviewedAt: map['reviewed_at'] != null
          ? DateTime.tryParse(map['reviewed_at'].toString())
          : (revMs != null
                ? DateTime.fromMillisecondsSinceEpoch(revMs)
                : null),
    );
  }
}

/// Full 5-section vendor application details returned from FastAPI.
class VendorApplicationReviewDetails {
  const VendorApplicationReviewDetails({
    required this.applicationId,
    required this.uid,
    this.firebaseUid,
    required this.applicantName,
    this.applicantEmail = '',
    required this.applicantVerificationStatus,
    required this.applicationStatus,
    required this.businessDetails,
    required this.contactDetails,
    required this.serviceCategories,
    required this.serviceSpecialties,
    this.serviceDescriptions,
    required this.portfolioDocuments,
    required this.complianceDocuments,
    required this.taxTin,
    required this.payoutOnboardingReference,
    required this.termsAcceptance,
    this.rejectionReason,
    this.submittedAt,
    this.reviewedAt,
    this.reviewHistory = const [],
  });

  final String applicationId;
  final String uid;
  final String? firebaseUid;
  final String applicantName;
  final String applicantEmail;
  final String applicantVerificationStatus;
  final String applicationStatus;
  final Map<String, dynamic> businessDetails;
  final Map<String, dynamic> contactDetails;
  final List<String> serviceCategories;
  final List<String> serviceSpecialties;
  final String? serviceDescriptions;
  final List<AuthorizedDocumentAccess> portfolioDocuments;
  final List<AuthorizedDocumentAccess> complianceDocuments;
  final String taxTin;
  final Map<String, dynamic> payoutOnboardingReference;
  final Map<String, dynamic> termsAcceptance;
  final String? rejectionReason;
  final DateTime? submittedAt;
  final DateTime? reviewedAt;
  final List<ReviewDecisionHistoryItem> reviewHistory;

  factory VendorApplicationReviewDetails.fromFastApiJson(
    Map<String, dynamic> json,
  ) {
    final bizRaw =
        (json['business_details'] as Map<String, dynamic>?) ?? const {};
    final contactsList = ((json['contacts'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .toList();
    final primaryContact =
        contactsList.isNotEmpty ? contactsList.first : const <String, dynamic>{};

    final portfolioRaw =
        ((json['portfolio_references'] as List<dynamic>?) ?? const [])
            .whereType<Map<String, dynamic>>()
            .toList();
    final permitsRaw = ((json['permits'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .toList();
    final payoutRaw =
        (json['payout_onboarding'] as Map<String, dynamic>?) ?? const {};

    final history = ((json['review_history'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(ReviewDecisionHistoryItem.fromJson)
        .toList();

    final rawFirebaseUid = json['firebase_uid']?.toString().trim();

    return VendorApplicationReviewDetails(
      applicationId: json['application_id']?.toString() ?? '',
      uid: json['user_id']?.toString() ?? '',
      firebaseUid:
          (rawFirebaseUid != null && rawFirebaseUid.isNotEmpty)
              ? rawFirebaseUid
              : null,
      applicantName: json['applicant_name']?.toString() ?? '',
      applicantEmail: json['applicant_email']?.toString() ?? '',
      applicantVerificationStatus:
          json['applicant_verification_status']?.toString() ?? 'unverified',
      applicationStatus: json['application_status']?.toString() ?? 'submitted',
      businessDetails: {
        'legalBusinessName': bizRaw['legal_business_name']?.toString() ?? '',
        'businessType': bizRaw['business_entity_type']?.toString() ?? '',
        'businessAddress': bizRaw['business_address']?.toString() ?? '',
        'operatingAddress': bizRaw['operating_address']?.toString() ?? '',
        'serviceCoverageArea': bizRaw['service_coverage']?.toString() ?? '',
        'yearsInOperation': bizRaw['years_in_operation']?.toString() ?? '',
        'numberOfStaff': bizRaw['number_of_staff']?.toString() ?? '',
      },
      contactDetails: {
        'contactPerson': primaryContact['full_name']?.toString() ?? '',
        'role': primaryContact['role_title']?.toString() ?? '',
        'mainPhone': primaryContact['main_phone']?.toString() ?? '',
        'backupPhone': primaryContact['backup_phone']?.toString() ?? '',
        'businessEmail': primaryContact['email']?.toString() ?? '',
      },
      serviceCategories: List<String>.from(
        (json['service_categories'] as List<dynamic>?) ?? const [],
      ),
      serviceSpecialties: List<String>.from(
        (json['service_specialties'] as List<dynamic>?) ?? const [],
      ),
      serviceDescriptions: json['service_descriptions']?.toString(),
      portfolioDocuments: portfolioRaw.map((p) {
        final exp = parseDocumentExpiresAt(p);
        final ref =
            p['accessUrl']?.toString() ??
            p['url']?.toString() ??
            p['storage_reference']?.toString();
        return AuthorizedDocumentAccess(
          fileName: (p['title'] ?? p['file_name'] ?? 'Portfolio item')
              .toString(),
          sizeBytes: (p['file_size_bytes'] as num?)?.toInt() ?? 0,
          accessUrl: normalizeValidDocumentUrl(ref, expiresAt: exp),
          expiresAt: exp,
        );
      }).toList(),
      complianceDocuments: permitsRaw.map((perm) {
        final exp = parseDocumentExpiresAt(perm);
        final ref =
            perm['accessUrl']?.toString() ??
            perm['storage_reference']?.toString();
        return AuthorizedDocumentAccess(
          fileName:
              (perm['file_name'] ?? perm['permit_type'] ?? 'Permit').toString(),
          sizeBytes: (perm['file_size_bytes'] as num?)?.toInt() ?? 0,
          accessUrl: normalizeValidDocumentUrl(ref, expiresAt: exp),
          expiresAt: exp,
        );
      }).toList(),
      taxTin: json['tax_identification_masked']?.toString() ?? 'Not provided',
      payoutOnboardingReference: {
        'payoutMethod': payoutRaw['payout_method']?.toString() ?? 'Not linked',
        'accountHolderName': payoutRaw['account_holder']?.toString() ?? '',
        'maskedAccountNumber':
            payoutRaw['masked_account_number']?.toString() ?? '',
      },
      termsAcceptance: {
        'taxAcknowledged': json['tax_acknowledged'] == true,
        'termsAccepted': json['terms_accepted'] == true,
      },
      rejectionReason: json['rejection_reason']?.toString(),
      submittedAt: DateTime.tryParse(json['submitted_at']?.toString() ?? ''),
      reviewedAt: DateTime.tryParse(json['reviewed_at']?.toString() ?? ''),
      reviewHistory: history,
    );
  }

  factory VendorApplicationReviewDetails.fromMap(Map<String, dynamic> map) {
    if (map.containsKey('application_id')) {
      return VendorApplicationReviewDetails.fromFastApiJson(map);
    }
    final portfolioRaw = (map['portfolioDocuments'] as List<dynamic>?) ?? const [];
    final complianceRaw =
        (map['complianceDocuments'] as List<dynamic>?) ?? const [];
    final subMs = map['submittedAtMs'] as int?;
    final revMs = map['reviewedAtMs'] as int?;

    return VendorApplicationReviewDetails(
      applicationId: (map['applicationId'] as String?) ?? '',
      uid: (map['uid'] as String?) ?? '',
      firebaseUid: (map['firebaseUid'] as String?) ??
          ((map['uid'] as String?)?.isNotEmpty == true
              ? map['uid'] as String
              : null),
      applicantName: (map['applicantName'] as String?) ?? '',
      applicantVerificationStatus:
          (map['applicantVerificationStatus'] as String?) ?? '',
      applicationStatus: (map['applicationStatus'] as String?) ?? 'submitted',
      businessDetails: Map<String, dynamic>.from(
        (map['businessDetails'] as Map<dynamic, dynamic>?) ?? {},
      ),
      contactDetails: Map<String, dynamic>.from(
        (map['contactDetails'] as Map<dynamic, dynamic>?) ?? {},
      ),
      serviceCategories: List<String>.from(
        (map['serviceCategories'] as List<dynamic>?) ?? const [],
      ),
      serviceSpecialties: List<String>.from(
        (map['serviceSpecialties'] as List<dynamic>?) ?? const [],
      ),
      portfolioDocuments: portfolioRaw
          .whereType<Map<dynamic, dynamic>>()
          .map(
            (m) => AuthorizedDocumentAccess.fromMap(
              Map<String, dynamic>.from(m),
            ),
          )
          .toList(),
      complianceDocuments: complianceRaw
          .whereType<Map<dynamic, dynamic>>()
          .map(
            (m) => AuthorizedDocumentAccess.fromMap(
              Map<String, dynamic>.from(m),
            ),
          )
          .toList(),
      taxTin: (map['taxTin'] as String?) ?? '',
      payoutOnboardingReference: Map<String, dynamic>.from(
        (map['payoutOnboardingReference'] as Map<dynamic, dynamic>?) ?? {},
      ),
      termsAcceptance: Map<String, dynamic>.from(
        (map['termsAcceptance'] as Map<dynamic, dynamic>?) ?? {},
      ),
      rejectionReason: map['rejectionReason'] as String?,
      submittedAt:
          subMs != null ? DateTime.fromMillisecondsSinceEpoch(subMs) : null,
      reviewedAt:
          revMs != null ? DateTime.fromMillisecondsSinceEpoch(revMs) : null,
    );
  }
}

/// Supported administrative actions for vendor applications.
enum VendorReviewAction {
  markUnderReview('mark_under_review'),
  approve('approve'),
  reject('reject'),
  requestAdditionalInfo('request_additional_info');

  const VendorReviewAction(this.value);
  final String value;
}

/// Canonical FastAPI-backed vendor application review service (Decision 1).
class VendorReviewService {
  VendorReviewService({
    HandaanApiClient? apiClient,
    FirebaseFunctions? functions,
  }) : _api = apiClient ?? HandaanApiClient(),
       _functionsOverride = functions;

  final HandaanApiClient _api;
  final FirebaseFunctions? _functionsOverride;

  Future<List<VendorApplicationQueueItem>> getVendorApplicationQueue({
    String? status,
  }) async {
    final json = await _api.get(
      '/api/admin/vendor-applications',
      query: {
        'page': '1',
        'pageSize': '50',
        if (status != null && status.isNotEmpty) 'status': status,
      },
    );
    final itemsRaw = (json['items'] as List<dynamic>?) ?? const [];
    return itemsRaw
        .whereType<Map<String, dynamic>>()
        .map(VendorApplicationQueueItem.fromMap)
        .toList();
  }

  Future<VendorApplicationReviewDetails> getVendorApplicationDetails(
    String applicationId,
  ) async {
    final json = await _api.get('/api/admin/vendor-applications/$applicationId');
    final details = VendorApplicationReviewDetails.fromFastApiJson(json);

    final needsSigned =
        details.portfolioDocuments.any((d) => d.needsSignedUrl) ||
        details.complianceDocuments.any((d) => d.needsSignedUrl);
    if (!needsSigned) {
      return details;
    }

    final functions = resolveRuntimeFunctions(_functionsOverride);
    if (functions == null) {
      return details;
    }

    final targetUid = details.firebaseUid?.trim() ?? '';
    if (targetUid.isEmpty) {
      throw const HandaanApiException(
        'Document access unavailable: missing Firebase account reference.',
        statusCode: 422,
      );
    }

    final cfData = await invokeKmsDocumentCallable(
      functions: functions,
      functionName: 'getVendorApplicationDetails',
      payload: {'applicationId': targetUid},
    );
    final signedPortfolio = parseCallableDocumentList(
      cfData['portfolioDocuments'],
    );
    final signedCompliance = parseCallableDocumentList(
      cfData['complianceDocuments'],
    );

    return VendorApplicationReviewDetails(
      applicationId: details.applicationId,
      uid: details.uid,
      firebaseUid: details.firebaseUid,
      applicantName: details.applicantName,
      applicantEmail: details.applicantEmail,
      applicantVerificationStatus: details.applicantVerificationStatus,
      applicationStatus: details.applicationStatus,
      businessDetails: details.businessDetails,
      contactDetails: details.contactDetails,
      serviceCategories: details.serviceCategories,
      serviceSpecialties: details.serviceSpecialties,
      serviceDescriptions: details.serviceDescriptions,
      portfolioDocuments: mergeDocumentLists(
        details.portfolioDocuments,
        signedPortfolio,
      ),
      complianceDocuments: mergeDocumentLists(
        details.complianceDocuments,
        signedCompliance,
      ),
      taxTin: details.taxTin,
      payoutOnboardingReference: details.payoutOnboardingReference,
      termsAcceptance: details.termsAcceptance,
      rejectionReason: details.rejectionReason,
      submittedAt: details.submittedAt,
      reviewedAt: details.reviewedAt,
      reviewHistory: details.reviewHistory,
    );
  }

  Future<void> reviewVendorApplication({
    required String applicationId,
    required VendorReviewAction action,
    String? reason,
  }) async {
    await _api.post(
      '/api/admin/vendor-applications/$applicationId/decision',
      body: {
        'action': action.value,
        if (reason != null && reason.trim().isNotEmpty) 'reason': reason.trim(),
      },
    );
  }
}
