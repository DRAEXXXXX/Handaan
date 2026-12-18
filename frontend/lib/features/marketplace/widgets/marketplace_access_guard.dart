import 'package:flutter/material.dart';

import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../auth/screens/sign_in_screen.dart';
import '../../auth/screens/sign_up_screen.dart';
import '../../profile/screens/verify_account_screen.dart';

/// Enforces consistent guest, unverified-customer, and role gating across
/// marketplace exploration, shortlist saving, and upcoming booking triggers.
class MarketplaceAccessGuard {
  MarketplaceAccessGuard._();

  /// Gates private personalization/shortlist actions behind authentication.
  /// Returns true when the caller may toggle shortlist items.
  static bool ensureCanShortlist(
    BuildContext context, {
    AppSession? sessionOverride,
    bool? isAuthenticatedOverride,
    bool? isAdminOverride,
  }) {
    final session = sessionOverride ?? AppSession.instance;
    final isAuth = isAuthenticatedOverride ?? session.isAuthenticated;
    final isAdmin = isAdminOverride ?? session.isAdmin;

    if (!isAuth) {
      _showGuestSignInPrompt(
        context,
        actionLabel: 'save services or vendors to your Event Plan shortlist',
      );
      return false;
    }
    if (isAdmin) {
      _showInfoDialog(
        context,
        title: 'Customer Feature Only',
        message:
            'Administrative accounts can browse marketplace listings, while saving shortlists and planning events is restricted to customer and vendor accounts.',
      );
      return false;
    }
    return true;
  }

  /// Gates transactional actions (Direct Booking, Custom Inquiry) behind
  /// authentication AND verified customer status.
  static void handleTransactionalAction(
    BuildContext context, {
    required String actionName,
    required String serviceName,
    VoidCallback? onAuthorized,
    AppSession? sessionOverride,
    bool? isAuthenticatedOverride,
    bool? isVerifiedOverride,
    bool? isAdminOverride,
  }) {
    final session = sessionOverride ?? AppSession.instance;
    final isAuth = isAuthenticatedOverride ?? session.isAuthenticated;
    final isAdmin = isAdminOverride ?? session.isAdmin;
    final isVerified =
        isVerifiedOverride ?? session.canPerformVerifiedTransactions;

    if (!isAuth) {
      _showGuestSignInPrompt(
        context,
        actionLabel: '$actionName for $serviceName',
      );
      return;
    }

    if (isAdmin) {
      _showInfoDialog(
        context,
        title: 'Administrative Account Restriction',
        message:
            'Administrative accounts cannot submit customer inquiries or bookings. Switch to a Verified Customer account to preview customer transactions.',
      );
      return;
    }

    if (!isVerified) {
      showDialog<void>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          backgroundColor: AppColors.surface,
          title: const Text('Account Verification Required'),
          content: Text(
            'Your account is signed in, but identity verification must be approved before you can $actionName for $serviceName.',
            style: const TextStyle(
              fontSize: 13.5,
              height: 1.45,
              color: AppColors.textSecondary,
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(dialogContext).pop(),
              child: const Text('Later'),
            ),
            ElevatedButton(
              style: ElevatedButton.styleFrom(minimumSize: const Size(140, 42)),
              onPressed: () {
                Navigator.of(dialogContext).pop();
                Navigator.of(context).push(
                  MaterialPageRoute(
                    builder: (_) => const VerifyAccountScreen(),
                  ),
                );
              },
              child: const Text('Verify Account'),
            ),
          ],
        ),
      );
      return;
    }

    if (onAuthorized != null) {
      onAuthorized();
      return;
    }

    _showInfoDialog(
      context,
      title: '$actionName — Upcoming in Milestone 3',
      message:
          'Your account is verified and eligible for "$serviceName". Interactive booking, custom quotation, and Xendit checkout workflows are scheduled for Milestone 3 (Inquiry & Booking Management).',
    );
  }

  static void _showGuestSignInPrompt(
    BuildContext context, {
    required String actionLabel,
  }) {
    showDialog<void>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        backgroundColor: AppColors.surface,
        title: const Text('Sign In Required'),
        content: Text(
          'Please sign in or create a Handaan customer account to $actionLabel.',
          style: const TextStyle(
            fontSize: 13.5,
            height: 1.45,
            color: AppColors.textSecondary,
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(),
            child: const Text('Browse as Guest'),
          ),
          TextButton(
            onPressed: () {
              Navigator.of(dialogContext).pop();
              Navigator.of(context).push(
                MaterialPageRoute(builder: (_) => const SignUpScreen()),
              );
            },
            child: const Text('Sign Up'),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(minimumSize: const Size(110, 42)),
            onPressed: () {
              Navigator.of(dialogContext).pop();
              Navigator.of(context).push(
                MaterialPageRoute(builder: (_) => const SignInScreen()),
              );
            },
            child: const Text('Sign In'),
          ),
        ],
      ),
    );
  }

  static void _showInfoDialog(
    BuildContext context, {
    required String title,
    required String message,
  }) {
    showDialog<void>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        backgroundColor: AppColors.surface,
        title: Text(title),
        content: Text(
          message,
          style: const TextStyle(
            fontSize: 13.5,
            height: 1.45,
            color: AppColors.textSecondary,
          ),
        ),
        actions: [
          ElevatedButton(
            style: ElevatedButton.styleFrom(minimumSize: const Size(100, 40)),
            onPressed: () => Navigator.of(dialogContext).pop(),
            child: const Text('Close'),
          ),
        ],
      ),
    );
  }
}
