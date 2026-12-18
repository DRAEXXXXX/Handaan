import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/material.dart';

import '../../../core/services/auth_service.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_checkbox_row.dart';
import '../../../shared/widgets/app_submit_button.dart';
import '../../../shared/widgets/app_text_field.dart';
import '../../../shared/widgets/liquid_glass.dart';
import 'sign_in_screen.dart';
import 'two_factor_screen.dart';

/// Default customer registration screen creating a Firebase Auth account
/// and persisting the initial Customer (Unverified) profile in Firestore.
class SignUpScreen extends StatefulWidget {
  const SignUpScreen({super.key});

  @override
  State<SignUpScreen> createState() => _SignUpScreenState();
}

class _SignUpScreenState extends State<SignUpScreen> {
  final _formKey = GlobalKey<FormState>();
  final _authService = AuthService();

  final _firstNameController = TextEditingController();
  final _surnameController = TextEditingController();
  final _emailController = TextEditingController();
  final _usernameController = TextEditingController();
  final _passwordController = TextEditingController();
  final _reenterPasswordController = TextEditingController();

  bool _acceptedTerms = false;
  bool _acceptedPromotions = false;
  String? _termsError;
  String? _submitError;

  @override
  void dispose() {
    _firstNameController.dispose();
    _surnameController.dispose();
    _emailController.dispose();
    _usernameController.dispose();
    _passwordController.dispose();
    _reenterPasswordController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    final isFormValid = _formKey.currentState?.validate() ?? false;
    setState(() {
      _termsError = _acceptedTerms
          ? null
          : 'You must accept the Terms and Conditions to proceed.';
      _submitError = null;
    });

    if (!isFormValid || !_acceptedTerms) return;

    try {
      final challenge = await _authService.registerCustomer(
        firstName: _firstNameController.text,
        surname: _surnameController.text,
        email: _emailController.text,
        username: _usernameController.text,
        password: _passwordController.text,
        acceptedTerms: _acceptedTerms,
        marketingOptIn: _acceptedPromotions,
      );

      final uid = _authService.currentUser?.uid;
      if (!mounted) return;
      if (uid == null) {
        setState(
          () => _submitError =
              'Account was created, but session initialization failed. Please sign in.',
        );
        return;
      }

      await Navigator.of(context).push(
        MaterialPageRoute(
          builder: (_) => TwoFactorScreen(
            flowTitle: 'Sign Up Verification',
            uid: uid,
            challengeInfo: challenge,
          ),
        ),
      );
    } on FirebaseAuthException catch (e) {
      if (mounted) {
        setState(() => _submitError = AuthService.formatAuthException(e));
      }
    } catch (e) {
      if (mounted) {
        setState(() => _submitError = 'Registration failed: $e');
      }
    }
  }

  void _showTermsDialog() {
    showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        backgroundColor: AppColors.surface,
        title: const Text('Handaan Terms and Conditions'),
        content: const SingleChildScrollView(
          child: Text(
            'By creating a Handaan account, you agree to provide accurate identity and contact details, complete account verification before initiating marketplace transactions, and adhere to Handaan customer and vendor community policies (Policy Version 2026-12-01).',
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
    return Scaffold(
      appBar: AppBar(title: const Text('Create Customer Account')),
      body: GlassBackdrop(
        child: SafeArea(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(20),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 460),
                child: GlassCard(
                  enableBlur: true,
                  padding: const EdgeInsets.all(22),
                  child: Form(
                    key: _formKey,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Join Handaan',
                          style: AppTheme.headingStyle(fontSize: 20),
                        ),
                        const SizedBox(height: 16),
                        AppTextField(
                          label: 'First Name',
                          hint: 'Enter your first name',
                          controller: _firstNameController,
                          textInputAction: TextInputAction.next,
                          validator: (v) => (v == null || v.trim().isEmpty)
                              ? 'First Name is required'
                              : null,
                        ),
                        const SizedBox(height: 14),
                        AppTextField(
                          label: 'Surname',
                          hint: 'Enter your surname',
                          controller: _surnameController,
                          textInputAction: TextInputAction.next,
                          validator: (v) => (v == null || v.trim().isEmpty)
                              ? 'Surname is required'
                              : null,
                        ),
                        const SizedBox(height: 14),
                        AppTextField(
                          label: 'Email Address',
                          hint: 'name@example.com',
                          controller: _emailController,
                          keyboardType: TextInputType.emailAddress,
                          textInputAction: TextInputAction.next,
                          validator: (v) {
                            final value = (v ?? '').trim();
                            if (value.isEmpty) {
                              return 'Email Address is required';
                            }
                            final emailRegex = RegExp(
                              r'^[^@\s]+@[^@\s]+\.[^@\s]+$',
                            );
                            if (!emailRegex.hasMatch(value)) {
                              return 'Enter a valid email address';
                            }
                            return null;
                          },
                        ),
                        const SizedBox(height: 14),
                        AppTextField(
                          label: 'Username',
                          hint: 'Choose a unique username',
                          controller: _usernameController,
                          textInputAction: TextInputAction.next,
                          validator: (v) {
                            final value = (v ?? '').trim();
                            if (value.isEmpty) return 'Username is required';
                            if (value.length < 3) {
                              return 'Username must be at least 3 characters';
                            }
                            if (!RegExp(r'^[a-zA-Z0-9._-]+$').hasMatch(value)) {
                              return 'Use only letters, numbers, dots, underscores, or hyphens';
                            }
                            return null;
                          },
                        ),
                        const SizedBox(height: 14),
                        AppTextField(
                          label: 'Password',
                          hint: 'Minimum 8 characters',
                          controller: _passwordController,
                          obscureText: true,
                          textInputAction: TextInputAction.next,
                          validator: (v) {
                            final value = v ?? '';
                            if (value.isEmpty) return 'Password is required';
                            if (value.length < 8) {
                              return 'Password must be at least 8 characters';
                            }
                            return null;
                          },
                        ),
                        const SizedBox(height: 14),
                        AppTextField(
                          label: 'Re-enter Password',
                          hint: 'Re-enter your password',
                          controller: _reenterPasswordController,
                          obscureText: true,
                          textInputAction: TextInputAction.done,
                          onFieldSubmitted: (_) => _submit(),
                          validator: (v) {
                            if ((v ?? '').isEmpty) {
                              return 'Please re-enter your password';
                            }
                            if (v != _passwordController.text) {
                              return 'Passwords do not match';
                            }
                            return null;
                          },
                        ),
                        const SizedBox(height: 16),
                        AppCheckboxRow(
                          value: _acceptedTerms,
                          errorText: _termsError,
                          label: 'I agree to the Terms and Conditions',
                          actionLabel: 'View Terms and Conditions',
                          onActionTap: _showTermsDialog,
                          onChanged: (checked) {
                            setState(() {
                              _acceptedTerms = checked;
                              if (checked) _termsError = null;
                            });
                          },
                        ),
                        const SizedBox(height: 6),
                        AppCheckboxRow(
                          value: _acceptedPromotions,
                          label:
                              'Optional: Send me advertisements and promotions from Handaan',
                          onChanged: (checked) {
                            setState(() => _acceptedPromotions = checked);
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
                        const SizedBox(height: 20),
                        AppSubmitButton(
                          label: 'Create Account',
                          onPressed: _submit,
                        ),
                        const SizedBox(height: 12),
                        Center(
                          child: TextButton(
                            onPressed: () {
                              Navigator.of(context).pushReplacement(
                                MaterialPageRoute(
                                  builder: (_) => const SignInScreen(),
                                ),
                              );
                            },
                            child: const Text(
                              'Already have an account? Sign In',
                            ),
                          ),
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
