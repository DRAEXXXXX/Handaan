import 'package:flutter/material.dart';

import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../../shared/widgets/liquid_glass.dart';
import '../../bookings_payments/models/milestone3_models.dart';
import '../../bookings_payments/screens/transactions_history_screen.dart';
import '../../bookings_payments/screens/vendor_bookings_screen.dart';
import '../../bookings_payments/screens/vendor_inquiries_screen.dart';
import '../../bookings_payments/screens/vendor_payouts_screen.dart';
import '../../bookings_payments/screens/vendor_services_screen.dart';
import '../../bookings_payments/services/milestone3_api_service.dart';
import '../../dashboard/screens/dashboard_screen.dart';
import '../../marketplace/models/marketplace_models.dart';
import '../../notifications/widgets/notification_bell_button.dart';
import '../../profile/screens/profile_screen.dart';
import '../../settings/screens/settings_screen.dart';
import 'vendor_application_screen.dart';

/// Approved Vendor Portal dashboard connected to Milestone 3 backend metrics,
/// services, inquiries, quotations, bookings, and masked payout summaries.
class VendorDashboardScreen extends StatefulWidget {
  const VendorDashboardScreen({super.key, this.apiService});

  final Milestone3ApiService? apiService;

  @override
  State<VendorDashboardScreen> createState() => _VendorDashboardScreenState();
}

class _VendorDashboardScreenState extends State<VendorDashboardScreen> {
  late final Milestone3ApiService _api =
      widget.apiService ?? Milestone3ApiService.instance;

  bool _loading = true;
  String? _loadError;
  VendorDashboardSummaryModel? _summary;

  @override
  void initState() {
    super.initState();
    _loadDashboard();
  }

  Future<void> _loadDashboard() async {
    setState(() {
      _loading = true;
      _loadError = null;
    });
    try {
      final summary = await _api.fetchVendorDashboard();
      if (!mounted) return;
      setState(() {
        _summary = summary;
        _loading = false;
      });
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _loadError = err.toString();
        _loading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: AppSession.instance,
      builder: (context, _) {
        final session = AppSession.instance;
        final user = session.currentUser;
        final app = session.currentVendorApplication;

        return Scaffold(
          appBar: AppBar(
            title: const Text('Vendor Dashboard'),
            actions: [
              const NotificationBellButton(),
              IconButton(
                icon: const Icon(Icons.refresh),
                tooltip: 'Refresh vendor portal',
                onPressed: _loadDashboard,
              ),
              const AppDrawerMenuButton(),
            ],
          ),
          endDrawer: buildRoleNavigationDrawer(
            context,
            activeItemId: 'vendor_dashboard',
          ),
          body: GlassBackdrop(
            child: SafeArea(
              child: SingleChildScrollView(
              padding: const EdgeInsets.all(20),
              child: Center(
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 720),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(20),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                children: [
                                  Container(
                                    padding: const EdgeInsets.all(12),
                                    decoration: BoxDecoration(
                                      color: AppColors.primaryLight,
                                      borderRadius: BorderRadius.circular(12),
                                    ),
                                    child: const Icon(
                                      Icons.store_mall_directory_outlined,
                                      color: AppColors.primary,
                                      size: 26,
                                    ),
                                  ),
                                  const SizedBox(width: 12),
                                  Expanded(
                                    child: Column(
                                      crossAxisAlignment:
                                          CrossAxisAlignment.start,
                                      children: [
                                        Text(
                                          _summary?.businessName.isNotEmpty ==
                                                  true
                                              ? _summary!.businessName
                                              : (user?.fullName.isNotEmpty ==
                                                        true
                                                    ? user!.fullName
                                                    : 'Approved Vendor'),
                                          style: const TextStyle(
                                            fontSize: 18,
                                            fontWeight: FontWeight.w700,
                                            color: AppColors.textPrimary,
                                          ),
                                        ),
                                        if (user?.email.isNotEmpty == true)
                                          Text(
                                            user!.email,
                                            style: const TextStyle(
                                              fontSize: 13,
                                              color: AppColors.textSecondary,
                                            ),
                                          ),
                                      ],
                                    ),
                                  ),
                                  Container(
                                    padding: const EdgeInsets.symmetric(
                                      horizontal: 10,
                                      vertical: 5,
                                    ),
                                    decoration: BoxDecoration(
                                      color: AppColors.successLight,
                                      borderRadius: BorderRadius.circular(20),
                                      border: Border.all(
                                        color: AppColors.success.withValues(
                                          alpha: 0.35,
                                        ),
                                      ),
                                    ),
                                    child: const Text(
                                      'Approved Vendor',
                                      style: TextStyle(
                                        fontSize: 11.5,
                                        fontWeight: FontWeight.w700,
                                        color: AppColors.success,
                                      ),
                                    ),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 16),
                              const Divider(),
                              const SizedBox(height: 14),
                              if (_loading)
                                const Padding(
                                  padding: EdgeInsets.symmetric(vertical: 12),
                                  child: Center(
                                    child: CircularProgressIndicator(
                                      strokeWidth: 2,
                                    ),
                                  ),
                                )
                              else if (_summary != null) ...[
                                Wrap(
                                  spacing: 12,
                                  runSpacing: 12,
                                  children: [
                                    _KpiCard(
                                      label: 'Active Services',
                                      value:
                                          '${_summary!.activeServicesCount} / ${_summary!.totalServicesCount}',
                                    ),
                                    _KpiCard(
                                      label: 'Open Inquiries',
                                      value: '${_summary!.openInquiriesCount}',
                                    ),
                                    _KpiCard(
                                      label: 'Active Bookings',
                                      value: '${_summary!.activeBookingsCount}',
                                    ),
                                    _KpiCard(
                                      label: 'Settled Gross',
                                      value: formatPhp(
                                        _summary!.settledGrossAmount,
                                      ),
                                    ),
                                    _KpiCard(
                                      label: 'Pending Payouts',
                                      value: formatPhp(
                                        _summary!.pendingPayoutAmount,
                                      ),
                                    ),
                                    _KpiCard(
                                      label: 'Fee Rate (Provisional)',
                                      value:
                                          '${_summary!.platformFeeRatePercent.toStringAsFixed(2)}%',
                                    ),
                                  ],
                                ),
                                if (_summary!.payoutAccounts.isNotEmpty) ...[
                                  const SizedBox(height: 14),
                                  Text(
                                    'Payout Onboarding: ${_summary!.payoutAccounts.map((a) => "${a.payoutMethod} (${a.maskedAccountNumber ?? "Masked"})").join(", ")}',
                                    style: const TextStyle(
                                      fontSize: 12.5,
                                      color: AppColors.textSecondary,
                                    ),
                                  ),
                                ],
                              ] else if (_loadError != null)
                                Text(
                                  'Live vendor backend metrics unavailable right now ($_loadError). Portal screens will retry when opened.',
                                  style: const TextStyle(
                                    fontSize: 12.5,
                                    color: AppColors.textSecondary,
                                  ),
                                ),
                              if (app != null &&
                                  app.serviceCategories.isNotEmpty) ...[
                                const SizedBox(height: 16),
                                const Text(
                                  'Approved Service Categories',
                                  style: TextStyle(
                                    fontSize: 12.5,
                                    fontWeight: FontWeight.w700,
                                    color: AppColors.textMuted,
                                  ),
                                ),
                                const SizedBox(height: 8),
                                Wrap(
                                  spacing: 8,
                                  runSpacing: 8,
                                  children: app.serviceCategories
                                      .map(
                                        (cat) => Chip(
                                          label: Text(cat),
                                          backgroundColor:
                                              AppColors.primaryLight,
                                          labelStyle: const TextStyle(
                                            fontSize: 12,
                                            fontWeight: FontWeight.w600,
                                            color: AppColors.primary,
                                          ),
                                          side: BorderSide.none,
                                          visualDensity: VisualDensity.compact,
                                        ),
                                      )
                                      .toList(),
                                ),
                              ],
                              const SizedBox(height: 18),
                              const Text(
                                'Vendor Portal Operations',
                                style: TextStyle(
                                  fontSize: 13,
                                  fontWeight: FontWeight.w700,
                                  color: AppColors.textPrimary,
                                ),
                              ),
                              const SizedBox(height: 10),
                              Wrap(
                                spacing: 10,
                                runSpacing: 10,
                                children: [
                                  ElevatedButton.icon(
                                    style: ElevatedButton.styleFrom(
                                      minimumSize: const Size(0, 44),
                                    ),
                                    onPressed: () {
                                      Navigator.of(context).push(
                                        MaterialPageRoute(
                                          builder: (_) =>
                                              const VendorServicesScreen(),
                                        ),
                                      );
                                    },
                                    icon: const Icon(
                                      Icons.design_services_outlined,
                                      size: 18,
                                    ),
                                    label: const Text('Services & Dates'),
                                  ),
                                  ElevatedButton.icon(
                                    style: ElevatedButton.styleFrom(
                                      minimumSize: const Size(0, 44),
                                    ),
                                    onPressed: () {
                                      Navigator.of(context).push(
                                        MaterialPageRoute(
                                          builder: (_) =>
                                              const VendorInquiriesScreen(),
                                        ),
                                      );
                                    },
                                    icon: const Icon(
                                      Icons.request_quote_outlined,
                                      size: 18,
                                    ),
                                    label: const Text('Inquiries & Quotes'),
                                  ),
                                  ElevatedButton.icon(
                                    style: ElevatedButton.styleFrom(
                                      minimumSize: const Size(0, 44),
                                    ),
                                    onPressed: () {
                                      Navigator.of(context).push(
                                        MaterialPageRoute(
                                          builder: (_) =>
                                              const VendorBookingsScreen(),
                                        ),
                                      );
                                    },
                                    icon: const Icon(
                                      Icons.event_available_outlined,
                                      size: 18,
                                    ),
                                    label: const Text('Vendor Bookings'),
                                  ),
                                  OutlinedButton.icon(
                                    style: OutlinedButton.styleFrom(
                                      minimumSize: const Size(0, 44),
                                    ),
                                    onPressed: () {
                                      Navigator.of(context).push(
                                        MaterialPageRoute(
                                          builder: (_) =>
                                              const VendorPayoutsScreen(),
                                        ),
                                      );
                                    },
                                    icon: const Icon(
                                      Icons.account_balance_wallet_outlined,
                                      size: 18,
                                    ),
                                    label: const Text('Payouts'),
                                  ),
                                  OutlinedButton.icon(
                                    style: OutlinedButton.styleFrom(
                                      minimumSize: const Size(0, 44),
                                    ),
                                    onPressed: () {
                                      Navigator.of(context).push(
                                        MaterialPageRoute(
                                          builder: (_) =>
                                              const TransactionsHistoryScreen(
                                                vendorMode: true,
                                              ),
                                        ),
                                      );
                                    },
                                    icon: const Icon(
                                      Icons.receipt_long_outlined,
                                      size: 18,
                                    ),
                                    label: const Text('Transactions'),
                                  ),
                                  OutlinedButton.icon(
                                    style: OutlinedButton.styleFrom(
                                      minimumSize: const Size(0, 44),
                                    ),
                                    onPressed: () {
                                      Navigator.of(context).push(
                                        MaterialPageRoute(
                                          builder: (_) =>
                                              const VendorApplicationScreen(),
                                        ),
                                      );
                                    },
                                    icon: const Icon(
                                      Icons.business_center_outlined,
                                      size: 18,
                                    ),
                                    label: const Text('Vendor Details'),
                                  ),
                                  OutlinedButton.icon(
                                    style: OutlinedButton.styleFrom(
                                      minimumSize: const Size(0, 44),
                                    ),
                                    onPressed: () {
                                      Navigator.of(context).push(
                                        MaterialPageRoute(
                                          builder: (_) =>
                                              const DashboardScreen(),
                                        ),
                                      );
                                    },
                                    icon: const Icon(
                                      Icons.storefront_outlined,
                                      size: 18,
                                    ),
                                    label: const Text('Customer View'),
                                  ),
                                  OutlinedButton.icon(
                                    style: OutlinedButton.styleFrom(
                                      minimumSize: const Size(0, 44),
                                    ),
                                    onPressed: () {
                                      Navigator.of(context).push(
                                        MaterialPageRoute(
                                          builder: (_) => const ProfileScreen(),
                                        ),
                                      );
                                    },
                                    icon: const Icon(
                                      Icons.person_outline,
                                      size: 18,
                                    ),
                                    label: const Text('Profile'),
                                  ),
                                  OutlinedButton.icon(
                                    style: OutlinedButton.styleFrom(
                                      minimumSize: const Size(0, 44),
                                    ),
                                    onPressed: () {
                                      Navigator.of(context).push(
                                        MaterialPageRoute(
                                          builder: (_) =>
                                              const SettingsScreen(),
                                        ),
                                      );
                                    },
                                    icon: const Icon(
                                      Icons.settings_outlined,
                                      size: 18,
                                    ),
                                    label: const Text('Settings'),
                                  ),
                                ],
                              ),
                            ],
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
        );
      },
    );
  }
}

class _KpiCard extends StatelessWidget {
  const _KpiCard({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 195,
      child: GlassCard(
        padding: const EdgeInsets.all(14),
        borderRadius: AppDesignTokens.radiusMd,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              label,
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: 4),
            Text(
              value,
              style: AppTheme.headingStyle(fontSize: 16),
            ),
          ],
        ),
      ),
    );
  }
}
