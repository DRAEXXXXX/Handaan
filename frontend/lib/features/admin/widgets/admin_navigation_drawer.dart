import 'package:flutter/material.dart';

import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../models/admin_model.dart';

/// Shared role-based right-side navigation drawer delegating to
/// [buildRoleNavigationDrawer] so all admin and non-admin screens share one UI.
class AdminNavigationDrawer extends StatelessWidget {
  const AdminNavigationDrawer({
    super.key,
    required this.admin,
    required this.currentRoute,
    this.onSignOut,
  });

  final AdminAccount? admin;
  final String currentRoute;
  final VoidCallback? onSignOut;

  static String _mapRouteToItemId(String route) {
    return switch (route) {
      'verifications' => 'admin_verifications',
      'vendor_applications' => 'admin_vendors',
      'admin_dashboard' => 'admin_dashboard',
      'admin_customers' => 'admin_customers',
      'admin_services' => 'admin_services',
      'admin_support' => 'admin_support',
      'admin_escalations' => 'admin_escalations',
      'super_overview' => 'super_overview',
      'super_administrators' || 'manage_admins' => 'super_administrators',
      'super_soft_deleted' => 'super_soft_deleted',
      'super_audit' || 'audit_logs' => 'super_audit',
      'super_transactions' => 'super_transactions',
      'super_support_inbox' => 'super_support_inbox',
      _ => route,
    };
  }

  @override
  Widget build(BuildContext context) {
    return buildRoleNavigationDrawer(
      context,
      activeItemId: _mapRouteToItemId(currentRoute),
      adminOverride: admin,
      onSignOut: onSignOut,
    );
  }
}
