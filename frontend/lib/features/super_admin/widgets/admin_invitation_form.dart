import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_submit_button.dart';
import '../../../shared/widgets/app_text_field.dart';

/// Reusable form widget for Super Admins to invite a new System Admin.
class AdminInvitationForm extends StatefulWidget {
  const AdminInvitationForm({super.key, required this.onSubmit});

  final Future<void> Function({
    required String firstName,
    required String surname,
    required String email,
  })
  onSubmit;

  @override
  State<AdminInvitationForm> createState() => _AdminInvitationFormState();
}

class _AdminInvitationFormState extends State<AdminInvitationForm> {
  final _formKey = GlobalKey<FormState>();
  final _firstNameController = TextEditingController();
  final _surnameController = TextEditingController();
  final _emailController = TextEditingController();
  String? _errorText;

  @override
  void dispose() {
    _firstNameController.dispose();
    _surnameController.dispose();
    _emailController.dispose();
    super.dispose();
  }

  Future<void> _handleSubmit() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;

    setState(() => _errorText = null);
    try {
      await widget.onSubmit(
        firstName: _firstNameController.text,
        surname: _surnameController.text,
        email: _emailController.text,
      );
      _firstNameController.clear();
      _surnameController.clear();
      _emailController.clear();
    } catch (e) {
      if (mounted) {
        setState(() => _errorText = e.toString());
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Form(
      key: _formKey,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          AppTextField(
            label: 'First Name',
            hint: 'Enter administrator first name',
            controller: _firstNameController,
            textInputAction: TextInputAction.next,
            validator: (v) => (v == null || v.trim().isEmpty)
                ? 'First Name is required'
                : null,
          ),
          const SizedBox(height: 14),
          AppTextField(
            label: 'Surname',
            hint: 'Enter administrator surname',
            controller: _surnameController,
            textInputAction: TextInputAction.next,
            validator: (v) =>
                (v == null || v.trim().isEmpty) ? 'Surname is required' : null,
          ),
          const SizedBox(height: 14),
          AppTextField(
            label: 'Email Address',
            hint: 'admin@handaan.ph',
            controller: _emailController,
            keyboardType: TextInputType.emailAddress,
            textInputAction: TextInputAction.done,
            validator: (v) {
              final value = (v ?? '').trim();
              if (value.isEmpty) return 'Email Address is required';
              if (!RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$').hasMatch(value)) {
                return 'Enter a valid email address';
              }
              return null;
            },
          ),
          if (_errorText != null) ...[
            const SizedBox(height: 12),
            Text(
              _errorText!,
              style: const TextStyle(color: AppColors.error, fontSize: 13),
            ),
          ],
          const SizedBox(height: 20),
          AppSubmitButton(
            label: 'Send System Admin Invitation',
            onPressed: _handleSubmit,
          ),
        ],
      ),
    );
  }
}
