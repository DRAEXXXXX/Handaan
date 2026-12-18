import 'package:flutter/material.dart';

import '../../core/state/app_session.dart';
import '../../core/theme/app_theme.dart';
import '../../features/bookings_payments/screens/transactions_history_screen.dart';
import '../../features/super_admin/models/super_admin_section.dart';
import '../../features/super_admin/screens/super_admin_shell_screen.dart';

/// Opens live Transaction History for customers/vendors, Sanitized Transaction
/// Monitoring for Super Admins, or a role-isolation notice for System Admins.
void showTransactionHistorySheet(BuildContext context) {
  final session = AppSession.instance;
  final isAdmin = session.isAdmin;

  if (session.isSuperAdmin) {
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => const SuperAdminShellScreen(
          initialSection: SuperAdminSection.transactions,
        ),
      ),
    );
    return;
  }

  if (!isAdmin && session.isAuthenticated) {
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) =>
            TransactionsHistoryScreen(vendorMode: session.isApprovedVendor),
      ),
    );
    return;
  }

  final message = isAdmin
      ? 'Platform financial monitoring is restricted to Super Administrators. Use Support & Disputes to inspect booking complaint escalations.'
      : 'Sign in to inspect your Handaan booking payments and transaction records.';

  showModalBottomSheet<void>(
    context: context,
    backgroundColor: AppColors.surface,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
    ),
    builder: (context) {
      return SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                isAdmin ? 'Transaction Monitoring' : 'Transaction History',
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.w700,
                  color: AppColors.textPrimary,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                message,
                style: const TextStyle(
                  fontSize: 13.5,
                  height: 1.45,
                  color: AppColors.textSecondary,
                ),
              ),
            ],
          ),
        ),
      );
    },
  );
}
