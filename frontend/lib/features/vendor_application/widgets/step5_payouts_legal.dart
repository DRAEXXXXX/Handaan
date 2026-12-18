import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_checkbox_row.dart';
import '../../../shared/widgets/app_dropdown_field.dart';
import '../../../shared/widgets/app_text_field.dart';
import '../models/vendor_form_state.dart';

class Step5PayoutsLegal extends StatelessWidget {
  const Step5PayoutsLegal({
    super.key,
    required this.formKey,
    required this.formState,
    required this.onChanged,
    this.taxAckError,
    this.termsError,
  });

  final GlobalKey<FormState> formKey;
  final VendorFormState formState;
  final VoidCallback onChanged;
  final String? taxAckError;
  final String? termsError;

  static const _payoutMethods = [
    'Bank Transfer (BPI / BDO / UnionBank / Metrobank)',
    'GCash Merchant',
    'Maya Business',
  ];

  void _showVendorTermsDialog(BuildContext context) {
    showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        backgroundColor: AppColors.surface,
        title: const Text('Handaan Vendor Terms and Policies'),
        content: const SingleChildScrollView(
          child: Text(
            'By submitting a Handaan vendor application, you certify that your business permits, TIN, identity contacts, and payout onboarding details are accurate. Vendor onboarding approval and individual service listing moderation are reviewed separately by Handaan administrators (Policy Version 2026-12-01).',
            style: TextStyle(
              fontSize: 13.5,
              height: 1.5,
              color: AppColors.textSecondary,
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(),
            child: const Text('Close'),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Form(
      key: formKey,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Payouts and Legal Agreements',
            style: TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.w700,
              color: AppColors.textPrimary,
            ),
          ),
          const SizedBox(height: 4),
          const Text(
            'Configure secure payout onboarding details and accept the applicable vendor terms and policies.',
            style: TextStyle(fontSize: 13.5, color: AppColors.textSecondary),
          ),
          const SizedBox(height: 18),
          AppDropdownField<String>(
            label: 'Payout Method',
            hint: 'Select payout method',
            value: formState.payoutMethod,
            items: _payoutMethods,
            onChanged: (v) {
              formState.payoutMethod = v;
              onChanged();
            },
            validator: (v) =>
                v == null ? 'Please select a payout method' : null,
          ),
          const SizedBox(height: 14),
          AppTextField(
            label: 'Payout Account Name',
            hint: 'Registered account holder or business name',
            controller: formState.accountNameController,
            textInputAction: TextInputAction.next,
            validator: (v) => (v == null || v.trim().isEmpty)
                ? 'Account Name is required'
                : null,
          ),
          const SizedBox(height: 14),
          AppTextField(
            label: 'Payout Account Number',
            hint: 'Stored in private payout onboarding records',
            keyboardType: TextInputType.number,
            obscureText: true,
            inputFormatters: [FilteringTextInputFormatter.digitsOnly],
            controller: formState.accountNumberController,
            textInputAction: TextInputAction.done,
            validator: (v) {
              final raw = (v ?? '').trim();
              if (raw.isEmpty) return 'Account Number is required';
              if (raw.length < 8) {
                return 'Enter at least 8 digits for payout account number';
              }
              return null;
            },
          ),
          const SizedBox(height: 16),
          AppCheckboxRow(
            value: formState.taxAcknowledged,
            errorText: taxAckError,
            label:
                'I acknowledge my tax reporting obligations and confirm the submitted TIN is accurate.',
            onChanged: (checked) {
              formState.taxAcknowledged = checked;
              onChanged();
            },
          ),
          const SizedBox(height: 8),
          AppCheckboxRow(
            value: formState.termsAccepted,
            errorText: termsError,
            label:
                'I accept the Handaan Vendor Terms and Policies and certify that all submitted information is true.',
            actionLabel: 'View Vendor Terms and Policies',
            onActionTap: () => _showVendorTermsDialog(context),
            onChanged: (checked) {
              formState.termsAccepted = checked;
              onChanged();
            },
          ),
        ],
      ),
    );
  }
}
