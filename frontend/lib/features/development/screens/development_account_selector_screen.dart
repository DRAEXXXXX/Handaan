import 'package:flutter/material.dart';

import '../../../core/navigation/account_destination_resolver.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../config/development_account_config.dart';
import '../services/development_account_service.dart';
import '../widgets/development_account_card.dart';

/// Development-only account selector screen allowing developers to authenticate
/// as any of the six seeded Handaan account tiers using real credentials.
class DevelopmentAccountSelectorScreen extends StatefulWidget {
  const DevelopmentAccountSelectorScreen({
    super.key,
    this.service,
    this.accounts,
    this.isEnabledOverride,
    this.onAuthenticated,
  });

  final DevelopmentAccountService? service;
  final List<DevelopmentAccountOption>? accounts;
  final bool? isEnabledOverride;
  final void Function(BuildContext context, DevelopmentSignInResult result)?
  onAuthenticated;

  @override
  State<DevelopmentAccountSelectorScreen> createState() =>
      _DevelopmentAccountSelectorScreenState();
}

class _DevelopmentAccountSelectorScreenState
    extends State<DevelopmentAccountSelectorScreen> {
  late final DevelopmentAccountService _service =
      widget.service ??
      DevelopmentAccountService(isEnabledOverride: widget.isEnabledOverride);

  DevelopmentAccountType? _loadingType;
  String? _errorMessage;

  bool get _isEnabled =>
      widget.isEnabledOverride ?? DevelopmentAccountConfig.isEnabled;

  List<DevelopmentAccountOption> get _accounts =>
      widget.accounts ?? DevelopmentAccountConfig.accounts;

  Future<void> _handleSelect(DevelopmentAccountOption option) async {
    if (_loadingType != null) return;

    setState(() {
      _loadingType = option.type;
      _errorMessage = null;
    });

    try {
      final result = await _service.signInAs(option);
      if (!mounted) return;

      if (widget.onAuthenticated != null) {
        widget.onAuthenticated!(context, result);
      } else {
        AccountDestinationResolver.navigateToInitialDestination(
          context,
          AppSession.instance,
        );
      }
    } on DevelopmentAuthException catch (e) {
      if (mounted) {
        setState(() => _errorMessage = e.message);
      }
    } catch (e) {
      if (mounted) {
        setState(
          () => _errorMessage =
              'Unexpected error while signing in as ${option.label}: $e',
        );
      }
    } finally {
      if (mounted) {
        setState(() => _loadingType = null);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    if (!_isEnabled) {
      return Scaffold(
        appBar: AppBar(title: const Text('Development Mode Unavailable')),
        body: const Center(
          child: Padding(
            padding: EdgeInsets.all(24),
            child: Text(
              'The Development Mode Account Switcher is disabled in this build.',
              textAlign: TextAlign.center,
            ),
          ),
        ),
      );
    }

    final accounts = _accounts;

    return Scaffold(
      appBar: AppBar(title: const Text('Development Account Switcher')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Center(
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 880),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(14),
                    decoration: BoxDecoration(
                      color: AppColors.warningLight,
                      borderRadius: BorderRadius.circular(12),
                      border: Border.all(
                        color: AppColors.warning.withValues(alpha: 0.4),
                      ),
                    ),
                    child: const Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Icon(
                          Icons.developer_mode_rounded,
                          color: AppColors.warning,
                          size: 22,
                        ),
                        SizedBox(width: 12),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'Development Environment Active',
                                style: TextStyle(
                                  fontSize: 14,
                                  fontWeight: FontWeight.w700,
                                  color: AppColors.warning,
                                ),
                              ),
                              SizedBox(height: 3),
                              Text(
                                'Selecting an account signs in through Firebase Auth, completes the Firestore 2FA challenge, and routes using live backend claims and profile state. Unavailable in production builds.',
                                style: TextStyle(
                                  fontSize: 12.5,
                                  height: 1.4,
                                  color: AppColors.textPrimary,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                  ),
                  if (_errorMessage != null) ...[
                    const SizedBox(height: 14),
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                        color: AppColors.errorLight,
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(
                          color: AppColors.error.withValues(alpha: 0.35),
                        ),
                      ),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Icon(
                            Icons.error_outline_rounded,
                            color: AppColors.error,
                            size: 20,
                          ),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              _errorMessage!,
                              style: const TextStyle(
                                fontSize: 13,
                                height: 1.4,
                                color: AppColors.error,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                  const SizedBox(height: 18),
                  const Text(
                    'Select a Development Account',
                    style: TextStyle(
                      fontSize: 17,
                      fontWeight: FontWeight.w700,
                      color: AppColors.textPrimary,
                    ),
                  ),
                  const SizedBox(height: 4),
                  const Text(
                    'Credentials are loaded from local compile-time configuration (config/dev_accounts.json).',
                    style: TextStyle(
                      fontSize: 13,
                      color: AppColors.textSecondary,
                    ),
                  ),
                  const SizedBox(height: 16),
                  LayoutBuilder(
                    builder: (context, constraints) {
                      final isWide = constraints.maxWidth >= 680;
                      if (!isWide) {
                        return Column(
                          children: [
                            for (var i = 0; i < accounts.length; i++) ...[
                              DevelopmentAccountCard(
                                option: accounts[i],
                                isLoading: _loadingType == accounts[i].type,
                                isDisabled: _loadingType != null,
                                onTap: () => _handleSelect(accounts[i]),
                              ),
                              if (i < accounts.length - 1)
                                const SizedBox(height: 12),
                            ],
                          ],
                        );
                      }

                      const spacing = 14.0;
                      final cardWidth = (constraints.maxWidth - spacing) / 2;
                      return Wrap(
                        spacing: spacing,
                        runSpacing: spacing,
                        children: accounts
                            .map(
                              (account) => SizedBox(
                                width: cardWidth,
                                child: DevelopmentAccountCard(
                                  option: account,
                                  isLoading: _loadingType == account.type,
                                  isDisabled: _loadingType != null,
                                  onTap: () => _handleSelect(account),
                                ),
                              ),
                            )
                            .toList(),
                      );
                    },
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
