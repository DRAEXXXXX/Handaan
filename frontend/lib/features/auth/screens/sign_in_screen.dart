import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/material.dart';

import '../../../core/services/auth_service.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_submit_button.dart';
import '../../../shared/widgets/app_text_field.dart';
import '../../../shared/widgets/liquid_glass.dart';
import '../../development/config/development_account_config.dart';
import '../../development/screens/development_account_selector_screen.dart';
import 'two_factor_screen.dart';

/// Customer Sign-In screen accepting email or username, obscured password,
/// and routing to Two-Factor Authentication.
class SignInScreen extends StatefulWidget {
  const SignInScreen({super.key, this.developmentModeEnabledOverride});

  /// Optional test override; defaults to [DevelopmentAccountConfig.isEnabled].
  final bool? developmentModeEnabledOverride;

  @override
  State<SignInScreen> createState() => _SignInScreenState();
}

class _SignInScreenState extends State<SignInScreen> {
  final _formKey = GlobalKey<FormState>();
  final _authService = AuthService();

  final _identifierController = TextEditingController();
  final _passwordController = TextEditingController();
  String? _submitError;

  @override
  void dispose() {
    _identifierController.dispose();
    _passwordController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;

    setState(() => _submitError = null);

    try {
      final challenge = await _authService.signInWithIdentifier(
        identifier: _identifierController.text,
        password: _passwordController.text,
      );

      final uid = _authService.currentUser?.uid;
      if (!mounted || uid == null) return;

      await Navigator.of(context).push(
        MaterialPageRoute(
          builder: (_) => TwoFactorScreen(
            flowTitle: 'Sign In Verification',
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
        setState(() => _submitError = 'Unable to sign in: $e');
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final showDevelopmentMode =
        widget.developmentModeEnabledOverride ??
        DevelopmentAccountConfig.isEnabled;

    return Scaffold(
      appBar: AppBar(title: const Text('Sign In')),
      body: GlassBackdrop(
        child: SafeArea(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(20),
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 460),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    GlassCard(
                      enableBlur: true,
                      padding: const EdgeInsets.all(22),
                      child: Form(
                        key: _formKey,
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Welcome Back',
                              style: AppTheme.headingStyle(fontSize: 20),
                            ),
                            const SizedBox(height: 16),
                            AppTextField(
                              label: 'Email Address or Username',
                              hint: 'name@example.com or username',
                              controller: _identifierController,
                              textInputAction: TextInputAction.next,
                              validator: (v) => (v == null || v.trim().isEmpty)
                                  ? 'Email Address or Username is required'
                                  : null,
                            ),
                            const SizedBox(height: 14),
                            AppTextField(
                              label: 'Password',
                              hint: 'Enter your password',
                              controller: _passwordController,
                              obscureText: true,
                              textInputAction: TextInputAction.next,
                              validator: (v) => (v == null || v.isEmpty)
                                  ? 'Password is required'
                                  : null,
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
                            const SizedBox(height: 22),
                            AppSubmitButton(
                              label: 'Proceed',
                              onPressed: _submit,
                            ),
                          ],
                        ),
                      ),
                    ),
                  if (showDevelopmentMode) ...[
                    const SizedBox(height: 16),
                    GlassCard(
                      padding: const EdgeInsets.all(16),
                      tintColor: AppColors.warningLight.withValues(alpha: 0.85),
                      borderColor: AppColors.warning.withValues(alpha: 0.35),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Row(
                            children: [
                              Icon(
                                Icons.developer_mode_rounded,
                                size: 18,
                                color: AppColors.warning,
                              ),
                              SizedBox(width: 8),
                              Text(
                                'Development Mode',
                                style: TextStyle(
                                  fontSize: 13.5,
                                  fontWeight: FontWeight.w700,
                                  color: AppColors.warning,
                                ),
                              ),
                            ],
                          ),
                          const SizedBox(height: 10),
                          SizedBox(
                            width: double.infinity,
                            child: OutlinedButton.icon(
                              onPressed: () {
                                Navigator.of(context).push(
                                  MaterialPageRoute(
                                    builder: (_) =>
                                        DevelopmentAccountSelectorScreen(
                                          isEnabledOverride: widget
                                              .developmentModeEnabledOverride,
                                        ),
                                  ),
                                );
                              },
                              icon: const Icon(
                                Icons.switch_account_outlined,
                                size: 18,
                              ),
                              label: const Text(
                                'Open Development Account Switcher',
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
