import 'package:flutter/material.dart';

import '../../features/admin/screens/admin_dashboard_screen.dart';
import '../../features/auth/screens/sign_in_screen.dart';
import '../../features/dashboard/screens/dashboard_screen.dart';
import '../../features/super_admin/screens/super_admin_shell_screen.dart';
import '../../features/vendor_application/screens/vendor_applicant_dashboard_screen.dart';
import '../../features/vendor_application/screens/vendor_dashboard_screen.dart';
import '../models/vendor_application.dart';
import '../state/app_session.dart';

/// Resolved initial destination category derived strictly from authenticated
/// backend/Firestore profile state and administrative claims.
enum AccountDestinationType {
  superAdmin('Super Admin Dashboard'),
  systemAdmin('System Admin Dashboard'),
  approvedVendor('Vendor Dashboard'),
  vendorApplicant('Vendor Applicant Dashboard'),
  verifiedCustomer('Verified Customer Home'),
  customer('Customer Home');

  const AccountDestinationType(this.label);
  final String label;
}

/// Centralizes post-authentication routing and clean sign-out stack reset.
class AccountDestinationResolver {
  AccountDestinationResolver._();

  /// Returns true when the vendor application status represents an active or
  /// previously submitted applicant who is not yet an approved vendor.
  static bool isVendorApplicantStatus(VendorApplicationStatus status) {
    return status == VendorApplicationStatus.draft ||
        status == VendorApplicationStatus.submitted ||
        status == VendorApplicationStatus.underReview ||
        status == VendorApplicationStatus.requiresAdditionalInfo ||
        status == VendorApplicationStatus.rejected;
  }

  /// Pure role/status resolution helper suitable for deterministic unit tests.
  static AccountDestinationType resolveTypeFromState({
    required bool isSuperAdmin,
    required bool isSystemAdmin,
    required bool isApprovedVendor,
    required bool isVerifiedCustomer,
    required VendorApplicationStatus vendorApplicationStatus,
  }) {
    if (isSuperAdmin) return AccountDestinationType.superAdmin;
    if (isSystemAdmin) return AccountDestinationType.systemAdmin;
    if (isApprovedVendor) return AccountDestinationType.approvedVendor;
    if (isVerifiedCustomer &&
        isVendorApplicantStatus(vendorApplicationStatus)) {
      return AccountDestinationType.vendorApplicant;
    }
    if (isVerifiedCustomer) return AccountDestinationType.verifiedCustomer;
    return AccountDestinationType.customer;
  }

  /// Resolves the initial destination from the live [AppSession].
  static AccountDestinationType resolveType(AppSession session) {
    final vendorAppStatus =
        session.currentVendorApplication?.status ??
        VendorApplicationStatus.fromString(
          session.currentUser?.vendorApplicationStatus,
        );

    return resolveTypeFromState(
      isSuperAdmin: session.isSuperAdmin,
      isSystemAdmin: session.isSystemAdmin,
      isApprovedVendor: session.isApprovedVendor,
      isVerifiedCustomer: session.isVerifiedCustomer,
      vendorApplicationStatus: vendorAppStatus,
    );
  }

  /// Returns true if [session] is a verified customer with a non-approved
  /// vendor application record.
  static bool isVendorApplicant(AppSession session) {
    return resolveType(session) == AccountDestinationType.vendorApplicant;
  }

  /// Builds the root destination widget for [type].
  static Widget buildDestination(AccountDestinationType type) {
    return switch (type) {
      AccountDestinationType.superAdmin => const SuperAdminShellScreen(),
      AccountDestinationType.systemAdmin => const AdminDashboardScreen(),
      AccountDestinationType.approvedVendor => const VendorDashboardScreen(),
      AccountDestinationType.vendorApplicant =>
        const VendorApplicantDashboardScreen(),
      AccountDestinationType.verifiedCustomer => const DashboardScreen(),
      AccountDestinationType.customer => const DashboardScreen(),
    };
  }

  /// Replaces the navigation stack with the authenticated account's initial
  /// dashboard so no stale routes from previous sessions remain.
  static AccountDestinationType navigateToInitialDestination(
    BuildContext context,
    AppSession session,
  ) {
    final type = resolveType(session);
    final destination = buildDestination(type);
    Navigator.of(context).pushAndRemoveUntil(
      MaterialPageRoute(builder: (_) => destination),
      (_) => false,
    );
    return type;
  }

  /// Signs out, clears in-memory session state, resets the navigation stack to
  /// guest [DashboardScreen], and pushes [SignInScreen] so the user lands on
  /// login while guests can still navigate back to [DashboardScreen].
  static Future<void> signOutToSignIn(BuildContext context) async {
    await AppSession.instance.signOut();
    if (!context.mounted) return;
    final navigator = Navigator.of(context);
    navigator.pushAndRemoveUntil(
      MaterialPageRoute(builder: (_) => const DashboardScreen()),
      (_) => false,
    );
    navigator.push(
      MaterialPageRoute(builder: (_) => const SignInScreen()),
    );
  }
}
