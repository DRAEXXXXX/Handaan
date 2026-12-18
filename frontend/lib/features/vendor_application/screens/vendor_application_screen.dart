import 'package:flutter/material.dart';

import '../../../core/models/vendor_application.dart';
import '../../../core/services/firestore_service.dart';
import '../../../core/services/storage_service.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_submit_button.dart';
import '../models/vendor_form_state.dart';
import '../widgets/step1_business_details.dart';
import '../widgets/step2_contacts.dart';
import '../widgets/step3_services_portfolio.dart';
import '../widgets/step4_compliance_permits.dart';
import '../widgets/step5_payouts_legal.dart';

/// Five-step Vendor Application linked to an existing verified customer account.
/// Uploads documents to Cloudinary and persists records in Firestore.
class VendorApplicationScreen extends StatefulWidget {
  const VendorApplicationScreen({super.key});

  @override
  State<VendorApplicationScreen> createState() =>
      _VendorApplicationScreenState();
}

class _VendorApplicationScreenState extends State<VendorApplicationScreen> {
  static const int _totalSteps = 5;

  final _pageController = PageController();
  final _formState = VendorFormState();
  final _firestoreService = FirestoreService();
  final _storageService = StorageService();

  final _step1Key = GlobalKey<FormState>();
  final _step2Key = GlobalKey<FormState>();
  final _step4Key = GlobalKey<FormState>();
  final _step5Key = GlobalKey<FormState>();

  int _currentStep = 0;
  bool _submitting = false;

  String? _portfolioError;
  String? _categoryError;
  String? _specialtyError;
  String? _permitError;
  String? _taxAckError;
  String? _termsError;
  String? _submitError;

  @override
  void dispose() {
    _pageController.dispose();
    _formState.dispose();
    super.dispose();
  }

  bool _validateCurrentStep() {
    switch (_currentStep) {
      case 0:
        return _step1Key.currentState?.validate() ?? false;
      case 1:
        return _step2Key.currentState?.validate() ?? false;
      case 2:
        setState(() {
          _portfolioError = _formState.portfolioFiles.isEmpty
              ? 'Please upload at least one portfolio file'
              : null;
          _categoryError = _formState.selectedCategories.isEmpty
              ? 'Please select at least one service category'
              : null;
          _specialtyError = _formState.selectedSpecialties.isEmpty
              ? 'Please select at least one service specialty'
              : null;
        });
        return _portfolioError == null &&
            _categoryError == null &&
            _specialtyError == null;
      case 3:
        final formValid = _step4Key.currentState?.validate() ?? false;
        setState(() {
          _permitError = _formState.permitFiles.isEmpty
              ? 'Please upload your Business Permit'
              : null;
        });
        return formValid && _permitError == null;
      case 4:
        final formValid = _step5Key.currentState?.validate() ?? false;
        setState(() {
          _taxAckError = _formState.taxAcknowledged
              ? null
              : 'Tax acknowledgment is required';
          _termsError = _formState.termsAccepted
              ? null
              : 'You must accept the Vendor Terms and Policies';
        });
        return formValid && _taxAckError == null && _termsError == null;
      default:
        return false;
    }
  }

  void _goNext() {
    if (!_validateCurrentStep()) return;

    if (_currentStep < _totalSteps - 1) {
      setState(() => _currentStep++);
      _pageController.animateToPage(
        _currentStep,
        duration: const Duration(milliseconds: 250),
        curve: Curves.easeOutCubic,
      );
    }
  }

  void _goBack() {
    if (_submitting) return;
    if (_currentStep > 0) {
      setState(() => _currentStep--);
      _pageController.animateToPage(
        _currentStep,
        duration: const Duration(milliseconds: 250),
        curve: Curves.easeOutCubic,
      );
    } else {
      _confirmCancelAndPop();
    }
  }

  Future<void> _confirmCancelAndPop() async {
    if (!_formState.hasAnyInput) {
      Navigator.of(context).pop();
      return;
    }
    final discard = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        backgroundColor: AppColors.surface,
        title: const Text('Discard Application Draft?'),
        content: const Text(
          'Your entered vendor application details have not been submitted yet. Discard and leave this screen?',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Keep Editing'),
          ),
          TextButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text(
              'Discard',
              style: TextStyle(color: AppColors.error),
            ),
          ),
        ],
      ),
    );
    if (discard == true && mounted) {
      Navigator.of(context).pop();
    }
  }

  Future<void> _reviewAndSubmit() async {
    if (!_validateCurrentStep() || _submitting) return;

    final maskedAccount = _formState.accountNumber.trim().length > 4
        ? '****${_formState.accountNumber.trim().substring(_formState.accountNumber.trim().length - 4)}'
        : '****';

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        backgroundColor: AppColors.surface,
        title: const Text('Review & Submit Application'),
        content: SingleChildScrollView(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              _reviewRow('Legal Business Name', _formState.legalBusinessName),
              _reviewRow('Entity Type', _formState.businessEntityType ?? ''),
              _reviewRow(
                'Operating Address',
                _formState.businessOperatingAddress,
              ),
              _reviewRow('Coverage Area', _formState.serviceCoverageArea),
              _reviewRow(
                'Operations & Staff',
                '${_formState.yearsInOperation} yrs • ${_formState.numberOfStaff} staff',
              ),
              _reviewRow(
                'Primary Contact',
                '${_formState.primaryFullName} (${_formState.primaryMainNumber})',
              ),
              _reviewRow(
                'Event-Day Coordinator',
                '${_formState.onsiteFullName} (${_formState.onsiteMainNumber})',
              ),
              _reviewRow(
                'Categories',
                _formState.selectedCategories.join(', '),
              ),
              _reviewRow(
                'Specialties',
                _formState.selectedSpecialties.join(', '),
              ),
              _reviewRow(
                'Portfolio Files',
                '${_formState.portfolioFiles.length} file(s)',
              ),
              _reviewRow(
                'Business Permit',
                _formState.permitFiles.isNotEmpty
                    ? _formState.permitFiles.first.name
                    : '',
              ),
              _reviewRow('TIN', _formState.taxTin),
              _reviewRow(
                'Payout Account',
                '${_formState.payoutMethod ?? ''} ($maskedAccount)',
              ),
              const SizedBox(height: 8),
              const Text(
                'Your customer account remains active while this application is reviewed.',
                style: TextStyle(fontSize: 12.5, color: AppColors.textMuted),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Edit'),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(minimumSize: const Size(120, 42)),
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('Submit'),
          ),
        ],
      ),
    );

    if (confirmed != true) return;
    await _submitApplication();
  }

  Widget _reviewRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 6),
      child: RichText(
        text: TextSpan(
          style: const TextStyle(fontSize: 13, color: AppColors.textSecondary),
          children: [
            TextSpan(
              text: '$label: ',
              style: const TextStyle(
                fontWeight: FontWeight.w700,
                color: AppColors.textPrimary,
              ),
            ),
            TextSpan(text: value),
          ],
        ),
      ),
    );
  }

  Future<void> _submitApplication() async {
    final session = AppSession.instance;
    final uid = session.firebaseUser?.uid;
    if (uid == null || !session.canAccessVendorApplication) {
      setState(() {
        _submitError =
            'A verified customer account is required to submit a vendor application.';
      });
      return;
    }

    setState(() {
      _submitError = null;
      _submitting = true;
    });

    try {
      final uploadedPortfolio = <UploadedDocumentRef>[];
      for (var i = 0; i < _formState.portfolioFiles.length; i++) {
        final file = _formState.portfolioFiles[i];
        final ref = await _storageService.uploadPrivateBytes(
          storagePath: 'vendor_applications/$uid/portfolio/${i}_${file.name}',
          fileName: file.name,
          bytes: file.bytes,
        );
        uploadedPortfolio.add(ref);
      }

      final permitFile = _formState.permitFiles.first;
      final uploadedPermit = await _storageService.uploadPrivateBytes(
        storagePath:
            'vendor_applications/$uid/compliance/${permitFile.name}',
        fileName: permitFile.name,
        bytes: permitFile.bytes,
      );

      await _firestoreService.submitVendorApplication(
        uid: uid,
        legalBusinessName: _formState.legalBusinessName,
        businessEntityType: _formState.businessEntityType ?? '',
        businessOperatingAddress: _formState.businessOperatingAddress,
        yearsInOperation: int.tryParse(_formState.yearsInOperation.trim()) ?? 0,
        numberOfStaff: int.tryParse(_formState.numberOfStaff.trim()) ?? 0,
        primaryContact: {
          'fullName': _formState.primaryFullName.trim(),
          'roleTitle': _formState.primaryRole.trim(),
          'mainNumber': _formState.primaryMainNumber.trim(),
          'backupNumber': _formState.primaryBackupNumber.trim(),
          'email': _formState.primaryEmail.trim(),
        },
        onsiteCoordinator: {
          'fullName': _formState.onsiteFullName.trim(),
          'roleTitle': _formState.onsiteRole.trim(),
          'mainNumber': _formState.onsiteMainNumber.trim(),
          'backupNumber': _formState.onsiteBackupNumber.trim(),
          'email': _formState.onsiteEmail.trim(),
        },
        serviceCategories: List<String>.from(_formState.selectedCategories),
        serviceSpecialties: List<String>.from(_formState.selectedSpecialties),
        portfolioReferences: uploadedPortfolio,
        businessPermitReference: uploadedPermit,
        taxTin: _formState.taxTin,
        payoutMethod: _formState.payoutMethod ?? '',
        payoutAccountName: _formState.accountName,
        payoutAccountNumber: _formState.accountNumber,
        taxAcknowledged: _formState.taxAcknowledged,
        termsAccepted: _formState.termsAccepted,
      );

      await session.refreshAccountRecords();

      if (!mounted) return;
      final messenger = ScaffoldMessenger.of(context);
      Navigator.of(context).pop();
      messenger.showSnackBar(
        const SnackBar(
          content: Text('Vendor application submitted and awaiting review.'),
        ),
      );
    } catch (e) {
      if (mounted) {
        setState(
          () => _submitError =
              'Unable to submit vendor application right now. Please try again.',
        );
      }
    } finally {
      if (mounted) {
        setState(() => _submitting = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: AppSession.instance,
      builder: (context, _) {
        final session = AppSession.instance;
        if (!session.canAccessVendorApplication) {
          return Scaffold(
            appBar: AppBar(title: const Text('Be A Vendor Application')),
            body: const Center(
              child: Padding(
                padding: EdgeInsets.all(24),
                child: Text(
                  'You must have an authenticated and verified customer account before applying as a vendor.',
                  textAlign: TextAlign.center,
                ),
              ),
            ),
          );
        }

        const stepTitles = [
          'Business & Identity',
          'Contacts',
          'Services & Portfolio',
          'Compliance & Permits',
          'Payouts & Legal',
        ];

        return PopScope(
          canPop: !_submitting && _currentStep == 0 && !_formState.hasAnyInput,
          onPopInvokedWithResult: (didPop, _) {
            if (didPop || _submitting) return;
            _goBack();
          },
          child: Scaffold(
      appBar: AppBar(title: const Text('Be A Vendor Application')),
      body: Column(
        children: [
          Container(
            width: double.infinity,
            color: AppColors.surface,
            padding: const EdgeInsets.fromLTRB(20, 14, 20, 16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Text(
                      'Step ${_currentStep + 1} of $_totalSteps',
                      style: const TextStyle(
                        fontSize: 12.5,
                        fontWeight: FontWeight.w700,
                        color: AppColors.primary,
                      ),
                    ),
                    const Spacer(),
                    Text(
                      stepTitles[_currentStep],
                      style: const TextStyle(
                        fontSize: 12.5,
                        fontWeight: FontWeight.w600,
                        color: AppColors.textSecondary,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                ClipRRect(
                  borderRadius: BorderRadius.circular(6),
                  child: LinearProgressIndicator(
                    value: (_currentStep + 1) / _totalSteps,
                    minHeight: 6,
                    backgroundColor: AppColors.border,
                    valueColor:
                        const AlwaysStoppedAnimation<Color>(AppColors.primary),
                  ),
                ),
              ],
            ),
          ),
          const Divider(),
          if (_submitError != null)
            Container(
              width: double.infinity,
              color: AppColors.errorLight,
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
              child: Text(
                _submitError!,
                style: const TextStyle(fontSize: 13, color: AppColors.error),
              ),
            ),
          Expanded(
            child: PageView(
              controller: _pageController,
              physics: const NeverScrollableScrollPhysics(),
              children: [
                _StepScrollWrapper(
                  child: Step1BusinessDetails(
                    formKey: _step1Key,
                    formState: _formState,
                    onChanged: () => setState(() {}),
                  ),
                ),
                _StepScrollWrapper(
                  child: Step2Contacts(
                    formKey: _step2Key,
                    formState: _formState,
                  ),
                ),
                _StepScrollWrapper(
                  child: Step3ServicesPortfolio(
                    formState: _formState,
                    portfolioError: _portfolioError,
                    categoryError: _categoryError,
                    specialtyError: _specialtyError,
                    onChanged: () {
                      setState(() {
                        if (_formState.portfolioFiles.isNotEmpty) {
                          _portfolioError = null;
                        }
                        if (_formState.selectedCategories.isNotEmpty) {
                          _categoryError = null;
                        }
                        if (_formState.selectedSpecialties.isNotEmpty) {
                          _specialtyError = null;
                        }
                      });
                    },
                  ),
                ),
                _StepScrollWrapper(
                  child: Step4CompliancePermits(
                    formKey: _step4Key,
                    formState: _formState,
                    permitError: _permitError,
                    onChanged: () {
                      setState(() {
                        if (_formState.permitFiles.isNotEmpty) {
                          _permitError = null;
                        }
                      });
                    },
                  ),
                ),
                _StepScrollWrapper(
                  child: Step5PayoutsLegal(
                    formKey: _step5Key,
                    formState: _formState,
                    taxAckError: _taxAckError,
                    termsError: _termsError,
                    onChanged: () {
                      setState(() {
                        if (_formState.taxAcknowledged) _taxAckError = null;
                        if (_formState.termsAccepted) _termsError = null;
                      });
                    },
                  ),
                ),
              ],
            ),
          ),
          Container(
            decoration: const BoxDecoration(
              color: AppColors.surface,
              border: Border(top: BorderSide(color: AppColors.border)),
            ),
            child: SafeArea(
              top: false,
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: 20,
                  vertical: 12,
                ),
                child: Row(
                  children: [
                    OutlinedButton(
                      onPressed: _submitting ? null : _goBack,
                      style: OutlinedButton.styleFrom(
                        minimumSize: const Size(96, 50),
                      ),
                      child: Text(_currentStep == 0 ? 'Cancel' : 'Back'),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: _currentStep < _totalSteps - 1
                          ? AppSubmitButton(
                              label: 'Next',
                              onPressed: _goNext,
                            )
                          : AppSubmitButton(
                              label: 'Review & Submit',
                              isLoading: _submitting,
                              onPressed: _reviewAndSubmit,
                            ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ],
      ),
    ),
        );
      },
    );
  }
}

class _StepScrollWrapper extends StatelessWidget {
  const _StepScrollWrapper({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(20),
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 560),
          child: Card(
            child: Padding(
              padding: const EdgeInsets.all(20),
              child: child,
            ),
          ),
        ),
      ),
    );
  }
}
