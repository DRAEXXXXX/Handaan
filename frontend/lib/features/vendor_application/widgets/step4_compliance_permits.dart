import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_text_field.dart';
import '../../../shared/widgets/file_upload_box.dart';
import '../models/vendor_form_state.dart';

class Step4CompliancePermits extends StatelessWidget {
  const Step4CompliancePermits({
    super.key,
    required this.formKey,
    required this.formState,
    required this.onChanged,
    this.permitError,
  });

  final GlobalKey<FormState> formKey;
  final VendorFormState formState;
  final VoidCallback onChanged;
  final String? permitError;

  @override
  Widget build(BuildContext context) {
    return Form(
      key: formKey,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Text(
            'Compliance and Permits',
            style: TextStyle(
              fontSize: 18,
              fontWeight: FontWeight.w700,
              color: AppColors.textPrimary,
            ),
          ),
          const SizedBox(height: 4),
          const Text(
            'Upload your valid business permit and provide your Tax Identification Number (TIN).',
            style: TextStyle(fontSize: 13.5, color: AppColors.textSecondary),
          ),
          const SizedBox(height: 18),
          FileUploadBox(
            label: 'Business Permit',
            files: formState.permitFiles,
            allowMultiple: false,
            allowedExtensions: const ['pdf', 'jpg', 'jpeg', 'png'],
            helperText: 'Upload Mayor\'s / DTI / SEC Permit (PDF, JPG, PNG)',
            errorText: permitError,
            onFilesChanged: (files) {
              formState.permitFiles = files;
              onChanged();
            },
          ),
          const SizedBox(height: 18),
          AppTextField(
            label: 'Tax Identification Number (TIN)',
            hint: '123-456-789-000',
            keyboardType: TextInputType.number,
            textInputAction: TextInputAction.done,
            inputFormatters: [
              FilteringTextInputFormatter.allow(RegExp(r'[\d-]')),
              _TinInputFormatter(),
            ],
            controller: formState.taxTinController,
            validator: (v) {
              final digits = (v ?? '').replaceAll('-', '');
              if (digits.isEmpty) return 'Tax Identification Number is required';
              if (digits.length != 9 && digits.length != 12) {
                return 'Enter a valid 9-digit or 12-digit TIN';
              }
              return null;
            },
          ),
        ],
      ),
    );
  }
}

class _TinInputFormatter extends TextInputFormatter {
  @override
  TextEditingValue formatEditUpdate(
    TextEditingValue oldValue,
    TextEditingValue newValue,
  ) {
    final digitsBeforeCursor = newValue.text
        .substring(0, newValue.selection.end.clamp(0, newValue.text.length))
        .replaceAll(RegExp(r'\D'), '')
        .length;

    final digits = newValue.text.replaceAll(RegExp(r'\D'), '');
    final clipped = digits.length > 12 ? digits.substring(0, 12) : digits;
    final buffer = StringBuffer();
    var cursorOffset = 0;
    var digitCount = 0;

    for (var i = 0; i < clipped.length; i++) {
      if (i > 0 && i % 3 == 0) {
        buffer.write('-');
        if (digitCount < digitsBeforeCursor) {
          cursorOffset++;
        }
      }
      buffer.write(clipped[i]);
      digitCount++;
      if (digitCount <= digitsBeforeCursor) {
        cursorOffset++;
      }
    }

    final formatted = buffer.toString();
    return TextEditingValue(
      text: formatted,
      selection: TextSelection.collapsed(
        offset: cursorOffset.clamp(0, formatted.length),
      ),
    );
  }
}
