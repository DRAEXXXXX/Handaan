import 'package:flutter/material.dart';

import '../../core/navigation/account_destination_resolver.dart';
import '../../core/state/app_session.dart';
import '../../features/admin/models/admin_model.dart';
import '../../features/admin/screens/admin_customers_screen.dart';
import '../../features/admin/screens/admin_dashboard_screen.dart';
import '../../features/admin/screens/admin_service_moderation_screen.dart';
import '../../features/admin/screens/admin_support_disputes_screen.dart';
import '../../features/admin/screens/admin_support_escalation_screen.dart';
import '../../features/admin/screens/customer_verification_screen.dart';
import '../../features/admin/screens/vendor_applications_screen.dart';
import '../../features/auth/screens/sign_in_screen.dart';
import '../../features/auth/screens/sign_up_screen.dart';
import '../../features/bookings_payments/screens/customer_bookings_screen.dart';
import '../../features/bookings_payments/screens/customer_inquiries_screen.dart';
import '../../features/bookings_payments/screens/vendor_bookings_screen.dart';
import '../../features/bookings_payments/screens/vendor_inquiries_screen.dart';
import '../../features/bookings_payments/screens/vendor_payouts_screen.dart';
import '../../features/bookings_payments/screens/vendor_services_screen.dart';
import '../../features/dashboard/screens/dashboard_screen.dart';
import '../../features/marketplace/screens/event_plan_preview_view.dart';
import '../../features/messaging/screens/conversations_screen.dart';
import '../../features/notifications/screens/notifications_screen.dart';
import '../../features/profile/screens/profile_screen.dart';
import '../../features/reviews_support/screens/customer_reviews_screen.dart';
import '../../features/reviews_support/screens/support_center_screen.dart';
import '../../features/reviews_support/screens/vendor_reviews_screen.dart';
import '../../features/settings/screens/settings_screen.dart';
import '../../features/super_admin/models/super_admin_section.dart';
import '../../features/super_admin/screens/super_admin_shell_screen.dart';
import '../../features/vendor_application/screens/vendor_applicant_dashboard_screen.dart';
import '../../features/vendor_application/screens/vendor_application_screen.dart';
import '../../features/vendor_application/screens/vendor_dashboard_screen.dart';
import 'app_navigation_drawer.dart';
import 'transaction_history_sheet.dart';

/// Builds the shared [AppNavigationDrawer] populated with the active user's
/// role-specific menu items (`Super Admin`, `System Admin`, `Vendor`, `Customer`, or `Guest`).
Widget buildRoleNavigationDrawer(
  BuildContext context, {
  required String activeItemId,
  ValueChanged<SuperAdminSection>? onSelectSuperAdminSection,
  VoidCallback? onSignOut,
  AdminAccount? adminOverride,
}) {
  final session = AppSession.instance;
  final admin = adminOverride ?? session.currentAdmin;
  final user = session.currentUser;

  final isAuthenticated = adminOverride != null || session.isAuthenticated;
  final isSuperAdmin =
      adminOverride?.isSuperAdmin ?? session.isSuperAdmin;
  final isAdmin =
      (adminOverride?.isActive ?? false) || session.isAdmin;
  final isVendor = !isAdmin && session.isApprovedVendor;
  final isVendorApplicant =
      !isAdmin && !isVendor && AccountDestinationResolver.isVendorApplicant(session);
  final isVerifiedCustomer = !isAdmin && session.isVerifiedCustomer;

  final roleLabel = isSuperAdmin
      ? 'Super Admin'
      : isAdmin
          ? 'System Admin'
          : isVendor
              ? 'Vendor'
              : isVendorApplicant
                  ? 'Vendor Applicant'
                  : isVerifiedCustomer
                      ? 'Verified Customer'
                      : isAuthenticated
                          ? 'Customer'
                          : 'Guest';

  final displayName = admin?.fullName.isNotEmpty == true
      ? admin!.fullName
      : (user?.fullName.isNotEmpty == true
            ? user!.fullName
            : (isAuthenticated ? 'Handaan Account' : 'Explore Handaan'));
  final email = admin?.email.isNotEmpty == true ? admin!.email : user?.email;

  void pushIfDifferent(String itemId, Widget destination, {bool replace = false}) {
    if (activeItemId == itemId) return;
    final navigator = Navigator.of(context);
    if (replace) {
      navigator.pushReplacement(MaterialPageRoute(builder: (_) => destination));
    } else {
      navigator.push(MaterialPageRoute(builder: (_) => destination));
    }
  }

  void openSuperAdmin(SuperAdminSection section, String itemId) {
    if (onSelectSuperAdminSection != null) {
      onSelectSuperAdminSection(section);
      return;
    }
    pushIfDifferent(
      itemId,
      SuperAdminShellScreen(initialSection: section),
    );
  }

  final items = <AppDrawerItem>[];

  if (!isAuthenticated) {
    items.addAll([
      AppDrawerItem(
        id: 'marketplace',
        label: 'Marketplace',
        initiallyExpanded:
            activeItemId == 'dashboard' ||
            activeItemId == 'event_plan',
        children: [
          AppDrawerItem(
            id: 'dashboard',
            label: 'Explore Services',
            onTap: () => pushIfDifferent('dashboard', const DashboardScreen()),
          ),
          AppDrawerItem(
            id: 'event_plan',
            label: 'Event Plan Preview',
            onTap: () => pushIfDifferent(
              'event_plan',
              const EventPlanPreviewScreen(),
            ),
          ),
        ],
      ),
      AppDrawerItem(
        id: 'sign_up',
        label: 'Sign Up',
        onTap: () => pushIfDifferent('sign_up', const SignUpScreen()),
      ),
      AppDrawerItem(
        id: 'sign_in',
        label: 'Sign In',
        onTap: () => pushIfDifferent('sign_in', const SignInScreen()),
      ),
      AppDrawerItem(
        id: 'settings',
        label: 'Settings',
        onTap: () => pushIfDifferent('settings', const SettingsScreen()),
      ),
    ]);
  } else {
    if (isSuperAdmin) {
      items.add(
        AppDrawerItem(
          id: 'admin_portal',
          label: 'Admin Portal',
          initiallyExpanded: onSelectSuperAdminSection != null,
          children: [
            AppDrawerItem(
              id: 'super_overview',
              label: 'Operational Overview',
              onTap: () => openSuperAdmin(
                SuperAdminSection.overview,
                'super_overview',
              ),
            ),
            AppDrawerItem(
              id: 'super_administrators',
              label: 'System Administrator Account Management',
              onTap: () => openSuperAdmin(
                SuperAdminSection.administrators,
                'super_administrators',
              ),
            ),
            AppDrawerItem(
              id: 'super_soft_deleted',
              label: 'Soft-Deleted Accounts',
              onTap: () => openSuperAdmin(
                SuperAdminSection.softDeleted,
                'super_soft_deleted',
              ),
            ),
            AppDrawerItem(
              id: 'super_audit',
              label: 'Audit Trail',
              onTap: () => openSuperAdmin(
                SuperAdminSection.auditTrail,
                'super_audit',
              ),
            ),
            AppDrawerItem(
              id: 'super_transactions',
              label: 'Transaction & Payout Monitoring',
              onTap: () => openSuperAdmin(
                SuperAdminSection.transactions,
                'super_transactions',
              ),
            ),
            AppDrawerItem(
              id: 'super_support_inbox',
              label: 'Administrative Support Inbox',
              onTap: () => openSuperAdmin(
                SuperAdminSection.supportInbox,
                'super_support_inbox',
              ),
            ),
          ],
        ),
      );
    } else if (isAdmin) {
      items.add(
        AppDrawerItem(
          id: 'admin_portal',
          label: 'Admin Portal',
          initiallyExpanded: activeItemId.startsWith('admin_'),
          children: [
            AppDrawerItem(
              id: 'admin_dashboard',
              label: 'Admin Dashboard',
              onTap: () => pushIfDifferent(
                'admin_dashboard',
                const AdminDashboardScreen(),
                replace: activeItemId.startsWith('admin_'),
              ),
            ),
            AppDrawerItem(
              id: 'admin_customers',
              label: 'Customer Management',
              onTap: () => pushIfDifferent(
                'admin_customers',
                const AdminCustomersScreen(),
                replace: activeItemId.startsWith('admin_'),
              ),
            ),
            AppDrawerItem(
              id: 'admin_verifications',
              label: 'Customer Verifications',
              onTap: () => pushIfDifferent(
                'admin_verifications',
                const CustomerVerificationScreen(),
                replace: activeItemId.startsWith('admin_'),
              ),
            ),
            AppDrawerItem(
              id: 'admin_vendors',
              label: 'Vendor Applications',
              onTap: () => pushIfDifferent(
                'admin_vendors',
                const VendorApplicationsScreen(),
                replace: activeItemId.startsWith('admin_'),
              ),
            ),
            AppDrawerItem(
              id: 'admin_services',
              label: 'Service Moderation',
              onTap: () => pushIfDifferent(
                'admin_services',
                const AdminServiceModerationScreen(),
                replace: activeItemId.startsWith('admin_'),
              ),
            ),
            AppDrawerItem(
              id: 'admin_support',
              label: 'Support & Disputes',
              onTap: () => pushIfDifferent(
                'admin_support',
                const AdminSupportDisputesScreen(),
                replace: activeItemId.startsWith('admin_'),
              ),
            ),
            AppDrawerItem(
              id: 'admin_escalations',
              label: 'Escalate to Super Admin',
              onTap: () => pushIfDifferent(
                'admin_escalations',
                const AdminSupportEscalationScreen(),
                replace: activeItemId.startsWith('admin_'),
              ),
            ),
          ],
        ),
      );
    }

    if (isVendor) {
      items.addAll([
        AppDrawerItem(
          id: 'vendor_portal',
          label: 'Vendor Portal',
          initiallyExpanded: activeItemId.startsWith('vendor_'),
          children: [
            AppDrawerItem(
              id: 'vendor_dashboard',
              label: 'Vendor Dashboard',
              onTap: () => pushIfDifferent(
                'vendor_dashboard',
                const VendorDashboardScreen(),
              ),
            ),
            AppDrawerItem(
              id: 'vendor_services',
              label: 'Manage Services & Dates',
              onTap: () => pushIfDifferent(
                'vendor_services',
                const VendorServicesScreen(),
              ),
            ),
            AppDrawerItem(
              id: 'vendor_inquiries',
              label: 'Incoming Inquiries & Quotes',
              onTap: () => pushIfDifferent(
                'vendor_inquiries',
                const VendorInquiriesScreen(),
              ),
            ),
            AppDrawerItem(
              id: 'vendor_bookings',
              label: 'Vendor Bookings',
              onTap: () => pushIfDifferent(
                'vendor_bookings',
                const VendorBookingsScreen(),
              ),
            ),
            AppDrawerItem(
              id: 'vendor_messages',
              label: 'Messages',
              onTap: () => pushIfDifferent(
                'vendor_messages',
                const ConversationsScreen(isVendorView: true),
              ),
            ),
            AppDrawerItem(
              id: 'vendor_notifications',
              label: 'Notifications',
              onTap: () => pushIfDifferent(
                'vendor_notifications',
                const NotificationsScreen(),
              ),
            ),
            AppDrawerItem(
              id: 'vendor_reviews',
              label: 'Customer Reviews',
              onTap: () => pushIfDifferent(
                'vendor_reviews',
                const VendorReviewsScreen(isVendorPortal: true),
              ),
            ),
            AppDrawerItem(
              id: 'vendor_support',
              label: 'Help & Support',
              onTap: () => pushIfDifferent(
                'vendor_support',
                const SupportCenterScreen(),
              ),
            ),
            AppDrawerItem(
              id: 'vendor_payouts',
              label: 'Vendor Payouts',
              onTap: () => pushIfDifferent(
                'vendor_payouts',
                const VendorPayoutsScreen(),
              ),
            ),
            AppDrawerItem(
              id: 'vendor_application',
              label: 'Vendor Profile & Application',
              onTap: () => pushIfDifferent(
                'vendor_application',
                const VendorApplicationScreen(),
              ),
            ),
          ],
        ),
      ]);
    } else if (isVendorApplicant) {
      items.add(
        AppDrawerItem(
          id: 'vendor_applicant_dashboard',
          label: 'Vendor Application Status',
          onTap: () => pushIfDifferent(
            'vendor_applicant_dashboard',
            const VendorApplicantDashboardScreen(),
          ),
        ),
      );
    }

    items.addAll([
      AppDrawerItem(
        id: 'marketplace',
        label: 'Marketplace',
        initiallyExpanded:
            !isAdmin &&
            (activeItemId == 'dashboard' ||
                activeItemId == 'event_plan' ||
                activeItemId.startsWith('customer_')),
        children: [
          AppDrawerItem(
            id: 'dashboard',
            label: 'Explore Services',
            onTap: () => pushIfDifferent('dashboard', const DashboardScreen()),
          ),
          AppDrawerItem(
            id: 'event_plan',
            label: 'Event Plan Preview',
            onTap: () => pushIfDifferent(
              'event_plan',
              const EventPlanPreviewScreen(),
            ),
          ),
          if (!isAdmin && isVerifiedCustomer) ...[
            AppDrawerItem(
              id: 'customer_inquiries',
              label: 'My Inquiries & Quotations',
              onTap: () => pushIfDifferent(
                'customer_inquiries',
                const CustomerInquiriesScreen(),
              ),
            ),
            AppDrawerItem(
              id: 'customer_bookings',
              label: 'My Bookings & Checkout',
              onTap: () => pushIfDifferent(
                'customer_bookings',
                const CustomerBookingsScreen(),
              ),
            ),
            AppDrawerItem(
              id: 'customer_messages',
              label: 'Messages',
              onTap: () => pushIfDifferent(
                'customer_messages',
                const ConversationsScreen(),
              ),
            ),
            AppDrawerItem(
              id: 'customer_reviews',
              label: 'My Reviews',
              onTap: () => pushIfDifferent(
                'customer_reviews',
                const CustomerReviewsScreen(),
              ),
            ),
            AppDrawerItem(
              id: 'customer_notifications',
              label: 'Notifications',
              onTap: () => pushIfDifferent(
                'customer_notifications',
                const NotificationsScreen(),
              ),
            ),
            AppDrawerItem(
              id: 'customer_support',
              label: 'Help & Support',
              onTap: () => pushIfDifferent(
                'customer_support',
                const SupportCenterScreen(),
              ),
            ),
          ],
        ],
      ),
      AppDrawerItem(
        id: 'profile',
        label: 'Profile',
        onTap: () => pushIfDifferent('profile', const ProfileScreen()),
      ),
      AppDrawerItem(
        id: 'transaction_history',
        label: 'Transaction History',
        onTap: () => showTransactionHistorySheet(context),
      ),
      AppDrawerItem(
        id: 'settings',
        label: 'Settings',
        onTap: () => pushIfDifferent('settings', const SettingsScreen()),
      ),
    ]);
  }

  Future<void> defaultSignOut() async {
    await AccountDestinationResolver.signOutToSignIn(context);
  }

  return AppNavigationDrawer(
    items: items,
    roleLabel: roleLabel,
    displayName: displayName,
    email: email,
    activeItemId: activeItemId,
    onSignOut: isAuthenticated ? (onSignOut ?? defaultSignOut) : null,
  );
}
