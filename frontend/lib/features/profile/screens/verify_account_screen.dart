import 'dart:typed_data';

import 'package:flutter/material.dart';

import '../../../core/models/user_account.dart';
import '../../../core/services/firestore_service.dart';
import '../../../core/services/storage_service.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_submit_button.dart';
import '../../../shared/widgets/app_text_field.dart';
import '../../../shared/widgets/document_scanner_box.dart';

/// Account KYC verification screen uploading documents to Cloudinary
/// and persisting verification details directly in Firestore.
class VerifyAccountScreen extends StatefulWidget {
  const VerifyAccountScreen({super.key});

  @override
  State<VerifyAccountScreen> createState() => _VerifyAccountScreenState();
}

class _VerifyAccountScreenState extends State<VerifyAccountScreen> {
  final _formKey = GlobalKey<FormState>();
  final _firestoreService = FirestoreService();
  final _storageService = StorageService();

  final _residentialAddressController = TextEditingController();
  final _primaryContactController = TextEditingController();
  final _backupContactController = TextEditingController();
  final _billingAddressController = TextEditingController();

  Uint8List? _validIdBytes;
  String? _validIdName;
  Uint8List? _faceScanBytes;
  String? _faceScanName;

  String? _validIdError;
  String? _faceScanError;
  String? _submitError;

  @override
  void dispose() {
    _residentialAddressController.dispose();
    _primaryContactController.dispose();
    _backupContactController.dispose();
    _billingAddressController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final existing = AppSession.instance.currentVerification;
    final existingIdRef = existing?.identificationDocumentReference;
    final existingFaceRef = existing?.faceVerificationReference;

    final isFormValid = _formKey.currentState?.validate() ?? false;
    setState(() {
      _validIdError = (_validIdBytes == null && existingIdRef == null)
          ? 'Please scan or upload a valid government-issued ID'
          : null;
      _faceScanError = (_faceScanBytes == null && existingFaceRef == null)
          ? 'Please complete the Face Scan selfie requirement'
          : null;
      _submitError = null;
    });

    if (!isFormValid || _validIdError != null || _faceScanError != null) {
      return;
    }

    final uid = AppSession.instance.firebaseUser?.uid;
    if (uid == null) {
      setState(() => _submitError = 'No authenticated session found.');
      return;
    }

    try {
      final validIdRef = _validIdBytes != null
          ? await _storageService.uploadPrivateBytes(
              storagePath:
                  'verifications/$uid/valid_id_${_validIdName ?? 'id.jpg'}',
              fileName: _validIdName ?? 'valid_id.jpg',
              bytes: _validIdBytes!,
            )
          : existingIdRef!;

      final faceScanRef = _faceScanBytes != null
          ? await _storageService.uploadPrivateBytes(
              storagePath:
                  'verifications/$uid/face_scan_${_faceScanName ?? 'selfie.jpg'}',
              fileName: _faceScanName ?? 'face_scan.jpg',
              bytes: _faceScanBytes!,
            )
          : existingFaceRef!;

      await _firestoreService.submitAccountVerification(
        uid: uid,
        residentialAddress: _residentialAddressController.text,
        primaryContactNumber: _primaryContactController.text,
        backupContactNumber: _backupContactController.text,
        billingAddress: _billingAddressController.text,
        identificationDocumentReference: validIdRef,
        faceVerificationReference: faceScanRef,
      );

      await AppSession.instance.refreshAccountRecords();

      if (!mounted) return;
      final messenger = ScaffoldMessenger.of(context);
      Navigator.of(context).pop();
      messenger.showSnackBar(
        const SnackBar(
          content: Text(
            'Verification application submitted and awaiting review.',
          ),
        ),
      );
    } catch (e) {
      if (mounted) {
        setState(
          () => _submitError =
              'Unable to submit verification right now. Please check your connection and try again.',
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final session = AppSession.instance;
    final user = session.currentUser;
    if (!session.isAuthenticated || user == null) {
      return Scaffold(
        appBar: AppBar(title: const Text('Verify Account')),
        body: const Center(
          child: Padding(
            padding: EdgeInsets.all(24),
            child: Text(
              'Please sign in and complete two-factor authentication before verifying your account.',
              textAlign: TextAlign.center,
            ),
          ),
        ),
      );
    }

    if (user.verificationStatus == VerificationStatus.submitted ||
        user.verificationStatus == VerificationStatus.underReview) {
      return Scaffold(
        appBar: AppBar(title: const Text('Verify Account')),
        body: const Center(
          child: Padding(
            padding: EdgeInsets.all(24),
            child: Text(
              'Your verification submission is currently under review. You can update it only if a reviewer requests additional information.',
              textAlign: TextAlign.center,
            ),
          ),
        ),
      );
    }

    return Scaffold(
      appBar: AppBar(title: const Text('Verify Account')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 540),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Form(
                    key: _formKey,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Customer Identity Verification',
                          style: TextStyle(
                            fontSize: 19,
                            fontWeight: FontWeight.w700,
                            color: AppColors.textPrimary,
                          ),
                        ),
                        const SizedBox(height: 4),
                        const Text(
                          'Submit your residential details, backup contact (preferably a different network), government ID, and face scan.',
                          style: TextStyle(
                            fontSize: 13.5,
                            color: AppColors.textSecondary,
                          ),
                        ),
                        const SizedBox(height: 20),
                        AppTextField(
                          label: 'Residential Address',
                          hint: 'House/Unit, Street, Barangay, City, Province',
                          controller: _residentialAddressController,
                          maxLines: 2,
                          textInputAction: TextInputAction.next,
                          validator: (v) => (v == null || v.trim().isEmpty)
                              ? 'Residential Address is required'
                              : null,
                        ),
                        const SizedBox(height: 14),
                        AppTextField(
                          label: 'Primary Contact Number',
                          hint: '0917 123 4567',
                          controller: _primaryContactController,
                          keyboardType: TextInputType.phone,
                          textInputAction: TextInputAction.next,
                          validator: (v) {
                            final digits =
                                (v ?? '').replaceAll(RegExp(r'\D'), '');
                            if (digits.isEmpty) {
                              return 'Primary Contact Number is required';
                            }
                            if (digits.length < 10 || digits.length > 13) {
                              return 'Enter a valid 10 to 13-digit contact number';
                            }
                            return null;
                          },
                        ),
                        const SizedBox(height: 14),
                        AppTextField(
                          label:
                              'Backup Contact Number (Preferably Different Network)',
                          hint: '0918 765 4321',
                          controller: _backupContactController,
                          keyboardType: TextInputType.phone,
                          textInputAction: TextInputAction.next,
                          validator: (v) {
                            final digits =
                                (v ?? '').replaceAll(RegExp(r'\D'), '');
                            final primaryDigits = _primaryContactController.text
                                .replaceAll(RegExp(r'\D'), '');
                            if (digits.isEmpty) {
                              return 'Backup Contact Number is required';
                            }
                            if (digits.length < 10 || digits.length > 13) {
                              return 'Enter a valid 10 to 13-digit backup contact number';
                            }
                            if (digits == primaryDigits) {
                              return 'Backup number must differ from Primary Contact Number';
                            }
                            return null;
                          },
                        ),
                        const SizedBox(height: 14),
                        AppTextField(
                          label: 'Billing Address',
                          hint: 'Street, Barangay, City, ZIP Code',
                          controller: _billingAddressController,
                          maxLines: 2,
                          textInputAction: TextInputAction.done,
                          validator: (v) => (v == null || v.trim().isEmpty)
                              ? 'Billing Address is required'
                              : null,
                        ),
                        const SizedBox(height: 14),
                        Container(
                          width: double.infinity,
                          padding: const EdgeInsets.all(12),
                          decoration: BoxDecoration(
                            color: AppColors.primaryLight,
                            borderRadius: BorderRadius.circular(10),
                            border: Border.all(
                              color: AppColors.primary.withValues(alpha: 0.2),
                            ),
                          ),
                          child: const Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Icon(
                                Icons.payments_outlined,
                                size: 18,
                                color: AppColors.primary,
                              ),
                              SizedBox(width: 10),
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(
                                      'Payment Onboarding Readiness',
                                      style: TextStyle(
                                        fontSize: 12.5,
                                        fontWeight: FontWeight.w700,
                                        color: AppColors.primary,
                                      ),
                                    ),
                                    SizedBox(height: 2),
                                    Text(
                                      'Your Billing Address supports billing and payment verification. In-app Xendit payment methods will be connected once verified customer checkout goes live.',
                                      style: TextStyle(
                                        fontSize: 12,
                                        height: 1.4,
                                        color: AppColors.textSecondary,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(height: 18),
                        DocumentScannerBox(
                          label: 'Valid Government-Issued ID',
                          frameType: ScannerFrameType.idCard,
                          imageBytes: _validIdBytes,
                          existingImageUrl: AppSession
                              .instance
                              .currentVerification
                              ?.identificationDocumentReference
                              ?.storagePath,
                          fileName: _validIdName ??
                              AppSession
                                  .instance
                                  .currentVerification
                                  ?.identificationDocumentReference
                                  ?.fileName,
                          errorText: _validIdError,
                          onImagePicked: (bytes, name) {
                            setState(() {
                              _validIdBytes = bytes;
                              _validIdName = name;
                              _validIdError = null;
                            });
                          },
                        ),
                        const SizedBox(height: 18),
                        DocumentScannerBox(
                          label: 'Face Scan',
                          frameType: ScannerFrameType.faceSelfie,
                          imageBytes: _faceScanBytes,
                          existingImageUrl: AppSession
                              .instance
                              .currentVerification
                              ?.faceVerificationReference
                              ?.storagePath,
                          fileName: _faceScanName ??
                              AppSession
                                  .instance
                                  .currentVerification
                                  ?.faceVerificationReference
                                  ?.fileName,
                          errorText: _faceScanError,
                          onImagePicked: (bytes, name) {
                            setState(() {
                              _faceScanBytes = bytes;
                              _faceScanName = name;
                              _faceScanError = null;
                            });
                          },
                        ),
                        if (_submitError != null) ...[
                          const SizedBox(height: 14),
                          Container(
                            width: double.infinity,
                            padding: const EdgeInsets.all(12),
                            decoration: BoxDecoration(
                              color: AppColors.errorLight,
                              borderRadius: BorderRadius.circular(10),
                            ),
                            child: Text(
                              _submitError!,
                              style: const TextStyle(
                                fontSize: 13,
                                color: AppColors.error,
                              ),
                            ),
                          ),
                        ],
                        const SizedBox(height: 24),
                        AppSubmitButton(
                          label: 'Submit Verification',
                          onPressed: _submit,
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
