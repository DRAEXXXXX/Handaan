import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_dropdown_field.dart';
import '../../../shared/widgets/file_upload_box.dart';
import '../models/vendor_form_state.dart';

class Step3ServicesPortfolio extends StatelessWidget {
  const Step3ServicesPortfolio({
    super.key,
    required this.formState,
    required this.onChanged,
    this.portfolioError,
    this.categoryError,
    this.specialtyError,
  });

  final VendorFormState formState;
  final VoidCallback onChanged;
  final String? portfolioError;
  final String? categoryError;
  final String? specialtyError;

  static const _categories = [
    'Venues & Estates',
    'Catering & Culinary',
    'Photography & Videography',
    'Event Styling & Florals',
    'Lights, Sound & Stage',
    'Live Bands & Entertainment',
    'Host & Event Coordination',
    'Bridal & Formal Wear',
  ];

  static const _specialties = [
    'Weddings',
    'Debuts & Birthdays',
    'Corporate Events',
    'Fiestas & Community Gatherings',
    'Intimate / Micro Events',
    'Destination Events',
    'Outdoor / Garden Setups',
    'Full-Service Production',
  ];

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text(
          'Services, Pricing and Portfolio',
          style: TextStyle(
            fontSize: 18,
            fontWeight: FontWeight.w700,
            color: AppColors.textPrimary,
          ),
        ),
        const SizedBox(height: 4),
        const Text(
          'Upload your business portfolio and select structured service categories and specialties.',
          style: TextStyle(fontSize: 13.5, color: AppColors.textSecondary),
        ),
        const SizedBox(height: 18),
        FileUploadBox(
          label: 'Business Portfolio',
          files: formState.portfolioFiles,
          allowMultiple: true,
          allowedExtensions: const ['pdf', 'jpg', 'jpeg', 'png'],
          helperText: 'Upload brochures, sample event photos, or rate cards',
          errorText: portfolioError,
          onFilesChanged: (files) {
            formState.portfolioFiles = files;
            onChanged();
          },
        ),
        const SizedBox(height: 18),
        AppMultiSelectField(
          label: 'Service Categories',
          hint: 'Select one or more service categories',
          options: _categories,
          selectedValues: formState.selectedCategories,
          errorText: categoryError,
          onChanged: (selected) {
            formState.selectedCategories = selected;
            onChanged();
          },
        ),
        const SizedBox(height: 18),
        AppMultiSelectField(
          label: 'Service Specialties',
          hint: 'Select one or more specialties',
          options: _specialties,
          selectedValues: formState.selectedSpecialties,
          errorText: specialtyError,
          onChanged: (selected) {
            formState.selectedSpecialties = selected;
            onChanged();
          },
        ),
      ],
    );
  }
}
