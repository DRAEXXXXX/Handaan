import 'package:cloud_functions/cloud_functions.dart';
import 'package:firebase_core/firebase_core.dart';

import '../../../core/services/handaan_api_client.dart';
import '../models/system_admin_ops_models.dart';

/// Validates that [rawUrl] is an HTTP(S) URL with a non-empty host and not expired.
String? normalizeValidDocumentUrl(String? rawUrl, {DateTime? expiresAt}) {
  if (expiresAt != null && !expiresAt.isAfter(DateTime.now())) {
    return null;
  }
  final trimmed = rawUrl?.trim();
  if (trimmed == null || trimmed.isEmpty) return null;
  final uri = Uri.tryParse(trimmed);
  if (uri == null ||
      (uri.scheme != 'https' && uri.scheme != 'http') ||
      uri.host.isEmpty) {
    return null;
  }
  return trimmed;
}

/// Parses optional signed-URL expiration timestamps from backend or callable maps.
DateTime? parseDocumentExpiresAt(Map<String, dynamic> map) {
  final expMsRaw = map['expiresAtMs'];
  if (expMsRaw is num) {
    return DateTime.fromMillisecondsSinceEpoch(expMsRaw.toInt());
  }
  if (expMsRaw != null) {
    final parsed = int.tryParse(expMsRaw.toString());
    if (parsed != null) {
      return DateTime.fromMillisecondsSinceEpoch(parsed);
    }
  }
  final expIso = map['expires_at']?.toString() ?? map['expiresAt']?.toString();
  if (expIso != null && expIso.trim().isNotEmpty) {
    return DateTime.tryParse(expIso.trim());
  }
  return null;
}

/// Resolves [FirebaseFunctions] from an explicit test override or initialized runtime app.
FirebaseFunctions? resolveRuntimeFunctions(FirebaseFunctions? override) {
  if (override != null) return override;
  try {
    return Firebase.apps.isNotEmpty ? FirebaseFunctions.instance : null;
  } catch (_) {
    return null;
  }
}

/// Invokes a KMS document-access Cloud Function and validates its map payload safely.
Future<Map<String, dynamic>> invokeKmsDocumentCallable({
  required FirebaseFunctions functions,
  required String functionName,
  required Map<String, dynamic> payload,
}) async {
  try {
    final callable = functions.httpsCallable(functionName);
    final res = await callable.call<dynamic>(payload);
    final raw = res.data;
    if (raw is! Map) {
      throw const HandaanApiException(
        'Received an invalid authorized document response.',
        statusCode: 502,
      );
    }
    return Map<String, dynamic>.from(raw);
  } on HandaanApiException {
    rethrow;
  } on FirebaseFunctionsException catch (e) {
    switch (e.code) {
      case 'permission-denied':
        throw const HandaanApiException(
          'You do not have permission to access verification documents.',
          statusCode: 403,
        );
      case 'unauthenticated':
        throw const HandaanApiException(
          'Your administrative session expired. Please sign in again.',
          statusCode: 401,
        );
      case 'not-found':
        throw const HandaanApiException(
          'Authorized document record could not be found.',
          statusCode: 404,
        );
      default:
        throw const HandaanApiException(
          'Unable to retrieve authorized document access URL. Please try again.',
          statusCode: 502,
        );
    }
  } catch (_) {
    throw const HandaanApiException(
      'Unable to retrieve authorized document access URL. Please try again.',
      statusCode: 502,
    );
  }
}

/// Parses an optional callable document entry map, rejecting non-map payloads.
AuthorizedDocumentAccess? parseCallableDocumentMap(dynamic raw) {
  if (raw == null) return null;
  if (raw is! Map) {
    throw const HandaanApiException(
      'Received an invalid authorized document response.',
      statusCode: 502,
    );
  }
  return AuthorizedDocumentAccess.fromMap(Map<String, dynamic>.from(raw));
}

/// Parses a callable list of document entries, rejecting malformed payloads.
List<AuthorizedDocumentAccess> parseCallableDocumentList(dynamic raw) {
  if (raw == null) return const [];
  if (raw is! List) {
    throw const HandaanApiException(
      'Received an invalid authorized document response.',
      statusCode: 502,
    );
  }
  final docs = <AuthorizedDocumentAccess>[];
  for (final item in raw) {
    if (item is! Map) {
      throw const HandaanApiException(
        'Received an invalid authorized document response.',
        statusCode: 502,
      );
    }
    docs.add(AuthorizedDocumentAccess.fromMap(Map<String, dynamic>.from(item)));
  }
  return docs;
}

/// Merges base document metadata with KMS-hydrated signed URLs by filename or index.
List<AuthorizedDocumentAccess> mergeDocumentLists(
  List<AuthorizedDocumentAccess> base,
  List<AuthorizedDocumentAccess> signed,
) {
  if (base.isEmpty) return signed;
  if (signed.isEmpty) return base;
  return List<AuthorizedDocumentAccess>.generate(base.length, (index) {
    final current = base[index];
    if (current.hasUsableAccessUrl) return current;
    AuthorizedDocumentAccess? match;
    final targetName = current.fileName.trim().toLowerCase();
    if (targetName.isNotEmpty) {
      for (final candidate in signed) {
        if (candidate.fileName.trim().toLowerCase() == targetName) {
          match = candidate;
          break;
        }
      }
    }
    match ??= index < signed.length ? signed[index] : null;
    if (match == null) return current;
    return current.mergeWithSigned(match);
  });
}

/// Queue summary item returned by customer verification queue endpoints.
class VerificationQueueItem {
  const VerificationQueueItem({
    required this.uid,
    this.verificationId = '',
    required this.customerName,
    this.email = '',
    required this.verificationStatus,
    this.submittedAt,
    this.reviewedAt,
  });

  final String uid;
  final String verificationId;
  final String customerName;
  final String email;
  final String verificationStatus;
  final DateTime? submittedAt;
  final DateTime? reviewedAt;

  String get lookupId => verificationId.isNotEmpty ? verificationId : uid;

  factory VerificationQueueItem.fromMap(Map<String, dynamic> map) {
    final submittedMs = map['submittedAtMs'] as int?;
    final reviewedMs = map['reviewedAtMs'] as int?;
    return VerificationQueueItem(
      uid: (map['user_id'] ?? map['uid'] ?? '').toString(),
      verificationId: (map['verification_id'] ?? '').toString(),
      customerName:
          (map['customer_name'] ?? map['customerName'] ?? '').toString(),
      email: (map['email'] ?? '').toString(),
      verificationStatus:
          (map['verification_status'] ??
                  map['verificationStatus'] ??
                  'submitted')
              .toString(),
      submittedAt: map['submitted_at'] != null
          ? DateTime.tryParse(map['submitted_at'].toString())
          : (submittedMs != null
                ? DateTime.fromMillisecondsSinceEpoch(submittedMs)
                : null),
      reviewedAt: map['reviewed_at'] != null
          ? DateTime.tryParse(map['reviewed_at'].toString())
          : (reviewedMs != null
                ? DateTime.fromMillisecondsSinceEpoch(reviewedMs)
                : null),
    );
  }
}

/// Authorized document reference with time-limited access URL.
class AuthorizedDocumentAccess {
  const AuthorizedDocumentAccess({
    required this.fileName,
    required this.sizeBytes,
    this.accessUrl,
    this.expiresAt,
  });

  final String fileName;
  final int sizeBytes;
  final String? accessUrl;
  final DateTime? expiresAt;

  bool get isExpired =>
      expiresAt != null && !expiresAt!.isAfter(DateTime.now());

  bool get hasUsableAccessUrl =>
      accessUrl != null && accessUrl!.isNotEmpty && !isExpired;

  bool get needsSignedUrl => !hasUsableAccessUrl;

  AuthorizedDocumentAccess mergeWithSigned(AuthorizedDocumentAccess signed) {
    final resolvedFileName =
        fileName.isNotEmpty ? fileName : signed.fileName;
    final resolvedSize = sizeBytes > 0 ? sizeBytes : signed.sizeBytes;
    final resolvedUrl = normalizeValidDocumentUrl(
      signed.accessUrl,
      expiresAt: signed.expiresAt,
    );
    return AuthorizedDocumentAccess(
      fileName: resolvedFileName,
      sizeBytes: resolvedSize,
      accessUrl: resolvedUrl,
      expiresAt: signed.expiresAt ?? expiresAt,
    );
  }

  factory AuthorizedDocumentAccess.fromMap(Map<String, dynamic> map) {
    final exp = parseDocumentExpiresAt(map);
    final storageRef = map['storage_reference']?.toString();
    final rawUrl = map['accessUrl']?.toString() ?? storageRef;
    return AuthorizedDocumentAccess(
      fileName: (map['file_name'] ?? map['fileName'] ?? '').toString(),
      sizeBytes:
          ((map['file_size_bytes'] ?? map['sizeBytes']) as num?)?.toInt() ?? 0,
      accessUrl: normalizeValidDocumentUrl(rawUrl, expiresAt: exp),
      expiresAt: exp,
    );
  }
}

/// Full verification details returned from FastAPI with optional KMS-decrypted URLs.
class VerificationReviewDetails {
  const VerificationReviewDetails({
    required this.uid,
    this.firebaseUid,
    this.verificationId = '',
    required this.customerName,
    required this.email,
    required this.username,
    required this.verificationStatus,
    required this.residentialAddress,
    required this.primaryContactNumber,
    required this.backupContactNumber,
    required this.billingAddress,
    this.identificationDocument,
    this.faceVerification,
    this.rejectionReason,
    this.submittedAt,
    this.reviewedAt,
    this.reviewHistory = const [],
  });

  final String uid;
  final String? firebaseUid;
  final String verificationId;
  final String customerName;
  final String email;
  final String username;
  final String verificationStatus;
  final String residentialAddress;
  final String primaryContactNumber;
  final String backupContactNumber;
  final String billingAddress;
  final AuthorizedDocumentAccess? identificationDocument;
  final AuthorizedDocumentAccess? faceVerification;
  final String? rejectionReason;
  final DateTime? submittedAt;
  final DateTime? reviewedAt;
  final List<ReviewDecisionHistoryItem> reviewHistory;

  String get lookupId => verificationId.isNotEmpty ? verificationId : uid;

  factory VerificationReviewDetails.fromFastApiJson(Map<String, dynamic> json) {
    final contacts = ((json['contacts'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .toList();
    String primaryPhone = '';
    String backupPhone = '';
    for (final contact in contacts) {
      final kind = contact['contact_kind']?.toString() ?? '';
      final phone = contact['phone_number']?.toString() ?? '';
      if (kind == 'primary' && primaryPhone.isEmpty) {
        primaryPhone = phone;
      } else if (kind == 'backup' && backupPhone.isEmpty) {
        backupPhone = phone;
      }
    }

    final addresses = ((json['addresses'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .toList();
    String residential = '';
    String billing = '';
    for (final addr in addresses) {
      final line = [
        addr['street_line']?.toString() ?? '',
        addr['barangay']?.toString() ?? '',
        addr['city']?.toString() ?? '',
        addr['province']?.toString() ?? '',
        addr['postal_code']?.toString() ?? '',
      ].where((s) => s.trim().isNotEmpty).join(', ');
      final type = addr['address_type']?.toString() ?? '';
      if (type == 'billing') {
        billing = line;
      } else if (residential.isEmpty) {
        residential = line;
      }
    }
    if (billing.isEmpty) billing = residential;

    AuthorizedDocumentAccess? idDoc;
    final docs = ((json['identity_documents'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .toList();
    for (final doc in docs) {
      if (doc['document_type']?.toString() == 'government_id' || idDoc == null) {
        idDoc = AuthorizedDocumentAccess.fromMap(doc);
      }
    }

    final faceRef = json['face_verification_reference']?.toString();
    final faceDoc = (faceRef != null && faceRef.isNotEmpty)
        ? AuthorizedDocumentAccess(
            fileName: 'Face Verification Capture',
            sizeBytes: 0,
            accessUrl: normalizeValidDocumentUrl(faceRef),
          )
        : null;

    final history = ((json['review_history'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(ReviewDecisionHistoryItem.fromJson)
        .toList();

    final rawFirebaseUid = json['firebase_uid']?.toString().trim();

    return VerificationReviewDetails(
      uid: json['user_id']?.toString() ?? '',
      firebaseUid:
          (rawFirebaseUid != null && rawFirebaseUid.isNotEmpty)
              ? rawFirebaseUid
              : null,
      verificationId: json['verification_id']?.toString() ?? '',
      customerName: json['customer_name']?.toString() ?? '',
      email: json['email']?.toString() ?? '',
      username: json['username']?.toString() ?? '',
      verificationStatus: json['verification_status']?.toString() ?? 'submitted',
      residentialAddress: residential.isEmpty ? 'Not provided' : residential,
      primaryContactNumber:
          primaryPhone.isEmpty ? 'Not provided' : primaryPhone,
      backupContactNumber: backupPhone.isEmpty ? 'Not provided' : backupPhone,
      billingAddress: billing.isEmpty ? 'Not provided' : billing,
      identificationDocument: idDoc,
      faceVerification: faceDoc,
      rejectionReason: json['rejection_reason']?.toString(),
      submittedAt: DateTime.tryParse(json['submitted_at']?.toString() ?? ''),
      reviewedAt: DateTime.tryParse(json['reviewed_at']?.toString() ?? ''),
      reviewHistory: history,
    );
  }

  factory VerificationReviewDetails.fromMap(Map<String, dynamic> map) {
    if (map.containsKey('verification_id') || map.containsKey('user_id')) {
      return VerificationReviewDetails.fromFastApiJson(map);
    }
    final idMap = map['identificationDocument'] as Map<dynamic, dynamic>?;
    final faceMap = map['faceVerification'] as Map<dynamic, dynamic>?;
    final subMs = map['submittedAtMs'] as int?;
    final revMs = map['reviewedAtMs'] as int?;

    return VerificationReviewDetails(
      uid: (map['uid'] as String?) ?? '',
      firebaseUid: (map['firebaseUid'] as String?) ??
          ((map['uid'] as String?)?.isNotEmpty == true
              ? map['uid'] as String
              : null),
      customerName: (map['customerName'] as String?) ?? '',
      email: (map['email'] as String?) ?? '',
      username: (map['username'] as String?) ?? '',
      verificationStatus: (map['verificationStatus'] as String?) ?? 'submitted',
      residentialAddress: (map['residentialAddress'] as String?) ?? '',
      primaryContactNumber: (map['primaryContactNumber'] as String?) ?? '',
      backupContactNumber: (map['backupContactNumber'] as String?) ?? '',
      billingAddress: (map['billingAddress'] as String?) ?? '',
      identificationDocument: idMap != null
          ? AuthorizedDocumentAccess.fromMap(Map<String, dynamic>.from(idMap))
          : null,
      faceVerification: faceMap != null
          ? AuthorizedDocumentAccess.fromMap(Map<String, dynamic>.from(faceMap))
          : null,
      rejectionReason: map['rejectionReason'] as String?,
      submittedAt:
          subMs != null ? DateTime.fromMillisecondsSinceEpoch(subMs) : null,
      reviewedAt:
          revMs != null ? DateTime.fromMillisecondsSinceEpoch(revMs) : null,
    );
  }
}

/// Supported administrative actions for customer account verification.
enum VerificationReviewAction {
  markUnderReview('mark_under_review'),
  approve('approve'),
  reject('reject'),
  requestAdditionalInfo('request_additional_info');

  const VerificationReviewAction(this.value);
  final String value;
}

/// Canonical FastAPI-backed customer KYC verification service (Decision 1),
/// with optional Cloud Functions KMS signed-URL hydration when configured.
class VerificationReviewService {
  VerificationReviewService({
    HandaanApiClient? apiClient,
    FirebaseFunctions? functions,
  }) : _api = apiClient ?? HandaanApiClient(),
       _functionsOverride = functions;

  final HandaanApiClient _api;
  final FirebaseFunctions? _functionsOverride;

  Future<List<VerificationQueueItem>> getVerificationQueue({
    String? status,
  }) async {
    final json = await _api.get(
      '/api/admin/verifications',
      query: {
        'page': '1',
        'pageSize': '50',
        if (status != null && status.isNotEmpty) 'status': status,
      },
    );
    final itemsRaw = (json['items'] as List<dynamic>?) ?? const [];
    return itemsRaw
        .whereType<Map<String, dynamic>>()
        .map(VerificationQueueItem.fromMap)
        .toList();
  }

  Future<VerificationReviewDetails> getVerificationDetails(
    String verificationOrUid,
  ) async {
    final json = await _api.get('/api/admin/verifications/$verificationOrUid');
    final details = VerificationReviewDetails.fromFastApiJson(json);

    final needsIdUrl = details.identificationDocument?.needsSignedUrl ?? false;
    final needsFaceUrl = details.faceVerification?.needsSignedUrl ?? false;
    if (!needsIdUrl && !needsFaceUrl) {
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
      functionName: 'getVerificationDetails',
      payload: {'targetUid': targetUid},
    );
    final signedId = parseCallableDocumentMap(cfData['identificationDocument']);
    final signedFace = parseCallableDocumentMap(cfData['faceVerification']);

    final resolvedId = details.identificationDocument == null
        ? signedId
        : (details.identificationDocument!.hasUsableAccessUrl || signedId == null
              ? details.identificationDocument
              : details.identificationDocument!.mergeWithSigned(signedId));
    final resolvedFace = details.faceVerification == null
        ? signedFace
        : (details.faceVerification!.hasUsableAccessUrl || signedFace == null
              ? details.faceVerification
              : details.faceVerification!.mergeWithSigned(signedFace));

    return VerificationReviewDetails(
      uid: details.uid,
      firebaseUid: details.firebaseUid,
      verificationId: details.verificationId,
      customerName: details.customerName,
      email: details.email,
      username: details.username,
      verificationStatus: details.verificationStatus,
      residentialAddress: details.residentialAddress,
      primaryContactNumber: details.primaryContactNumber,
      backupContactNumber: details.backupContactNumber,
      billingAddress: details.billingAddress,
      identificationDocument: resolvedId,
      faceVerification: resolvedFace,
      rejectionReason: details.rejectionReason,
      submittedAt: details.submittedAt,
      reviewedAt: details.reviewedAt,
      reviewHistory: details.reviewHistory,
    );
  }

  Future<void> reviewCustomerVerification({
    required String targetUid,
    required VerificationReviewAction action,
    String? reason,
  }) async {
    await _api.post(
      '/api/admin/verifications/$targetUid/decision',
      body: {
        'action': action.value,
        if (reason != null && reason.trim().isNotEmpty) 'reason': reason.trim(),
      },
    );
  }
}
