import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_text_field.dart';
import '../models/vendor_form_state.dart';

class Step2Contacts extends StatelessWidget {
  const Step2Contacts({
    super.key,
    required this.formKey,
    required this.formState,
  });

  final GlobalKey<FormState> formKey;
  final VendorFormState formState;

  static final _emailRegex = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');

  String? _validatePhone(String? raw, String fieldLabel) {
    final digits = (raw ?? '').replaceAll(RegExp(r'\D'), '');
    if (digits.isEmpty) return '$fieldLabel is required';
    if (digits.length < 10 || digits.length > 13) {
      return 'Enter a valid 10 to 13-digit number';
    }
    return null;
  }

  String? _validateBackupPhone(String? raw, String mainRaw) {
    final baseError = _validatePhone(raw, 'Backup Contact Number');
    if (baseError != null) return baseError;
    final backupDigits = (raw ?? '').replaceAll(RegExp(r'\D'), '');
    final mainDigits = mainRaw.replaceAll(RegExp(r'\D'), '');
    if (mainDigits.isNotEmpty && backupDigits == mainDigits) {
      return 'Backup number must differ from Main Contact Number';
    }
    return null;
  }

  String? _validateEmail(String? raw) {
    final value = (raw ?? '').trim();
    if (value.isEmpty) return 'Email Address is required';
    if (!_emailRegex.hasMatch(value)) return 'Enter a valid email address';
    return null;
  }

  @override
  Widget build(BuildContext context) {
    return Form(
      key: formKey,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Primary and Event-Day Contacts',
            style: TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.w700,
              color: AppColors.textPrimary,
            ),
          ),
          const SizedBox(height: 4),
          const Text(
            'Provide your primary business contact and on-site event-day coordinator. Backup numbers should preferably use a different network.',
            style: TextStyle(fontSize: 13.5, color: AppColors.textSecondary),
          ),
          const SizedBox(height: 18),
          const _SectionHeader(title: 'Primary Contact Person'),
          const SizedBox(height: 12),
          AppTextField(
            label: 'Full Name',
            hint: 'Enter full name',
            controller: formState.primaryFullNameController,
            textInputAction: TextInputAction.next,
            validator: (v) =>
                (v == null || v.trim().isEmpty) ? 'Full Name is required' : null,
          ),
          const SizedBox(height: 12),
          AppTextField(
            label: 'Role or Title',
            hint: 'e.g. Owner / Operations Manager',
            controller: formState.primaryRoleController,
            textInputAction: TextInputAction.next,
            validator: (v) => (v == null || v.trim().isEmpty)
                ? 'Role or Title is required'
                : null,
          ),
          const SizedBox(height: 12),
          AppTextField(
            label: 'Main Contact Number',
            hint: '0917 111 2222',
            keyboardType: TextInputType.phone,
            controller: formState.primaryMainNumberController,
            textInputAction: TextInputAction.next,
            validator: (v) => _validatePhone(v, 'Main Contact Number'),
          ),
          const SizedBox(height: 12),
          AppTextField(
            label: 'Backup Contact Number (Preferably Different Network)',
            hint: '0918 333 4444',
            keyboardType: TextInputType.phone,
            controller: formState.primaryBackupNumberController,
            textInputAction: TextInputAction.next,
            validator: (v) =>
                _validateBackupPhone(v, formState.primaryMainNumber),
          ),
          const SizedBox(height: 12),
          AppTextField(
            label: 'Email Address',
            hint: 'contact@business.ph',
            keyboardType: TextInputType.emailAddress,
            controller: formState.primaryEmailController,
            textInputAction: TextInputAction.next,
            validator: _validateEmail,
          ),
          const SizedBox(height: 22),
          const _SectionHeader(title: 'On-Site / Event-Day Coordinator'),
          const SizedBox(height: 12),
          AppTextField(
            label: 'Full Name',
            hint: 'Enter full name',
            controller: formState.onsiteFullNameController,
            textInputAction: TextInputAction.next,
            validator: (v) =>
                (v == null || v.trim().isEmpty) ? 'Full Name is required' : null,
          ),
          const SizedBox(height: 12),
          AppTextField(
            label: 'Role or Title',
            hint: 'e.g. Lead Event Coordinator',
            controller: formState.onsiteRoleController,
            textInputAction: TextInputAction.next,
            validator: (v) => (v == null || v.trim().isEmpty)
                ? 'Role or Title is required'
                : null,
          ),
          const SizedBox(height: 12),
          AppTextField(
            label: 'Main Contact Number',
            hint: '0917 555 6666',
            keyboardType: TextInputType.phone,
            controller: formState.onsiteMainNumberController,
            textInputAction: TextInputAction.next,
            validator: (v) => _validatePhone(v, 'Main Contact Number'),
          ),
          const SizedBox(height: 12),
          AppTextField(
            label: 'Backup Contact Number (Preferably Different Network)',
            hint: '0919 777 8888',
            keyboardType: TextInputType.phone,
            controller: formState.onsiteBackupNumberController,
            textInputAction: TextInputAction.next,
            validator: (v) =>
                _validateBackupPhone(v, formState.onsiteMainNumber),
          ),
          const SizedBox(height: 12),
          AppTextField(
            label: 'Email Address',
            hint: 'coordinator@business.ph',
            keyboardType: TextInputType.emailAddress,
            controller: formState.onsiteEmailController,
            textInputAction: TextInputAction.done,
            validator: _validateEmail,
          ),
        ],
      ),
    );
  }
}

class _SectionHeader extends StatelessWidget {
  const _SectionHeader({required this.title});

  final String title;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: AppColors.primaryLight,
        borderRadius: BorderRadius.circular(8),
      ),
      child: Text(
        title,
        style: const TextStyle(
          fontSize: 13.5,
          fontWeight: FontWeight.w700,
          color: AppColors.primary,
        ),
      ),
    );
  }
}
