import 'package:flutter/material.dart';

import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../../shared/widgets/liquid_glass.dart';
import '../models/admin_model.dart';
import '../services/system_admin_api_service.dart';
import '../services/vendor_review_service.dart';
import '../services/verification_review_service.dart';
import '../widgets/admin_app_bar.dart';
import '../widgets/admin_navigation_drawer.dart';
import '../widgets/admin_review_widgets.dart';
import 'admin_customers_screen.dart';
import 'admin_service_moderation_screen.dart';
import 'admin_support_disputes_screen.dart';
import 'admin_support_escalation_screen.dart';
import 'customer_verification_screen.dart';
import 'vendor_applications_screen.dart';

/// System Admin landing dashboard fetching live queue counts from protected
/// FastAPI administrative operational endpoints.
class AdminDashboardScreen extends StatefulWidget {
  const AdminDashboardScreen({
    super.key,
    this.opsServiceOverride,
    this.verificationServiceOverride,
    this.vendorServiceOverride,
    this.adminOverride,
  });

  final SystemAdminApiService? opsServiceOverride;
  final VerificationReviewService? verificationServiceOverride;
  final VendorReviewService? vendorServiceOverride;
  final AdminAccount? adminOverride;

  @override
  State<AdminDashboardScreen> createState() => _AdminDashboardScreenState();
}

class _AdminDashboardScreenState extends State<AdminDashboardScreen> {
  late final VerificationReviewService _verificationService =
      widget.verificationServiceOverride ?? VerificationReviewService();
  late final VendorReviewService _vendorService =
      widget.vendorServiceOverride ?? VendorReviewService();
  late final SystemAdminApiService _opsService =
      widget.opsServiceOverride ?? SystemAdminApiService();

  bool _loading = true;
  String? _error;
  int _pendingVerifications = 0;
  int _pendingVendorApps = 0;
  int _customersCount = 0;
  int _pendingServices = 0;
  int _openTickets = 0;
  int _openComplaints = 0;
  int _supportRequestsCount = 0;

  @override
  void initState() {
    super.initState();
    _loadMetrics();
  }

  Future<void> _loadMetrics() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final results = await Future.wait<dynamic>([
        _verificationService.getVerificationQueue(status: 'submitted'),
        _vendorService.getVendorApplicationQueue(status: 'submitted'),
        _opsService.listCustomers(pageSize: 1),
        _opsService.listServices(status: 'pending_review', pageSize: 1),
        _opsService.listSupportTickets(status: 'open', pageSize: 1),
        _opsService.listComplaints(status: 'submitted', pageSize: 1),
        _opsService.listMySupportRequests(pageSize: 1),
      ]);
      if (!mounted) return;
      setState(() {
        _pendingVerifications = (results[0] as List).length;
        _pendingVendorApps = (results[1] as List).length;
        _customersCount = (results[2] as PaginatedAdminResult).total;
        _pendingServices = (results[3] as PaginatedAdminResult).total;
        _openTickets = (results[4] as PaginatedAdminResult).total;
        _openComplaints = (results[5] as PaginatedAdminResult).total;
        _supportRequestsCount = (results[6] as PaginatedAdminResult).total;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = formatAdminActionError(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _openQueueScreen(Widget screen) async {
    await Navigator.of(context).push(
      MaterialPageRoute(builder: (_) => screen),
    );
    if (mounted) {
      _loadMetrics();
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: AppSession.instance,
      builder: (context, _) {
        final session = AppSession.instance;
        final admin = widget.adminOverride ?? session.currentAdmin;
        if (!hasActiveSystemAdminAccess(admin, session.isAdmin)) {
          return const AdminUnauthorizedScaffold(
            title: 'Admin Dashboard',
            activeItemId: 'admin_dashboard',
          );
        }

        return Scaffold(
          appBar: AdminAppBar(
            title: 'Admin Dashboard',
            role: admin?.role ?? AdminRole.systemAdmin,
            actions: [
              IconButton(
                onPressed: _loading ? null : _loadMetrics,
                icon: const Icon(Icons.refresh_rounded),
                tooltip: 'Refresh',
              ),
            ],
          ),
          endDrawer: AdminNavigationDrawer(
            admin: admin,
            currentRoute: 'admin_dashboard',
          ),
          body: GlassBackdrop(
            child: RefreshIndicator(
              onRefresh: _loadMetrics,
              child: ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.all(20),
              children: [
                if (_error != null) ...[
                  AppErrorBanner(
                    message: _error!,
                    onRetry: _loadMetrics,
                  ),
                  const SizedBox(height: 16),
                ],
                _QueueSummaryCard(
                  icon: Icons.verified_user_outlined,
                  title: 'Customer Verifications',
                  subtitle: _loading
                      ? 'Loading queue...'
                      : '$_pendingVerifications submitted awaiting review',
                  onTap: () => _openQueueScreen(
                    const CustomerVerificationScreen(),
                  ),
                ),
                const SizedBox(height: 14),
                _QueueSummaryCard(
                  icon: Icons.storefront_outlined,
                  title: 'Vendor Applications',
                  subtitle: _loading
                      ? 'Loading queue...'
                      : '$_pendingVendorApps submitted awaiting review',
                  onTap: () => _openQueueScreen(
                    const VendorApplicationsScreen(),
                  ),
                ),
                const SizedBox(height: 14),
                _QueueSummaryCard(
                  icon: Icons.people_outline_rounded,
                  title: 'Customer Management',
                  subtitle: _loading
                      ? 'Loading directory...'
                      : '$_customersCount customer accounts registered',
                  onTap: () => _openQueueScreen(
                    const AdminCustomersScreen(),
                  ),
                ),
                const SizedBox(height: 14),
                _QueueSummaryCard(
                  icon: Icons.design_services_outlined,
                  title: 'Service Moderation',
                  subtitle: _loading
                      ? 'Loading listings...'
                      : '$_pendingServices listings awaiting moderation',
                  onTap: () => _openQueueScreen(
                    const AdminServiceModerationScreen(),
                  ),
                ),
                const SizedBox(height: 14),
                _QueueSummaryCard(
                  icon: Icons.support_agent_outlined,
                  title: 'Support, Disputes & Reviews',
                  subtitle: _loading
                      ? 'Loading queues...'
                      : '$_openTickets open tickets · $_openComplaints complaints',
                  onTap: () => _openQueueScreen(
                    const AdminSupportDisputesScreen(),
                  ),
                ),
                const SizedBox(height: 14),
                _QueueSummaryCard(
                  icon: Icons.forward_to_inbox_outlined,
                  title: 'Escalate to Super Admin',
                  subtitle: _loading
                      ? 'Loading escalations...'
                      : '$_supportRequestsCount submitted support requests',
                  onTap: () => _openQueueScreen(
                    const AdminSupportEscalationScreen(),
                  ),
                ),
              ],
            ),
            ),
          ),
        );
      },
    );
  }
}

class _QueueSummaryCard extends StatelessWidget {
  const _QueueSummaryCard({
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
    return GlassCard(
      onTap: onTap,
      padding: const EdgeInsets.all(16),
      child: Row(
        children: [
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(
              color: AppColors.primaryLight,
              borderRadius: BorderRadius.circular(12),
            ),
            child: Icon(icon, color: AppColors.primary),
          ),
          const SizedBox(width: 14),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: Theme.of(context).textTheme.titleMedium?.copyWith(
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 3),
                Text(
                  subtitle,
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ],
            ),
          ),
          const Icon(
            Icons.chevron_right_rounded,
            color: AppColors.textMuted,
          ),
        ],
      ),
    );
  }
}
