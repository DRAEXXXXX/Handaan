import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../../shared/widgets/liquid_glass.dart';
import '../models/super_admin_ops_models.dart';
import '../services/super_admin_ops_api_service.dart';
import '../widgets/super_admin_badge.dart';

/// Super Admin live platform operational overview (DB-derived KPIs only, zero PII).
class SuperAdminOverviewScreen extends StatefulWidget {
  const SuperAdminOverviewScreen({super.key, this.serviceOverride});

  final SuperAdminOpsApiService? serviceOverride;

  @override
  State<SuperAdminOverviewScreen> createState() =>
      _SuperAdminOverviewScreenState();
}

class _SuperAdminOverviewScreenState extends State<SuperAdminOverviewScreen> {
  late final SuperAdminOpsApiService _service =
      widget.serviceOverride ?? SuperAdminOpsApiService();

  bool _loading = true;
  String? _error;
  SuperAdminOverview? _overview;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final data = await _service.getOverview();
      if (!mounted) return;
      setState(() => _overview = data);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_error != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: AppErrorBanner(message: _error!, onRetry: _load),
        ),
      );
    }

    final o = _overview!;
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Wrap(
            alignment: WrapAlignment.spaceBetween,
            runSpacing: 8,
            spacing: 12,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Operational Overview',
                    style: AppTheme.headingStyle(fontSize: 20),
                  ),
                ],
              ),
              OutlinedButton.icon(
                onPressed: _load,
                icon: const Icon(Icons.refresh_rounded, size: 18),
                label: const Text('Refresh'),
              ),
            ],
          ),
          const SizedBox(height: 18),
          Wrap(
            spacing: 12,
            runSpacing: 12,
            children: [
              _MetricCard(
                label: 'Verified Customers',
                value: '${o.verifiedCustomers} / ${o.totalCustomers}',
                hint:
                    '${o.pendingVerificationCustomers} pending KYC · ${o.suspendedOrRestrictedCustomers} restricted',
                tone: SuperAdminBadgeTone.success,
              ),
              _MetricCard(
                label: 'Approved Vendors',
                value: '${o.activeVendors}',
                hint: '${o.pendingVendorApplications} applications awaiting review',
                tone: SuperAdminBadgeTone.info,
              ),
              _MetricCard(
                label: 'Active Services',
                value: '${o.activeServices} / ${o.totalServices}',
                hint:
                    '${o.pendingReviewServices} pending moderation · ${o.requiresRevisionServices} revision',
                tone: SuperAdminBadgeTone.info,
              ),
              _MetricCard(
                label: 'Confirmed Bookings',
                value: '${o.confirmedOrCompletedBookings} / ${o.totalBookings}',
                hint: '${o.totalInquiries} total inquiries logged',
                tone: SuperAdminBadgeTone.success,
              ),
              _MetricCard(
                label: 'Settled Gross Volume',
                value: 'PHP ${o.grossTransactionVolume.toStringAsFixed(2)}',
                hint:
                    'Commission earned: PHP ${o.totalPlatformCommission.toStringAsFixed(2)}',
                tone: SuperAdminBadgeTone.success,
              ),
              _MetricCard(
                label: 'Pending Vendor Payouts',
                value: 'PHP ${o.pendingPayoutAmount.toStringAsFixed(2)}',
                hint:
                    '${o.pendingPayoutCount} unscheduled pending · PHP ${o.paidPayoutAmount.toStringAsFixed(2)} paid',
                tone: SuperAdminBadgeTone.warning,
              ),
              _MetricCard(
                label: 'Open Support & Disputes',
                value:
                    '${o.openSupportTickets + o.openComplaints + o.openAdminSupportRequests}',
                hint:
                    '${o.openSupportTickets} tickets · ${o.openComplaints} complaints · ${o.openAdminSupportRequests} admin requests',
                tone: SuperAdminBadgeTone.neutral,
              ),
            ],
          ),
        ],
      ),
    );
  }
}

class _MetricCard extends StatelessWidget {
  const _MetricCard({
    required this.label,
    required this.value,
    required this.hint,
    required this.tone,
  });

  final String label;
  final String value;
  final String hint;
  final SuperAdminBadgeTone tone;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 280,
      child: GlassCard(
        padding: const EdgeInsets.all(16),
        child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Expanded(
                    child: Text(
                      label,
                      style: Theme.of(context).textTheme.bodySmall?.copyWith(
                        fontWeight: FontWeight.w600,
                        color: AppColors.textSecondary,
                      ),
                    ),
                  ),
                  SuperAdminBadge(label: 'Live', tone: tone),
                ],
              ),
              const SizedBox(height: 8),
              Text(
                value,
                style: AppTheme.headingStyle(
                  fontSize: 21,
                  color: AppColors.primary,
                ),
              ),
              const SizedBox(height: 6),
              Text(
                hint,
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ],
        ),
      ),
    );
  }
}
