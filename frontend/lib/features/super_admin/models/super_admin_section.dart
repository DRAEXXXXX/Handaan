import 'package:flutter/material.dart';

/// Sections exposed inside the Super Admin navigation shell.
enum SuperAdminSection {
  overview(
    title: 'Operational Overview',
    shortTitle: 'Overview',
    icon: Icons.dashboard_outlined,
  ),
  administrators(
    title: 'System Administrator Account Management',
    shortTitle: 'System Administrators',
    icon: Icons.manage_accounts_outlined,
  ),
  softDeleted(
    title: 'Soft-Deleted Accounts',
    shortTitle: 'Soft-Deleted Accounts',
    icon: Icons.restore_from_trash_outlined,
  ),
  auditTrail(
    title: 'Audit Trail',
    shortTitle: 'Audit Trail',
    icon: Icons.history_rounded,
  ),
  transactions(
    title: 'Transaction & Payout Monitoring',
    shortTitle: 'Transactions & Payouts',
    icon: Icons.account_balance_wallet_outlined,
  ),
  supportInbox(
    title: 'Administrative Support Inbox',
    shortTitle: 'Admin Support',
    icon: Icons.inbox_outlined,
  );

  const SuperAdminSection({
    required this.title,
    required this.shortTitle,
    required this.icon,
  });

  final String title;
  final String shortTitle;
  final IconData icon;
}
