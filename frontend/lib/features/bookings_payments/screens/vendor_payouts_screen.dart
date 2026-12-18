import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../marketplace/models/marketplace_models.dart';
import '../models/milestone3_models.dart';
import '../services/milestone3_api_service.dart';

/// Displays approved vendor payout disbursement ledger and pending balances.
class VendorPayoutsScreen extends StatefulWidget {
  const VendorPayoutsScreen({super.key, this.apiService});

  final Milestone3ApiService? apiService;

  @override
  State<VendorPayoutsScreen> createState() => _VendorPayoutsScreenState();
}

class _VendorPayoutsScreenState extends State<VendorPayoutsScreen> {
  late final Milestone3ApiService _api =
      widget.apiService ?? Milestone3ApiService.instance;

  bool _loading = true;
  String? _error;
  List<PayoutRecordModel> _payouts = const [];
  VendorPayoutSummaryModel? _summary;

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
      final rows = await _api.listVendorPayouts();
      VendorPayoutSummaryModel? summary;
      try {
        summary = await _api.getVendorPayoutSummary();
      } catch (_) {
        summary = null;
      }
      if (!mounted) return;
      setState(() {
        _payouts = rows;
        _summary = summary;
        _loading = false;
      });
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _error = err.toString();
        _loading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Vendor Payouts'),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            tooltip: 'Refresh payouts',
            onPressed: _load,
          ),
          const AppDrawerMenuButton(),
        ],
      ),
      endDrawer: buildRoleNavigationDrawer(
        context,
        activeItemId: 'vendor_payouts',
      ),
      body: SafeArea(
        child: _loading
            ? const Center(child: CircularProgressIndicator())
            : _error != null
            ? Center(
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: AppErrorBanner(
                    message: _error!,
                    onRetry: _load,
                  ),
                ),
              )
            : _payouts.isEmpty && _summary == null
            ? const AppEmptyState(
                icon: Icons.account_balance_wallet_outlined,
                title: 'No Payout Records Yet',
                subtitle:
                    'Net vendor payouts appear here after customer Xendit payments are verified and settled.',
              )
            : RefreshIndicator(
                onRefresh: _load,
                child: ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    if (_summary != null) ...[
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(16),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              const Text(
                                'Earnings & Payout Summary',
                                style: TextStyle(
                                  fontSize: 16,
                                  fontWeight: FontWeight.w800,
                                ),
                              ),
                              const SizedBox(height: 10),
                              Wrap(
                                spacing: 18,
                                runSpacing: 10,
                                children: [
                                  _SummaryMetric(
                                    label: 'Gross Earnings',
                                    value: formatPhp(
                                      _summary!.totalGrossEarnings,
                                    ),
                                  ),
                                  _SummaryMetric(
                                    label: 'Platform Commission',
                                    value: formatPhp(
                                      _summary!.totalPlatformCommission,
                                    ),
                                  ),
                                  _SummaryMetric(
                                    label: 'Net Earnings',
                                    value: formatPhp(_summary!.totalNetEarnings),
                                    highlightColor: AppColors.primary,
                                  ),
                                  _SummaryMetric(
                                    label: 'Pending Payout',
                                    value: formatPhp(
                                      _summary!.pendingPayoutAmount,
                                    ),
                                    highlightColor: AppColors.warning,
                                  ),
                                  _SummaryMetric(
                                    label: 'Completed Payouts',
                                    value: formatPhp(
                                      _summary!.completedPayoutAmount,
                                    ),
                                    highlightColor: AppColors.success,
                                  ),
                                  if (_summary!.cancelledPayoutAmount > 0)
                                    _SummaryMetric(
                                      label: 'Cancelled Payouts',
                                      value: formatPhp(
                                        _summary!.cancelledPayoutAmount,
                                      ),
                                    ),
                                ],
                              ),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(height: 12),
                    ],
                    if (_payouts.isEmpty)
                      const AppEmptyState(
                        icon: Icons.account_balance_wallet_outlined,
                        title: 'No Payout Records Yet',
                        subtitle:
                            'Net vendor payouts appear here after customer Xendit payments are verified and settled.',
                      )
                    else
                      for (final payout in _payouts) ...[
                        Card(
                          child: Padding(
                            padding: const EdgeInsets.all(14),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  children: [
                                    const Icon(
                                      Icons.payments_outlined,
                                      color: AppColors.primary,
                                      size: 20,
                                    ),
                                    const SizedBox(width: 8),
                                    Expanded(
                                      child: Text(
                                        '${payout.payoutReference} • ${formatPhp(payout.amount)}',
                                        style: const TextStyle(
                                          fontWeight: FontWeight.w700,
                                        ),
                                      ),
                                    ),
                                    Chip(
                                      label: Text(payout.status.toUpperCase()),
                                      visualDensity: VisualDensity.compact,
                                    ),
                                  ],
                                ),
                                const SizedBox(height: 6),
                                Text(
                                  '${payout.bookingReference != null ? 'Booking: ${payout.bookingReference} • ' : ''}Transaction: ${payout.transactionReference}',
                                  style: const TextStyle(
                                    fontSize: 13,
                                    color: AppColors.textSecondary,
                                  ),
                                ),
                                if (payout.gatewayPayoutReference != null)
                                  Padding(
                                    padding: const EdgeInsets.only(top: 4),
                                    child: Text(
                                      'Disbursement Ref: ${payout.gatewayPayoutReference!}',
                                      style: const TextStyle(
                                        fontSize: 12.5,
                                        color: AppColors.primary,
                                      ),
                                    ),
                                  ),
                                if (payout.disbursedAt != null)
                                  Padding(
                                    padding: const EdgeInsets.only(top: 4),
                                    child: Text(
                                      'Disbursed: ${payout.disbursedAt!}',
                                      style: const TextStyle(fontSize: 12.5),
                                    ),
                                  )
                                else if (payout.status != 'cancelled')
                                  const Padding(
                                    padding: EdgeInsets.only(top: 4),
                                    child: Text(
                                      'Pending remittance policy disbursement',
                                      style: TextStyle(
                                        fontSize: 12.5,
                                        color: AppColors.textSecondary,
                                      ),
                                    ),
                                  ),
                                if (payout.adminNotes != null)
                                  Padding(
                                    padding: const EdgeInsets.only(top: 4),
                                    child: Text(
                                      'Note: ${payout.adminNotes!}',
                                      style: const TextStyle(
                                        fontSize: 12.5,
                                        color: AppColors.textSecondary,
                                      ),
                                    ),
                                  ),
                              ],
                            ),
                          ),
                        ),
                        const SizedBox(height: 10),
                      ],
                  ],
                ),
              ),
      ),
    );
  }
}


class _SummaryMetric extends StatelessWidget {
  const _SummaryMetric({
    required this.label,
    required this.value,
    this.highlightColor,
  });

  final String label;
  final String value;
  final Color? highlightColor;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          label,
          style: const TextStyle(fontSize: 12, color: AppColors.textSecondary),
        ),
        const SizedBox(height: 2),
        Text(
          value,
          style: TextStyle(
            fontSize: 15,
            fontWeight: FontWeight.w800,
            color: highlightColor,
          ),
        ),
      ],
    );
  }
}
