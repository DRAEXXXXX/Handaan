import 'dart:async';

import 'package:flutter/material.dart';

import '../../../core/navigation/account_destination_resolver.dart';
import '../../../core/services/two_factor_service.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_submit_button.dart';
import '../widgets/otp_code_input.dart';

/// Two-Factor Authentication screen verifying the 6-digit code via Firestore
/// and enforcing resend cooldowns before allowing dashboard entry.
class TwoFactorScreen extends StatefulWidget {
  const TwoFactorScreen({
    super.key,
    required this.flowTitle,
    required this.uid,
    required this.challengeInfo,
  });

  final String flowTitle;
  final String uid;
  final TwoFactorChallengeInfo challengeInfo;

  @override
  State<TwoFactorScreen> createState() => _TwoFactorScreenState();
}

class _TwoFactorScreenState extends State<TwoFactorScreen> {
  final _twoFactorService = TwoFactorService();

  late TwoFactorChallengeInfo _currentChallenge;
  String _otpCode = '';
  String? _errorText;
  Timer? _cooldownTimer;
  int _resendSecondsLeft = 0;
  bool _isResending = false;

  @override
  void initState() {
    super.initState();
    _currentChallenge = widget.challengeInfo;
    _startCooldownTimer();
  }

  @override
  void dispose() {
    _cooldownTimer?.cancel();
    super.dispose();
  }

  void _startCooldownTimer() {
    _cooldownTimer?.cancel();
    _updateRemainingSeconds();
    _cooldownTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      _updateRemainingSeconds();
    });
  }

  void _updateRemainingSeconds() {
    final diff =
        _currentChallenge.resendAvailableAt.difference(DateTime.now()).inSeconds;
    if (!mounted) return;
    setState(() {
      _resendSecondsLeft = diff > 0 ? diff + 1 : 0;
    });
    if (_resendSecondsLeft == 0) {
      _cooldownTimer?.cancel();
    }
  }

  Future<void> _verify() async {
    if (_otpCode.length < 6) {
      setState(() {
        _errorText = 'Please enter all 6 digits to verify.';
      });
      return;
    }

    setState(() => _errorText = null);

    try {
      await _twoFactorService.verifyCode(uid: widget.uid, code: _otpCode);
      await AppSession.instance.completeTwoFactorVerification();

      if (!mounted) return;
      AccountDestinationResolver.navigateToInitialDestination(
        context,
        AppSession.instance,
      );
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Two-Factor Authentication complete. Welcome!'),
        ),
      );
    } on TwoFactorException catch (e) {
      if (mounted) {
        setState(() => _errorText = e.message);
      }
    } catch (e) {
      if (mounted) {
        setState(() => _errorText = 'Verification failed: $e');
      }
    }
  }

  Future<void> _resendCode() async {
    if (_isResending || _resendSecondsLeft > 0) return;

    setState(() {
      _isResending = true;
      _errorText = null;
    });

    try {
      final updated = await _twoFactorService.issueChallenge(
        uid: widget.uid,
        destination: _currentChallenge.destination,
        isResend: true,
      );
      if (!mounted) return;
      setState(() => _currentChallenge = updated);
      _startCooldownTimer();
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('A new verification code has been issued.')),
      );
    } on TwoFactorException catch (e) {
      if (mounted) setState(() => _errorText = e.message);
    } catch (e) {
      if (mounted) setState(() => _errorText = 'Unable to resend code: $e');
    } finally {
      if (mounted) setState(() => _isResending = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(widget.flowTitle)),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Card(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: AppColors.primaryLight,
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: const Icon(
                          Icons.verified_user_outlined,
                          color: AppColors.primary,
                          size: 28,
                        ),
                      ),
                      const SizedBox(height: 16),
                      const Text(
                        'Two-Factor Verification',
                        style: TextStyle(
                          fontSize: 20,
                          fontWeight: FontWeight.w700,
                          color: AppColors.textPrimary,
                        ),
                      ),
                      const SizedBox(height: 6),
                      Text(
                        'Enter the 6-digit verification code sent via ${_currentChallenge.channelLabel} to ${_currentChallenge.destination}.',
                        style: const TextStyle(
                          fontSize: 13.5,
                          height: 1.45,
                          color: AppColors.textSecondary,
                        ),
                      ),
                      if (_currentChallenge.generatedCode.isNotEmpty) ...[
                        const SizedBox(height: 12),
                        Container(
                          width: double.infinity,
                          padding: const EdgeInsets.all(10),
                          decoration: BoxDecoration(
                            color: AppColors.accentLight,
                            borderRadius: BorderRadius.circular(10),
                            border: Border.all(
                              color: AppColors.accent.withValues(alpha: 0.4),
                            ),
                          ),
                          child: Text(
                            'Configured channel relay code: ${_currentChallenge.generatedCode} (expires in 5 mins)',
                            style: const TextStyle(
                              fontSize: 12.5,
                              fontWeight: FontWeight.w600,
                              color: AppColors.primary,
                            ),
                          ),
                        ),
                      ],
                      const SizedBox(height: 20),
                      OtpCodeInput(
                        errorText: _errorText,
                        onChanged: (code) {
                          _otpCode = code;
                          if (_errorText != null && code.length == 6) {
                            setState(() => _errorText = null);
                          }
                        },
                      ),
                      const SizedBox(height: 20),
                      AppSubmitButton(
                        label: 'Verify Code',
                        onPressed: _verify,
                      ),
                      const SizedBox(height: 12),
                      Center(
                        child: TextButton(
                          onPressed:
                              (_resendSecondsLeft > 0 || _isResending)
                                  ? null
                                  : _resendCode,
                          child: Text(
                            _resendSecondsLeft > 0
                                ? 'Resend code in ${_resendSecondsLeft}s'
                                : 'Resend Verification Code',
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
    );
  }
}
