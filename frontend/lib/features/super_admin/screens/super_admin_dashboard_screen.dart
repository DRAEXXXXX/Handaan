import 'package:flutter/material.dart';

import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../admin/models/admin_model.dart';
import '../../admin/screens/customer_verification_screen.dart';
import '../../admin/screens/vendor_applications_screen.dart';
import '../../admin/services/admin_service.dart';
import '../../admin/services/vendor_review_service.dart';
import '../../admin/services/verification_review_service.dart';
import '../../admin/widgets/admin_app_bar.dart';
import '../../admin/widgets/admin_navigation_drawer.dart';
import 'admin_audit_logs_screen.dart';
import 'create_admin_screen.dart';
import 'manage_admins_screen.dart';

/// Super Admin dashboard displaying live backend metrics and navigation cards.
class SuperAdminDashboardScreen extends StatefulWidget {
  const SuperAdminDashboardScreen({super.key});

  @override
  State<SuperAdminDashboardScreen> createState() =>
      _SuperAdminDashboardScreenState();
}

class _SuperAdminDashboardScreenState extends State<SuperAdminDashboardScreen> {
  final _adminService = AdminService();
  final _verificationService = VerificationReviewService();
  final _vendorService = VendorReviewService();

  bool _loading = true;
  String? _error;
  int _adminCount = 0;
  int _pendingInvites = 0;
  int _pendingVerifications = 0;
  int _pendingVendors = 0;

  @override
  void initState() {
    super.initState();
    _loadOverview();
  }

  Future<void> _loadOverview() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final accountsFuture = _adminService.getAdminAccounts();
      final verFuture = _verificationService.getVerificationQueue(
        status: 'submitted',
      );
      final venFuture = _vendorService.getVendorApplicationQueue(
        status: 'submitted',
      );

      final accounts = await accountsFuture;
      final ver = await verFuture;
      final ven = await venFuture;

      if (!mounted) return;
      setState(() {
        _adminCount = accounts.administrators.length;
        _pendingInvites = accounts.invitations
            .where((i) => i.status.value == 'pending')
            .length;
        _pendingVerifications = ver.length;
        _pendingVendors = ven.length;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = 'Failed to load Super Admin metrics: $e');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final admin = AppSession.instance.currentAdmin;
    if (admin != null && !admin.isSuperAdmin) {
      return Scaffold(
        appBar: const AdminAppBar(title: 'Access Denied'),
        body: const Center(
          child: Text('Super Admin privileges are required to view this page.'),
        ),
      );
    }

    return Scaffold(
      appBar: AdminAppBar(
        title: 'Super Admin',
        role: admin?.role ?? AdminRole.superAdmin,
        actions: [
          IconButton(
            onPressed: _loading ? null : _loadOverview,
            icon: const Icon(Icons.refresh_rounded),
          ),
        ],
      ),
      endDrawer: AdminNavigationDrawer(
        admin: admin,
        currentRoute: 'super_dashboard',
        onSignOut: () => AppSession.instance.signOut(),
      ),
      body: RefreshIndicator(
        onRefresh: _loadOverview,
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            if (_error != null)
              Container(
                margin: const EdgeInsets.only(bottom: 14),
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: AppColors.errorLight,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Text(
                  _error!,
                  style: const TextStyle(color: AppColors.error, fontSize: 13),
                ),
              ),
            _OverviewTile(
              icon: Icons.group_outlined,
              title: 'Manage Administrators',
              subtitle: _loading
                  ? 'Loading...'
                  : '$_adminCount admins • $_pendingInvites pending invitations',
              onTap: () => Navigator.of(context).push(
                MaterialPageRoute(builder: (_) => const ManageAdminsScreen()),
              ),
            ),
            const SizedBox(height: 12),
            _OverviewTile(
              icon: Icons.person_add_outlined,
              title: 'Create System Admin Invitation',
              subtitle: 'Invite a new System Admin via email-bound setup token',
              onTap: () => Navigator.of(context).push(
                MaterialPageRoute(builder: (_) => const CreateAdminScreen()),
              ),
            ),
            const SizedBox(height: 12),
            _OverviewTile(
              icon: Icons.history_outlined,
              title: 'Administrative Audit Logs',
              subtitle: 'Inspect all privileged administrative actions',
              onTap: () => Navigator.of(context).push(
                MaterialPageRoute(builder: (_) => const AdminAuditLogsScreen()),
              ),
            ),
            const SizedBox(height: 12),
            _OverviewTile(
              icon: Icons.verified_user_outlined,
              title: 'Customer Verification Oversight',
              subtitle: _loading
                  ? 'Loading...'
                  : '$_pendingVerifications submitted awaiting review',
              onTap: () => Navigator.of(context).push(
                MaterialPageRoute(
                  builder: (_) => const CustomerVerificationScreen(),
                ),
              ),
            ),
            const SizedBox(height: 12),
            _OverviewTile(
              icon: Icons.storefront_outlined,
              title: 'Vendor Application Oversight',
              subtitle: _loading
                  ? 'Loading...'
                  : '$_pendingVendors submitted awaiting review',
              onTap: () => Navigator.of(context).push(
                MaterialPageRoute(
                  builder: (_) => const VendorApplicationsScreen(),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _OverviewTile extends StatelessWidget {
  const _OverviewTile({
    required this.icon,
    required this.title,
    required this.subtitle,
    required this.onTap,
  });

  final IconData icon;
  final String title;
  final String subtitle;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: ListTile(
        contentPadding: const EdgeInsets.all(16),
        leading: Container(
          padding: const EdgeInsets.all(10),
          decoration: BoxDecoration(
            color: AppColors.primaryLight,
            borderRadius: BorderRadius.circular(10),
          ),
          child: Icon(icon, color: AppColors.primary),
        ),
        title: Text(
          title,
          style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15.5),
        ),
        subtitle: Padding(
          padding: const EdgeInsets.only(top: 4),
          child: Text(subtitle, style: const TextStyle(fontSize: 13)),
        ),
        trailing: const Icon(Icons.chevron_right_rounded),
        onTap: onTap,
      ),
    );
  }
}
