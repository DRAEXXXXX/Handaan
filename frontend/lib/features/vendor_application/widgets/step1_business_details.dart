import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_dropdown_field.dart';
import '../../../shared/widgets/app_text_field.dart';
import '../models/vendor_form_state.dart';

class Step1BusinessDetails extends StatelessWidget {
  const Step1BusinessDetails({
    super.key,
    required this.formKey,
    required this.formState,
    required this.onChanged,
  });

  final GlobalKey<FormState> formKey;
  final VendorFormState formState;
  final VoidCallback onChanged;

  static const _entityTypes = [
    'Sole Proprietorship',
    'Partnership',
    'Corporation',
    'Cooperative',
    'Freelance / Independent',
  ];

  @override
  Widget build(BuildContext context) {
    return Form(
      key: formKey,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Business and Identity Details',
            style: TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.w700,
              color: AppColors.textPrimary,
            ),
          ),
          const SizedBox(height: 4),
          const Text(
            'Provide your registered business name, entity type, operating address, service coverage area, and capacity.',
            style: TextStyle(fontSize: 13.5, color: AppColors.textSecondary),
          ),
          const SizedBox(height: 18),
          AppTextField(
            label: 'Legal Business Name',
            hint: 'Enter registered legal business name',
            controller: formState.legalBusinessNameController,
            textInputAction: TextInputAction.next,
            validator: (v) => (v == null || v.trim().isEmpty)
                ? 'Legal Business Name is required'
                : null,
          ),
          const SizedBox(height: 14),
          AppDropdownField<String>(
            label: 'Business Entity Type',
            hint: 'Select entity type',
            value: formState.businessEntityType,
            items: _entityTypes,
            onChanged: (v) {
              formState.businessEntityType = v;
              onChanged();
            },
            validator: (v) =>
                v == null ? 'Please select a business entity type' : null,
          ),
          const SizedBox(height: 14),
          AppTextField(
            label: 'Business and Operating Address',
            hint: 'Street, Barangay, City, Province of primary premises',
            maxLines: 2,
            controller: formState.businessOperatingAddressController,
            textInputAction: TextInputAction.next,
            validator: (v) => (v == null || v.trim().isEmpty)
                ? 'Business and Operating Address is required'
                : null,
          ),
          const SizedBox(height: 14),
          AppTextField(
            label: 'Service Coverage Area',
            hint: 'e.g. Metro Manila, CALABARZON, Davao City',
            maxLines: 2,
            controller: formState.serviceCoverageAreaController,
            textInputAction: TextInputAction.next,
            validator: (v) => (v == null || v.trim().isEmpty)
                ? 'Service Coverage Area is required'
                : null,
          ),
          const SizedBox(height: 6),
          const Text(
            'Coverage area is retained in this form preview and awaits backend schema support alongside Business Operating Address.',
            style: TextStyle(
              fontSize: 11.5,
              color: AppColors.textMuted,
              height: 1.35,
            ),
          ),
          const SizedBox(height: 14),
          Row(
            children: [
              Expanded(
                child: AppTextField(
                  label: 'Years in Operation',
                  hint: 'e.g. 5',
                  keyboardType: TextInputType.number,
                  inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                  controller: formState.yearsInOperationController,
                  textInputAction: TextInputAction.next,
                  validator: (v) {
                    final raw = (v ?? '').trim();
                    if (raw.isEmpty) return 'Required';
                    final parsed = int.tryParse(raw);
                    if (parsed == null || parsed < 0 || parsed > 200) {
                      return 'Enter 0–200';
                    }
                    return null;
                  },
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: AppTextField(
                  label: 'Number of Staff',
                  hint: 'e.g. 12',
                  keyboardType: TextInputType.number,
                  inputFormatters: [FilteringTextInputFormatter.digitsOnly],
                  controller: formState.numberOfStaffController,
                  textInputAction: TextInputAction.done,
                  validator: (v) {
                    final raw = (v ?? '').trim();
                    if (raw.isEmpty) return 'Required';
                    final parsed = int.tryParse(raw);
                    if (parsed == null || parsed < 1 || parsed > 100000) {
                      return 'Enter 1+';
                    }
                    return null;
                  },
                ),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
