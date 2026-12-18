import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../marketplace/models/marketplace_models.dart';
import '../models/milestone3_models.dart';
import '../services/milestone3_api_service.dart';

/// Displays live payment, fee breakdown, and payout status ledger for
/// authenticated customers or approved vendors.
class TransactionsHistoryScreen extends StatefulWidget {
  const TransactionsHistoryScreen({
    super.key,
    this.vendorMode = false,
    this.apiService,
  });

  final bool vendorMode;
  final Milestone3ApiService? apiService;

  @override
  State<TransactionsHistoryScreen> createState() =>
      _TransactionsHistoryScreenState();
}

class _TransactionsHistoryScreenState extends State<TransactionsHistoryScreen> {
  late final Milestone3ApiService _api =
      widget.apiService ?? Milestone3ApiService.instance;

  bool _loading = true;
  String? _error;
  List<TransactionRecordModel> _transactions = const [];
  List<RefundRecordModel> _refunds = const [];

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
      final rows = widget.vendorMode
          ? await _api.listVendorTransactions()
          : await _api.listCustomerTransactions();
      List<RefundRecordModel> refunds = const [];
      if (!widget.vendorMode) {
        try {
          refunds = await _api.listMyRefunds();
        } catch (_) {
          refunds = const [];
        }
      }
      if (!mounted) return;
      setState(() {
        _transactions = rows;
        _refunds = refunds;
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
        title: Text(
          widget.vendorMode ? 'Vendor Transactions' : 'Transaction History',
        ),
        actions: [
          IconButton(
            icon: const Icon(Icons.refresh),
            tooltip: 'Refresh transactions',
            onPressed: _load,
          ),
          const AppDrawerMenuButton(),
        ],
      ),
      endDrawer: buildRoleNavigationDrawer(
        context,
        activeItemId: 'transaction_history',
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
            : _transactions.isEmpty && _refunds.isEmpty
            ? const AppEmptyState(
                icon: Icons.receipt_long_outlined,
                title: 'No Transactions Yet',
                subtitle:
                    'Booking payments, platform commission records, and payout updates will appear here.',
              )
            : RefreshIndicator(
                onRefresh: _load,
                child: ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    if (_refunds.isNotEmpty) ...[
                      const Text(
                        'Refund Requests',
                        style: TextStyle(
                          fontSize: 16,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                      const SizedBox(height: 8),
                      for (final ref in _refunds) ...[
                        Card(
                          child: Padding(
                            padding: const EdgeInsets.all(14),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Row(
                                  mainAxisAlignment:
                                      MainAxisAlignment.spaceBetween,
                                  children: [
                                    Text(
                                      ref.refundReference,
                                      style: const TextStyle(
                                        fontWeight: FontWeight.w700,
                                      ),
                                    ),
                                    Chip(
                                      label: Text(ref.status.toUpperCase()),
                                      visualDensity: VisualDensity.compact,
                                    ),
                                  ],
                                ),
                                Text(
                                  '${ref.serviceName} (${ref.bookingReference}) • ${formatPhp(ref.amount)}',
                                  style: const TextStyle(
                                    fontSize: 13,
                                    color: AppColors.textSecondary,
                                  ),
                                ),
                                const SizedBox(height: 4),
                                Text(
                                  'Reason: ${ref.reason}',
                                  style: const TextStyle(fontSize: 12.5),
                                ),
                                if (ref.decisionReason != null)
                                  Text(
                                    'Admin Decision: ${ref.decisionReason!}',
                                    style: const TextStyle(fontSize: 12.5),
                                  ),
                                if (ref.gatewayRefundReference != null)
                                  Text(
                                    'Gateway Refund Ref: ${ref.gatewayRefundReference!}',
                                    style: const TextStyle(
                                      fontSize: 12,
                                      color: AppColors.primary,
                                    ),
                                  ),
                                if (ref.failureReason != null)
                                  Text(
                                    'Note: ${ref.failureReason!}',
                                    style: const TextStyle(
                                      fontSize: 12,
                                      color: AppColors.error,
                                    ),
                                  ),
                              ],
                            ),
                          ),
                        ),
                        const SizedBox(height: 8),
                      ],
                      const SizedBox(height: 12),
                    ],
                    for (final tx in _transactions) ...[
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(16),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                mainAxisAlignment:
                                    MainAxisAlignment.spaceBetween,
                                children: [
                                  Text(
                                    tx.transactionReference,
                                    style: const TextStyle(
                                      fontSize: 14.5,
                                      fontWeight: FontWeight.w700,
                                    ),
                                  ),
                                  Chip(
                                    label: Text(tx.paymentStatus.toUpperCase()),
                                    visualDensity: VisualDensity.compact,
                                  ),
                                ],
                              ),
                              const SizedBox(height: 4),
                              Text(
                                '${tx.serviceName} (${tx.bookingReference} • ${tx.bookingType.toUpperCase()})',
                                style: const TextStyle(
                                  fontSize: 13,
                                  color: AppColors.textSecondary,
                                ),
                              ),
                              const SizedBox(height: 8),
                              Text(
                                'Gross Amount: ${formatPhp(tx.grossAmount)}',
                                style: const TextStyle(
                                  fontWeight: FontWeight.w700,
                                  color: AppColors.primary,
                                ),
                              ),
                              const SizedBox(height: 4),
                              Text(
                                'Platform Commission (${tx.platformFeeRatePercent.toStringAsFixed(2)}%): ${formatPhp(tx.platformFeeAmount)}',
                                style: const TextStyle(fontSize: 12.5),
                              ),
                              if (tx.gatewayFeeAmount != null)
                                Text(
                                  'Payment Gateway Fee (Separate): ${formatPhp(tx.gatewayFeeAmount!)}',
                                  style: const TextStyle(
                                    fontSize: 12.5,
                                    color: AppColors.textSecondary,
                                  ),
                                ),
                              if (widget.vendorMode) ...[
                                Text(
                                  'Vendor Payable: ${formatPhp(tx.vendorPayableAmount)}',
                                  style: const TextStyle(
                                    fontSize: 12.5,
                                    fontWeight: FontWeight.w700,
                                    color: AppColors.success,
                                  ),
                                ),
                                if (tx.payoutStatus != null)
                                  Text(
                                    'Payout Status: ${tx.payoutStatus!.toUpperCase()}',
                                    style: const TextStyle(fontSize: 12),
                                  ),
                              ],
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(height: 12),
                    ],
                  ],
                ),
              ),
      ),
    );
  }
}
