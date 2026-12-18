import 'dart:convert';

import 'package:cloud_functions/cloud_functions.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:frontend/core/services/handaan_api_client.dart';
import 'package:frontend/features/admin/services/vendor_review_service.dart';
import 'package:frontend/features/admin/services/verification_review_service.dart';

class _FakeHttpsCallableResult<T> extends Fake
    implements HttpsCallableResult<T> {
  _FakeHttpsCallableResult(this._data);
  final T _data;

  @override
  T get data => _data;
}

class _FakeHttpsCallable extends Fake implements HttpsCallable {
  _FakeHttpsCallable(this.name, this.onCall);

  final String name;
  final Future<dynamic> Function(String name, dynamic parameters) onCall;

  @override
  Future<HttpsCallableResult<T>> call<T>([dynamic parameters]) async {
    final result = await onCall(name, parameters);
    return _FakeHttpsCallableResult<T>(result as T);
  }
}

class _FakeFirebaseFunctions extends Fake implements FirebaseFunctions {
  _FakeFirebaseFunctions(this.onCall);

  final Future<dynamic> Function(String name, dynamic parameters) onCall;
  final List<({String name, dynamic parameters})> calls = [];

  @override
  HttpsCallable httpsCallable(
    String functionName, {
    HttpsCallableOptions? options,
  }) {
    return _FakeHttpsCallable(functionName, (name, params) {
      calls.add((name: name, parameters: params));
      return onCall(name, params);
    });
  }
}

HandaanApiClient _mockJsonClient(Map<String, dynamic> payload) {
  return HandaanApiClient(
    baseUrl: 'http://localhost:8000',
    tokenProvider: () async => 'test-token',
    httpClient: MockClient(
      (_) async => http.Response(jsonEncode(payload), 200),
    ),
  );
}

Map<String, dynamic> _verificationPayload({
  String? firebaseUid = 'fb_cust_uid_123',
  String idStorageRef = 'verifications/fb_cust_uid_123/gov_id.enc',
  String faceRef = 'verifications/fb_cust_uid_123/face_capture.enc',
  String? idExpiresAtIso,
}) {
  return {
    'verification_id': '11111111-1111-1111-1111-111111111111',
    'user_id': '22222222-2222-2222-2222-222222222222',
    'firebase_uid': firebaseUid,
    'customer_name': 'Maria Clara',
    'email': 'maria@handaan.test',
    'username': 'mariaclara',
    'verification_status': 'submitted',
    'face_verification_reference': faceRef,
    'face_verification_result': 'pending',
    'rejection_reason': null,
    'submitted_at': '2026-12-08T10:00:00Z',
    'reviewed_at': null,
    'contacts': const [],
    'addresses': const [],
    'identity_documents': [
      {
        'document_type': 'government_id',
        'file_name': 'philsys_id.png',
        'file_size_bytes': 204800,
        'storage_reference': idStorageRef,
        'expires_at': ?idExpiresAtIso,
      },
    ],
    'review_history': const [],
  };
}

Map<String, dynamic> _vendorPayload({
  String? firebaseUid = 'fb_vendor_uid_456',
  String portfolioRef = 'vendor_applications/fb_vendor_uid_456/portfolio_1.jpg',
  String permitRef = 'vendor_applications/fb_vendor_uid_456/dti_permit.pdf',
}) {
  return {
    'application_id': '33333333-3333-3333-3333-333333333333',
    'user_id': '44444444-4444-4444-4444-444444444444',
    'firebase_uid': firebaseUid,
    'applicant_name': 'Davao Fiesta Catering',
    'applicant_email': 'catering@handaan.test',
    'applicant_verification_status': 'approved',
    'application_status': 'under_review',
    'service_categories': const ['Catering'],
    'service_specialties': const ['Buffet'],
    'service_descriptions': 'Full-service catering',
    'portfolio_references': [
      {
        'title': 'Wedding Setup',
        'file_size_bytes': 102400,
        'storage_reference': portfolioRef,
      },
    ],
    'tax_identification_masked': '***-***-789-000',
    'tax_acknowledged': true,
    'terms_accepted': true,
    'rejection_reason': null,
    'submitted_at': '2026-12-08T10:00:00Z',
    'reviewed_at': null,
    'business_details': null,
    'contacts': const [],
    'permits': [
      {
        'permit_type': 'DTI Certificate',
        'file_name': 'dti_permit.pdf',
        'file_size_bytes': 512000,
        'storage_reference': permitRef,
      },
    ],
    'payout_onboarding': null,
    'review_history': const [],
  };
}

void main() {
  group('Milestone 5 Phase 3 — KMS Signed-URL Runtime Fallback', () {
    test(
      'skips Cloud Functions when FastAPI already provides valid HTTPS document URLs',
      () async {
        final fakeFunctions = _FakeFirebaseFunctions(
          (_, _) async => throw StateError('Cloud Function should not be called'),
        );

        final verService = VerificationReviewService(
          apiClient: _mockJsonClient(
            _verificationPayload(
              idStorageRef: 'https://res.cloudinary.com/handaan/image/id.png',
              faceRef: 'https://res.cloudinary.com/handaan/image/face.png',
            ),
          ),
          functions: fakeFunctions,
        );
        final verDetails = await verService.getVerificationDetails(
          '11111111-1111-1111-1111-111111111111',
        );
        expect(fakeFunctions.calls, isEmpty);
        expect(
          verDetails.identificationDocument?.accessUrl,
          'https://res.cloudinary.com/handaan/image/id.png',
        );
        expect(
          verDetails.faceVerification?.accessUrl,
          'https://res.cloudinary.com/handaan/image/face.png',
        );

        final venService = VendorReviewService(
          apiClient: _mockJsonClient(
            _vendorPayload(
              portfolioRef: 'https://res.cloudinary.com/handaan/portfolio/1.jpg',
              permitRef: 'https://res.cloudinary.com/handaan/permits/dti.pdf',
            ),
          ),
          functions: fakeFunctions,
        );
        final venDetails = await venService.getVendorApplicationDetails(
          '33333333-3333-3333-3333-333333333333',
        );
        expect(fakeFunctions.calls, isEmpty);
        expect(
          venDetails.portfolioDocuments.single.accessUrl,
          'https://res.cloudinary.com/handaan/portfolio/1.jpg',
        );
        expect(
          venDetails.complianceDocuments.single.accessUrl,
          'https://res.cloudinary.com/handaan/permits/dti.pdf',
        );
      },
    );

    test(
      'hydrates null accessUrls via Cloud Functions using firebase_uid for both KYC and Vendor applications',
      () async {
        final futureExpMs = DateTime.now()
            .add(const Duration(minutes: 15))
            .millisecondsSinceEpoch;
        final fakeFunctions = _FakeFirebaseFunctions((name, params) async {
          if (name == 'getVerificationDetails') {
            return {
              'uid': 'fb_cust_uid_123',
              'identificationDocument': {
                'fileName': 'philsys_id.png',
                'sizeBytes': 204800,
                'accessUrl': 'https://storage.googleapis.com/signed/gov_id?sig=ok',
                'expiresAtMs': futureExpMs,
              },
              'faceVerification': {
                'fileName': 'face_capture.jpg',
                'sizeBytes': 95000,
                'accessUrl': 'https://storage.googleapis.com/signed/face?sig=ok',
                'expiresAtMs': futureExpMs,
              },
            };
          }
          if (name == 'getVendorApplicationDetails') {
            return {
              'applicationId': 'fb_vendor_uid_456',
              'portfolioDocuments': [
                {
                  'fileName': 'Wedding Setup',
                  'sizeBytes': 102400,
                  'accessUrl':
                      'https://storage.googleapis.com/signed/portfolio?sig=ok',
                  'expiresAtMs': futureExpMs,
                },
              ],
              'complianceDocuments': [
                {
                  'fileName': 'dti_permit.pdf',
                  'sizeBytes': 512000,
                  'accessUrl':
                      'https://storage.googleapis.com/signed/dti_permit?sig=ok',
                  'expiresAtMs': futureExpMs,
                },
              ],
            };
          }
          throw ArgumentError('Unexpected callable $name');
        });

        final verService = VerificationReviewService(
          apiClient: _mockJsonClient(_verificationPayload()),
          functions: fakeFunctions,
        );
        final verDetails = await verService.getVerificationDetails(
          '11111111-1111-1111-1111-111111111111',
        );
        expect(fakeFunctions.calls, hasLength(1));
        expect(fakeFunctions.calls.single.name, 'getVerificationDetails');
        expect(fakeFunctions.calls.single.parameters, {
          'targetUid': 'fb_cust_uid_123',
        });
        expect(
          verDetails.identificationDocument?.accessUrl,
          'https://storage.googleapis.com/signed/gov_id?sig=ok',
        );
        expect(
          verDetails.faceVerification?.accessUrl,
          'https://storage.googleapis.com/signed/face?sig=ok',
        );
        expect(verDetails.identificationDocument?.isExpired, isFalse);

        final venService = VendorReviewService(
          apiClient: _mockJsonClient(_vendorPayload()),
          functions: fakeFunctions,
        );
        final venDetails = await venService.getVendorApplicationDetails(
          '33333333-3333-3333-3333-333333333333',
        );
        expect(fakeFunctions.calls, hasLength(2));
        expect(fakeFunctions.calls.last.name, 'getVendorApplicationDetails');
        expect(fakeFunctions.calls.last.parameters, {
          'applicationId': 'fb_vendor_uid_456',
        });
        expect(
          venDetails.portfolioDocuments.single.accessUrl,
          'https://storage.googleapis.com/signed/portfolio?sig=ok',
        );
        expect(
          venDetails.complianceDocuments.single.accessUrl,
          'https://storage.googleapis.com/signed/dti_permit?sig=ok',
        );
      },
    );

    test(
      'default service construction without Firebase.initializeApp safely preserves null accessUrl without leaking private storage paths',
      () async {
        final verService = VerificationReviewService(
          apiClient: _mockJsonClient(_verificationPayload()),
        );
        final verDetails = await verService.getVerificationDetails(
          '11111111-1111-1111-1111-111111111111',
        );
        expect(verDetails.identificationDocument?.accessUrl, isNull);
        expect(verDetails.faceVerification?.accessUrl, isNull);

        final venService = VendorReviewService(
          apiClient: _mockJsonClient(_vendorPayload()),
        );
        final venDetails = await venService.getVendorApplicationDetails(
          '33333333-3333-3333-3333-333333333333',
        );
        expect(venDetails.portfolioDocuments.single.accessUrl, isNull);
        expect(venDetails.complianceDocuments.single.accessUrl, isNull);
      },
    );

    test(
      'throws safe error when firebase_uid is missing and KMS hydration is required',
      () async {
        final fakeFunctions = _FakeFirebaseFunctions(
          (_, _) async => throw StateError('Should not invoke without firebase_uid'),
        );

        final verService = VerificationReviewService(
          apiClient: _mockJsonClient(_verificationPayload(firebaseUid: null)),
          functions: fakeFunctions,
        );
        await expectLater(
          verService.getVerificationDetails('11111111-1111-1111-1111-111111111111'),
          throwsA(
            isA<HandaanApiException>().having(
              (e) => e.statusCode,
              'statusCode',
              422,
            ),
          ),
        );
        expect(fakeFunctions.calls, isEmpty);

        final venService = VendorReviewService(
          apiClient: _mockJsonClient(_vendorPayload(firebaseUid: '   ')),
          functions: fakeFunctions,
        );
        await expectLater(
          venService.getVendorApplicationDetails(
            '33333333-3333-3333-3333-333333333333',
          ),
          throwsA(
            isA<HandaanApiException>().having(
              (e) => e.statusCode,
              'statusCode',
              422,
            ),
          ),
        );
        expect(fakeFunctions.calls, isEmpty);
      },
    );

    test(
      'sanitizes FirebaseFunctionsException without leaking KMS keys or private storage paths',
      () async {
        final deniedFunctions = _FakeFirebaseFunctions((_, _) async {
          throw FirebaseFunctionsException(
            code: 'permission-denied',
            message: 'Secret gs://bucket/verifications/private/id.enc denied',
          );
        });
        final verService = VerificationReviewService(
          apiClient: _mockJsonClient(_verificationPayload()),
          functions: deniedFunctions,
        );
        await expectLater(
          verService.getVerificationDetails('11111111-1111-1111-1111-111111111111'),
          throwsA(
            isA<HandaanApiException>()
                .having((e) => e.statusCode, 'statusCode', 403)
                .having((e) => e.message.contains('gs://'), 'no gs uri', isFalse),
          ),
        );

        final internalFailFunctions = _FakeFirebaseFunctions((_, _) async {
          throw FirebaseFunctionsException(
            code: 'internal',
            message: 'projects/handaan/locations/us/keyRings/kyc/cryptoKeys/k1',
          );
        });
        final venService = VendorReviewService(
          apiClient: _mockJsonClient(_vendorPayload()),
          functions: internalFailFunctions,
        );
        await expectLater(
          venService.getVendorApplicationDetails(
            '33333333-3333-3333-3333-333333333333',
          ),
          throwsA(
            isA<HandaanApiException>()
                .having((e) => e.statusCode, 'statusCode', 502)
                .having(
                  (e) => e.message.contains('cryptoKeys'),
                  'no kms key',
                  isFalse,
                ),
          ),
        );
      },
    );

    test(
      'rejects malformed Cloud Functions payloads and never fabricates document URLs',
      () async {
        final nonMapFunctions = _FakeFirebaseFunctions(
          (_, _) async => 'unexpected-string-payload',
        );
        final verService = VerificationReviewService(
          apiClient: _mockJsonClient(_verificationPayload()),
          functions: nonMapFunctions,
        );
        await expectLater(
          verService.getVerificationDetails('11111111-1111-1111-1111-111111111111'),
          throwsA(
            isA<HandaanApiException>().having(
              (e) => e.statusCode,
              'statusCode',
              502,
            ),
          ),
        );

        final badListFunctions = _FakeFirebaseFunctions(
          (_, _) async => {'complianceDocuments': 'not-a-list'},
        );
        final venService = VendorReviewService(
          apiClient: _mockJsonClient(_vendorPayload()),
          functions: badListFunctions,
        );
        await expectLater(
          venService.getVendorApplicationDetails(
            '33333333-3333-3333-3333-333333333333',
          ),
          throwsA(
            isA<HandaanApiException>().having(
              (e) => e.statusCode,
              'statusCode',
              502,
            ),
          ),
        );
      },
    );

    test(
      'rejects expired signed URLs and preserves null when signed URL is unavailable',
      () async {
        final pastExpMs = DateTime.now()
            .subtract(const Duration(minutes: 5))
            .millisecondsSinceEpoch;
        final expiredFunctions = _FakeFirebaseFunctions((name, _) async {
          if (name == 'getVerificationDetails') {
            return {
              'identificationDocument': {
                'fileName': 'philsys_id.png',
                'sizeBytes': 204800,
                'accessUrl': 'https://storage.googleapis.com/signed/expired?sig=1',
                'expiresAtMs': pastExpMs,
              },
              'faceVerification': {
                'fileName': 'face_capture.jpg',
                'sizeBytes': 95000,
                'accessUrl': null,
              },
            };
          }
          return {
            'portfolioDocuments': [
              {
                'fileName': 'Wedding Setup',
                'accessUrl': 'https://storage.googleapis.com/signed/expired_p?sig=1',
                'expiresAtMs': pastExpMs,
              },
            ],
            'complianceDocuments': [
              {'fileName': 'dti_permit.pdf', 'accessUrl': null},
            ],
          };
        });

        final verService = VerificationReviewService(
          apiClient: _mockJsonClient(_verificationPayload()),
          functions: expiredFunctions,
        );
        final verDetails = await verService.getVerificationDetails(
          '11111111-1111-1111-1111-111111111111',
        );
        expect(verDetails.identificationDocument?.isExpired, isTrue);
        expect(verDetails.identificationDocument?.accessUrl, isNull);
        expect(verDetails.faceVerification?.accessUrl, isNull);

        final venService = VendorReviewService(
          apiClient: _mockJsonClient(_vendorPayload()),
          functions: expiredFunctions,
        );
        final venDetails = await venService.getVendorApplicationDetails(
          '33333333-3333-3333-3333-333333333333',
        );
        expect(venDetails.portfolioDocuments.single.isExpired, isTrue);
        expect(venDetails.portfolioDocuments.single.accessUrl, isNull);
        expect(venDetails.complianceDocuments.single.accessUrl, isNull);
      },
    );

    test(
      'refreshes expired SQL document URLs via Cloud Functions when expires_at is in the past',
      () async {
        final futureExpMs = DateTime.now()
            .add(const Duration(minutes: 15))
            .millisecondsSinceEpoch;
        final fakeFunctions = _FakeFirebaseFunctions((_, _) async {
          return {
            'identificationDocument': {
              'fileName': 'philsys_id.png',
              'sizeBytes': 204800,
              'accessUrl': 'https://storage.googleapis.com/signed/refreshed?sig=2',
              'expiresAtMs': futureExpMs,
            },
            'faceVerification': {
              'fileName': 'face_capture.jpg',
              'sizeBytes': 0,
              'accessUrl': 'https://res.cloudinary.com/handaan/image/face.png',
            },
          };
        });

        final verService = VerificationReviewService(
          apiClient: _mockJsonClient(
            _verificationPayload(
              idStorageRef: 'https://storage.googleapis.com/signed/stale?sig=1',
              idExpiresAtIso: DateTime.now()
                  .subtract(const Duration(minutes: 2))
                  .toIso8601String(),
              faceRef: 'https://res.cloudinary.com/handaan/image/face.png',
            ),
          ),
          functions: fakeFunctions,
        );
        final refreshed = await verService.getVerificationDetails(
          '11111111-1111-1111-1111-111111111111',
        );
        expect(fakeFunctions.calls, hasLength(1));
        expect(
          refreshed.identificationDocument?.accessUrl,
          'https://storage.googleapis.com/signed/refreshed?sig=2',
        );
        expect(refreshed.identificationDocument?.isExpired, isFalse);
      },
    );
  });
}
