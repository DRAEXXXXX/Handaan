import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../../shared/widgets/app_status_badge.dart';
import '../models/super_admin_ops_models.dart';
import '../services/super_admin_ops_api_service.dart';

/// Sanitized Super Admin Financial Transaction & Payout Monitoring console.
/// Strictly omits customer contacts/IDs, vendor TINs, bank accounts, and payout tokens (Decision 5).
class SuperAdminTransactionsScreen extends StatefulWidget {
  const SuperAdminTransactionsScreen({super.key, this.serviceOverride});

  final SuperAdminOpsApiService? serviceOverride;

  @override
  State<SuperAdminTransactionsScreen> createState() =>
      _SuperAdminTransactionsScreenState();
}

enum _SuperAdminLedgerTab { overview, transactions, payouts, refunds }

class _SuperAdminTransactionsScreenState
    extends State<SuperAdminTransactionsScreen> {
  late final SuperAdminOpsApiService _service =
      widget.serviceOverride ?? SuperAdminOpsApiService();

  _SuperAdminLedgerTab _activeTab = _SuperAdminLedgerTab.transactions;
  bool _loading = true;
  String? _error;
  DateTime? _startDate;
  DateTime? _endDate;
  SuperAdminFinancialOverview? _financialOverview;
  SuperAdminTransactionPage? _txPage;
  SuperAdminPayoutPage? _payoutPage;
  SuperAdminRefundPage? _refundPage;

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
      final results = await Future.wait([
        _service.listTransactions(),
        _service.listPayouts(),
      ]);
      SuperAdminFinancialOverview? financialOverview;
      try {
        financialOverview = await _service.getFinancialOverview(
          startDate: _startDate,
          endDate: _endDate,
        );
      } catch (_) {
        financialOverview = null;
      }
      SuperAdminRefundPage? refundPage;
      try {
        refundPage = await _service.listRefunds();
      } catch (_) {
        refundPage = const SuperAdminRefundPage(
          items: [],
          total: 0,
          page: 1,
          pageSize: 20,
          pendingCount: 0,
        );
      }
      if (!mounted) return;
      setState(() {
        _financialOverview = financialOverview;
        _txPage = results[0] as SuperAdminTransactionPage;
        _payoutPage = results[1] as SuperAdminPayoutPage;
        _refundPage = refundPage;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _openManualPayoutDialog(SuperAdminPayoutItem payout) async {
    await showDialog<void>(
      context: context,
      builder: (dialogContext) => _ManualPayoutDialog(
        payout: payout,
        onSubmit: ({
          required String payoutReference,
          required DateTime disbursedAt,
          required String adminNotes,
          required bool confirmed,
        }) => _service.completeManualPayout(
          payout.id,
          payoutReference: payoutReference,
          disbursedAt: disbursedAt,
          adminNotes: adminNotes,
          confirmed: confirmed,
        ),
        onSuccess: (updated) async {
          if (!mounted) return;
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text(
                'Payout ${updated.payoutReference} recorded as ${updated.status.toUpperCase()}.',
              ),
            ),
          );
          await _load();
        },
      ),
    );
  }

  Future<void> _openRefundDecisionDialog(
    SuperAdminRefundItem refund, {
    required bool approve,
  }) async {
    await showDialog<void>(
      context: context,
      builder: (dialogContext) => _RefundDecisionDialog(
        refund: refund,
        approve: approve,
        onSubmit: (reason) => _service.decideRefund(
          refund.id,
          approve: approve,
          decisionReason: reason,
        ),
        onSuccess: (updated) async {
          if (!mounted) return;
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(
              content: Text(
                'Refund ${updated.refundReference}: ${updated.status.toUpperCase()}',
              ),
            ),
          );
          await _load();
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Container(
          width: double.infinity,
          color: AppColors.surface,
          padding: const EdgeInsets.fromLTRB(20, 14, 20, 12),
          child: Wrap(
            alignment: WrapAlignment.spaceBetween,
            runSpacing: 10,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              SegmentedButton<_SuperAdminLedgerTab>(
                segments: [
                  const ButtonSegment<_SuperAdminLedgerTab>(
                    value: _SuperAdminLedgerTab.overview,
                    label: Text('Overview'),
                    icon: Icon(Icons.analytics_outlined),
                  ),
                  const ButtonSegment<_SuperAdminLedgerTab>(
                    value: _SuperAdminLedgerTab.transactions,
                    label: Text('Transactions'),
                    icon: Icon(Icons.receipt_long_outlined),
                  ),
                  const ButtonSegment<_SuperAdminLedgerTab>(
                    value: _SuperAdminLedgerTab.payouts,
                    label: Text('Vendor Payouts'),
                    icon: Icon(Icons.payments_outlined),
                  ),
                  ButtonSegment<_SuperAdminLedgerTab>(
                    value: _SuperAdminLedgerTab.refunds,
                    label: Text(
                      (_refundPage?.pendingCount ?? 0) > 0
                          ? 'Refunds (${_refundPage!.pendingCount})'
                          : 'Refunds',
                    ),
                    icon: const Icon(Icons.assignment_return_outlined),
                  ),
                ],
                selected: {_activeTab},
                onSelectionChanged: (sel) {
                  setState(() => _activeTab = sel.first);
                },
              ),
              OutlinedButton.icon(
                onPressed: _loading ? null : _load,
                icon: const Icon(Icons.refresh_rounded, size: 18),
                label: const Text('Refresh'),
              ),
            ],
          ),
        ),
        const Divider(height: 1),
        Expanded(
          child: _loading
              ? const Center(child: CircularProgressIndicator())
              : _error != null
              ? Center(
                  child: Padding(
                    padding: const EdgeInsets.all(20),
                    child: AppErrorBanner(message: _error!, onRetry: _load),
                  ),
                )
              : _activeTab == _SuperAdminLedgerTab.overview
              ? _FinancialOverviewView(
                  overview: _financialOverview,
                  startDate: _startDate,
                  endDate: _endDate,
                  onPickStartDate: () async {
                    final picked = await showDatePicker(
                      context: context,
                      initialDate: _startDate ?? DateTime.now(),
                      firstDate: DateTime(2024),
                      lastDate: DateTime(2030),
                    );
                    if (picked != null) {
                      setState(() => _startDate = picked);
                      await _load();
                    }
                  },
                  onPickEndDate: () async {
                    final picked = await showDatePicker(
                      context: context,
                      initialDate: _endDate ?? DateTime.now(),
                      firstDate: DateTime(2024),
                      lastDate: DateTime(2030),
                    );
                    if (picked != null) {
                      setState(() => _endDate = picked);
                      await _load();
                    }
                  },
                  onClearDates: () async {
                    setState(() {
                      _startDate = null;
                      _endDate = null;
                    });
                    await _load();
                  },
                  onNavigateTab: (tab) => setState(() => _activeTab = tab),
                  onRefresh: _load,
                )
              : _activeTab == _SuperAdminLedgerTab.payouts
              ? _PayoutsView(
                  page: _payoutPage!,
                  onRefresh: _load,
                  onCompleteManual: _openManualPayoutDialog,
                )
              : _activeTab == _SuperAdminLedgerTab.refunds
              ? _RefundsView(
                  page: _refundPage!,
                  onRefresh: _load,
                  onDecide: _openRefundDecisionDialog,
                )
              : _TransactionsView(page: _txPage!, onRefresh: _load),
        ),
      ],
    );
  }
}

class _TransactionsView extends StatelessWidget {
  const _TransactionsView({required this.page, required this.onRefresh});

  final SuperAdminTransactionPage page;
  final Future<void> Function() onRefresh;

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: onRefresh,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Wrap(
                spacing: 24,
                runSpacing: 8,
                children: [
                  Text(
                    'Settled Gross: PHP ${page.totalSettledGross.toStringAsFixed(2)}',
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                  Text(
                    'Platform Commission: PHP ${page.totalPlatformCommission.toStringAsFixed(2)}',
                    style: const TextStyle(
                      fontWeight: FontWeight.w700,
                      color: AppColors.primary,
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          if (page.items.isEmpty)
            const AppEmptyState(
              icon: Icons.receipt_long_outlined,
              title: 'No Transactions Recorded',
              subtitle: 'Financial booking ledger entries will appear here.',
            )
          else
            ...page.items.map(
              (tx) => Card(
                margin: const EdgeInsets.only(bottom: 10),
                child: ListTile(
                  contentPadding: const EdgeInsets.all(14),
                  title: Row(
                    children: [
                      Expanded(
                        child: Text(
                          '${tx.transactionReference} · ${tx.vendorBusinessName}',
                          style: const TextStyle(fontWeight: FontWeight.w700),
                        ),
                      ),
                      AppStatusBadge.fromStatus(tx.paymentStatus),
                    ],
                  ),
                  subtitle: Padding(
                    padding: const EdgeInsets.only(top: 6),
                    child: Text(
                      'Booking ${tx.bookingReference} (${tx.bookingType}) · Customer: ${tx.customerDisplayName}\n'
                      'Gross: ${tx.currency} ${tx.grossAmount.toStringAsFixed(2)} · '
                      'Fee (${tx.commissionRatePercent.toStringAsFixed(2)}%): ${tx.platformFeeAmount.toStringAsFixed(2)} · '
                      'Payable: ${tx.vendorPayableAmount.toStringAsFixed(2)}',
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class _PayoutsView extends StatefulWidget {
  const _PayoutsView({
    required this.page,
    required this.onRefresh,
    required this.onCompleteManual,
  });

  final SuperAdminPayoutPage page;
  final Future<void> Function() onRefresh;
  final Future<void> Function(SuperAdminPayoutItem payout) onCompleteManual;

  @override
  State<_PayoutsView> createState() => _PayoutsViewState();
}

class _PayoutsViewState extends State<_PayoutsView> {
  String _statusFilter = 'all';

  @override
  Widget build(BuildContext context) {
    final filtered = _statusFilter == 'all'
        ? widget.page.items
        : widget.page.items
              .where((p) => p.status.toLowerCase() == _statusFilter)
              .toList();

    return RefreshIndicator(
      onRefresh: widget.onRefresh,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Wrap(
                spacing: 24,
                runSpacing: 8,
                children: [
                  Text(
                    'Pending Payouts: PHP ${widget.page.totalPendingAmount.toStringAsFixed(2)}',
                    style: const TextStyle(
                      fontWeight: FontWeight.w700,
                      color: AppColors.warning,
                    ),
                  ),
                  Text(
                    'Paid Disbursements: PHP ${widget.page.totalPaidAmount.toStringAsFixed(2)}',
                    style: const TextStyle(
                      fontWeight: FontWeight.w700,
                      color: AppColors.primary,
                    ),
                  ),
                  if (widget.page.totalCancelledAmount > 0)
                    Text(
                      'Cancelled: PHP ${widget.page.totalCancelledAmount.toStringAsFixed(2)}',
                      style: const TextStyle(fontWeight: FontWeight.w600),
                    ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 10),
          Wrap(
            spacing: 8,
            runSpacing: 6,
            children: [
              for (final status in const ['all', 'pending', 'paid', 'cancelled'])
                ChoiceChip(
                  label: Text(status.toUpperCase()),
                  selected: _statusFilter == status,
                  onSelected: (_) => setState(() => _statusFilter = status),
                ),
            ],
          ),
          const SizedBox(height: 12),
          if (filtered.isEmpty)
            const AppEmptyState(
              icon: Icons.payments_outlined,
              title: 'No Payout Records',
              subtitle:
                  'Vendor payout records generated upon settled bookings will appear here.',
            )
          else
            ...filtered.map(
              (p) => Card(
                margin: const EdgeInsets.only(bottom: 10),
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Text(
                              '${p.payoutReference} · ${p.vendorBusinessName}',
                              style: const TextStyle(fontWeight: FontWeight.w700),
                            ),
                          ),
                          AppStatusBadge.fromStatus(p.status),
                        ],
                      ),
                      const SizedBox(height: 6),
                      Text(
                        'Booking ${p.bookingReference} · Channel: ${p.payoutMethodLabel}',
                      ),
                      const SizedBox(height: 4),
                      Text(
                        'Gross: ${p.currency} ${p.grossAmount.toStringAsFixed(2)} · '
                        'Commission: ${p.currency} ${p.platformFeeAmount.toStringAsFixed(2)} · '
                        'Net Payable: ${p.currency} ${p.amount.toStringAsFixed(2)}',
                        style: const TextStyle(
                          fontWeight: FontWeight.w700,
                          color: AppColors.primary,
                        ),
                      ),
                      if (p.gatewayPayoutReference != null)
                        Padding(
                          padding: const EdgeInsets.only(top: 4),
                          child: Text(
                            'Disbursement Ref: ${p.gatewayPayoutReference!}',
                          ),
                        ),
                      if (p.adminNotes != null)
                        Padding(
                          padding: const EdgeInsets.only(top: 4),
                          child: Text('Admin Note: ${p.adminNotes!}'),
                        ),
                      if (p.status == 'pending' || p.status == 'scheduled') ...[
                        const SizedBox(height: 10),
                        ElevatedButton.icon(
                          onPressed: () => widget.onCompleteManual(p),
                          icon: const Icon(Icons.task_alt_outlined, size: 18),
                          label: const Text('Record Manual Payout'),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class _RefundsView extends StatelessWidget {
  const _RefundsView({
    required this.page,
    required this.onRefresh,
    required this.onDecide,
  });

  final SuperAdminRefundPage page;
  final Future<void> Function() onRefresh;
  final Future<void> Function(
    SuperAdminRefundItem refund, {
    required bool approve,
  })
  onDecide;

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: onRefresh,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Wrap(
                spacing: 24,
                runSpacing: 8,
                children: [
                  Text(
                    'Total Requests: ${page.total}',
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                  Text(
                    'Pending Review: ${page.pendingCount}',
                    style: const TextStyle(
                      fontWeight: FontWeight.w700,
                      color: AppColors.primary,
                    ),
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          if (page.items.isEmpty)
            const AppEmptyState(
              icon: Icons.assignment_return_outlined,
              title: 'No Refund Requests',
              subtitle:
                  'Customer cancellation and refund requests will appear here for review.',
            )
          else
            ...page.items.map(
              (r) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Card(
                  child: Padding(
                    padding: const EdgeInsets.all(14),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          children: [
                            Expanded(
                              child: Text(
                                '${r.refundReference} · ${r.bookingReference}',
                                style: const TextStyle(
                                  fontWeight: FontWeight.w700,
                                ),
                              ),
                            ),
                            AppStatusBadge.fromStatus(r.status),
                          ],
                        ),
                        const SizedBox(height: 6),
                        Text(
                          '${r.customerDisplayName} → ${r.vendorBusinessName}'
                          '${r.serviceTitle != null ? ' (${r.serviceTitle})' : ''}',
                          style: const TextStyle(fontSize: 13),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          'Amount: ${r.currency} ${r.amount.toStringAsFixed(2)} · '
                          'Payment: ${r.paymentReference}',
                          style: const TextStyle(
                            fontWeight: FontWeight.w700,
                            color: AppColors.primary,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text('Customer Reason: ${r.reason}'),
                        if (r.decisionReason != null)
                          Padding(
                            padding: const EdgeInsets.only(top: 4),
                            child: Text('Decision Reason: ${r.decisionReason!}'),
                          ),
                        if (r.gatewayRefundReference != null)
                          Padding(
                            padding: const EdgeInsets.only(top: 4),
                            child: Text(
                              'Gateway Refund Ref: ${r.gatewayRefundReference!}',
                              style: const TextStyle(color: AppColors.primary),
                            ),
                          ),
                        if (r.payoutStatus != null)
                          Padding(
                            padding: const EdgeInsets.only(top: 4),
                            child: Text(
                              'Payout Status: ${r.payoutStatus!.toUpperCase()}',
                              style: const TextStyle(
                                fontSize: 12.5,
                                color: AppColors.textSecondary,
                              ),
                            ),
                          ),
                        if (r.failureReason != null)
                          Padding(
                            padding: const EdgeInsets.only(top: 4),
                            child: Text(
                              'Note / Failure: ${r.failureReason!}',
                              style: const TextStyle(color: AppColors.error),
                            ),
                          ),
                        if (r.status == 'requested') ...[
                          const SizedBox(height: 10),
                          Wrap(
                            spacing: 8,
                            runSpacing: 8,
                            children: [
                              ElevatedButton.icon(
                                onPressed: () =>
                                    onDecide(r, approve: true),
                                icon: const Icon(
                                  Icons.check_circle_outline,
                                  size: 18,
                                ),
                                label: const Text('Approve & Refund'),
                              ),
                              OutlinedButton.icon(
                                onPressed: () =>
                                    onDecide(r, approve: false),
                                icon: const Icon(
                                  Icons.cancel_outlined,
                                  size: 18,
                                ),
                                label: const Text('Reject'),
                              ),
                            ],
                          ),
                        ],
                      ],
                    ),
                  ),
                ),
              ),
            ),
        ],
      ),
    );
  }
}


class _RefundDecisionDialog extends StatefulWidget {
  const _RefundDecisionDialog({
    required this.refund,
    required this.approve,
    required this.onSubmit,
    required this.onSuccess,
  });

  final SuperAdminRefundItem refund;
  final bool approve;
  final Future<SuperAdminRefundItem> Function(String reason) onSubmit;
  final Future<void> Function(SuperAdminRefundItem updated) onSuccess;

  @override
  State<_RefundDecisionDialog> createState() => _RefundDecisionDialogState();
}

class _RefundDecisionDialogState extends State<_RefundDecisionDialog> {
  final TextEditingController _controller = TextEditingController();
  String? _dialogError;
  bool _busy = false;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text(
        widget.approve
            ? 'Approve Refund • ${widget.refund.refundReference}'
            : 'Reject Refund • ${widget.refund.refundReference}',
      ),
      content: SizedBox(
        width: 420,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              '${widget.refund.bookingReference} • PHP ${widget.refund.amount.toStringAsFixed(2)}',
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
            const SizedBox(height: 4),
            Text(
              'Customer reason: ${widget.refund.reason}',
              style: const TextStyle(fontSize: 12.5),
            ),
            const SizedBox(height: 12),
            TextField(
              controller: _controller,
              maxLines: 3,
              decoration: const InputDecoration(
                labelText: 'Decision Reason (Required)',
                hintText: 'Enter administrative justification (min 5 chars)',
                border: OutlineInputBorder(),
              ),
            ),
            if (_dialogError != null) ...[
              const SizedBox(height: 10),
              Text(
                _dialogError!,
                style: const TextStyle(color: AppColors.error, fontSize: 12.5),
              ),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _busy ? null : () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _busy
              ? null
              : () async {
                  final reason = _controller.text.trim();
                  if (reason.length < 5) {
                    setState(() {
                      _dialogError =
                          'Decision reason must be at least 5 characters.';
                    });
                    return;
                  }
                  setState(() {
                    _busy = true;
                    _dialogError = null;
                  });
                  try {
                    final updated = await widget.onSubmit(reason);
                    if (!context.mounted) return;
                    Navigator.of(context).pop();
                    await widget.onSuccess(updated);
                  } catch (err) {
                    if (!mounted) return;
                    setState(() {
                      _dialogError = err.toString();
                      _busy = false;
                    });
                  }
                },
          child: Text(
            _busy
                ? 'Processing...'
                : (widget.approve
                      ? 'Confirm Approve & Refund'
                      : 'Confirm Reject'),
          ),
        ),
      ],
    );
  }
}


class _ManualPayoutDialog extends StatefulWidget {
  const _ManualPayoutDialog({
    required this.payout,
    required this.onSubmit,
    required this.onSuccess,
  });

  final SuperAdminPayoutItem payout;
  final Future<SuperAdminPayoutItem> Function({
    required String payoutReference,
    required DateTime disbursedAt,
    required String adminNotes,
    required bool confirmed,
  })
  onSubmit;
  final Future<void> Function(SuperAdminPayoutItem updated) onSuccess;

  @override
  State<_ManualPayoutDialog> createState() => _ManualPayoutDialogState();
}

class _ManualPayoutDialogState extends State<_ManualPayoutDialog> {
  final TextEditingController _refController = TextEditingController();
  final TextEditingController _notesController = TextEditingController();
  DateTime _disbursedAt = DateTime.now();
  bool _confirmed = false;
  bool _busy = false;
  String? _dialogError;

  @override
  void dispose() {
    _refController.dispose();
    _notesController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final p = widget.payout;
    return AlertDialog(
      title: Text('Record Manual Payout • ${p.payoutReference}'),
      content: SizedBox(
        width: 440,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                '${p.vendorBusinessName} • ${p.currency} ${p.amount.toStringAsFixed(2)}',
                style: const TextStyle(fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: 4),
              const Text(
                'Records an externally completed bank/e-wallet disbursement. Handaan does not initiate automated bank transfers.',
                style: TextStyle(fontSize: 12.5, color: AppColors.textSecondary),
              ),
              const SizedBox(height: 12),
              TextField(
                controller: _refController,
                decoration: const InputDecoration(
                  labelText: 'External Payout / Transfer Reference',
                  hintText: 'e.g. GCASH-20261214-001',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 10),
              Row(
                children: [
                  Expanded(
                    child: Text(
                      'Disbursement Date: ${_disbursedAt.toLocal().toIso8601String().split('T').first}',
                      style: const TextStyle(fontSize: 13),
                    ),
                  ),
                  TextButton.icon(
                    onPressed: _busy
                        ? null
                        : () async {
                            final picked = await showDatePicker(
                              context: context,
                              initialDate: _disbursedAt,
                              firstDate: DateTime(2024),
                              lastDate: DateTime(2030),
                            );
                            if (picked != null && mounted) {
                              setState(() => _disbursedAt = picked);
                            }
                          },
                    icon: const Icon(Icons.calendar_today, size: 16),
                    label: const Text('Change Date'),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              TextField(
                controller: _notesController,
                maxLines: 3,
                decoration: const InputDecoration(
                  labelText: 'Administrative Note (Required)',
                  hintText: 'Describe verification of external transfer receipt',
                  border: OutlineInputBorder(),
                ),
              ),
              const SizedBox(height: 10),
              CheckboxListTile(
                value: _confirmed,
                onChanged: _busy
                    ? null
                    : (v) => setState(() => _confirmed = v ?? false),
                controlAffinity: ListTileControlAffinity.leading,
                contentPadding: EdgeInsets.zero,
                title: const Text(
                  'I confirm this payout was manually disbursed outside Handaan.',
                  style: TextStyle(fontSize: 13),
                ),
              ),
              if (_dialogError != null) ...[
                const SizedBox(height: 8),
                Text(
                  _dialogError!,
                  style: const TextStyle(color: AppColors.error, fontSize: 12.5),
                ),
              ],
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _busy ? null : () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _busy
              ? null
              : () async {
                  final ref = _refController.text.trim();
                  final notes = _notesController.text.trim();
                  if (ref.length < 3) {
                    setState(() {
                      _dialogError =
                          'Please enter a payout reference (at least 3 characters).';
                    });
                    return;
                  }
                  if (notes.length < 5) {
                    setState(() {
                      _dialogError =
                          'Please enter an administrative note (at least 5 characters).';
                    });
                    return;
                  }
                  if (!_confirmed) {
                    setState(() {
                      _dialogError =
                          'Please confirm the manual disbursement before submitting.';
                    });
                    return;
                  }
                  setState(() {
                    _busy = true;
                    _dialogError = null;
                  });
                  try {
                    final updated = await widget.onSubmit(
                      payoutReference: ref,
                      disbursedAt: _disbursedAt,
                      adminNotes: notes,
                      confirmed: _confirmed,
                    );
                    if (!context.mounted) return;
                    Navigator.of(context).pop();
                    await widget.onSuccess(updated);
                  } catch (err) {
                    if (!mounted) return;
                    setState(() {
                      _dialogError = err.toString();
                      _busy = false;
                    });
                  }
                },
          child: Text(_busy ? 'Recording...' : 'Confirm Manual Payout'),
        ),
      ],
    );
  }
}


class _FinancialOverviewView extends StatefulWidget {
  const _FinancialOverviewView({
    required this.overview,
    required this.startDate,
    required this.endDate,
    required this.onPickStartDate,
    required this.onPickEndDate,
    required this.onClearDates,
    required this.onNavigateTab,
    required this.onRefresh,
  });

  final SuperAdminFinancialOverview? overview;
  final DateTime? startDate;
  final DateTime? endDate;
  final Future<void> Function() onPickStartDate;
  final Future<void> Function() onPickEndDate;
  final Future<void> Function() onClearDates;
  final void Function(_SuperAdminLedgerTab tab) onNavigateTab;
  final Future<void> Function() onRefresh;

  @override
  State<_FinancialOverviewView> createState() => _FinancialOverviewViewState();
}

class _FinancialOverviewViewState extends State<_FinancialOverviewView> {
  bool _showMonthly = false;

  @override
  Widget build(BuildContext context) {
    final o = widget.overview;
    if (o == null) {
      return const AppEmptyState(
        icon: Icons.analytics_outlined,
        title: 'Financial Overview Unavailable',
        subtitle:
            'Financial summaries could not be loaded. Pull or tap refresh to retry.',
      );
    }

    final rows = _showMonthly ? o.monthlySummaries : o.dailySummaries;

    return RefreshIndicator(
      onRefresh: widget.onRefresh,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Wrap(
                spacing: 10,
                runSpacing: 8,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  const Text(
                    'Date Filter:',
                    style: TextStyle(fontWeight: FontWeight.w700),
                  ),
                  OutlinedButton.icon(
                    onPressed: widget.onPickStartDate,
                    icon: const Icon(Icons.calendar_today, size: 16),
                    label: Text(
                      widget.startDate != null
                          ? 'From ${widget.startDate!.toIso8601String().split('T').first}'
                          : 'Start Date',
                    ),
                  ),
                  OutlinedButton.icon(
                    onPressed: widget.onPickEndDate,
                    icon: const Icon(Icons.calendar_today, size: 16),
                    label: Text(
                      widget.endDate != null
                          ? 'To ${widget.endDate!.toIso8601String().split('T').first}'
                          : 'End Date',
                    ),
                  ),
                  if (widget.startDate != null || widget.endDate != null)
                    TextButton(
                      onPressed: widget.onClearDates,
                      child: const Text('Clear Dates'),
                    ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          Wrap(
            spacing: 12,
            runSpacing: 12,
            children: [
              _OverviewKpiCard(
                label: 'Gross Payment Volume',
                value: '${o.currency} ${o.totalGrossPaymentVolume.toStringAsFixed(2)}',
                subtitle: '${o.successfulPaymentCount} settled payment(s)',
                color: AppColors.primary,
              ),
              _OverviewKpiCard(
                label: 'Platform Commissions',
                value:
                    '${o.currency} ${o.totalPlatformCommissionsEarned.toStringAsFixed(2)}',
                subtitle: 'Historical PlatformFee totals',
                color: AppColors.success,
              ),
              _OverviewKpiCard(
                label: 'Net Vendor Earnings',
                value: '${o.currency} ${o.totalNetVendorEarnings.toStringAsFixed(2)}',
                subtitle:
                    'Gateway Fees (Separate): ${o.currency} ${o.totalGatewayFeesRecorded.toStringAsFixed(2)}',
              ),
            ],
          ),
          const SizedBox(height: 12),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Payments, Refunds & Payouts Breakdown',
                    style: TextStyle(fontSize: 15, fontWeight: FontWeight.w800),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    'Successful Payments: ${o.currency} ${o.totalSuccessfulPayments.toStringAsFixed(2)} (${o.successfulPaymentCount}) · '
                    'Pending Payments: ${o.currency} ${o.totalPendingPayments.toStringAsFixed(2)} (${o.pendingPaymentCount})',
                  ),
                  const SizedBox(height: 4),
                  Text(
                    'Completed Refunds: ${o.currency} ${o.totalCompletedRefunds.toStringAsFixed(2)} (${o.completedRefundCount}) · '
                    'Pending Refunds: ${o.currency} ${o.totalPendingRefunds.toStringAsFixed(2)} (${o.pendingRefundCount})',
                  ),
                  const SizedBox(height: 4),
                  Text(
                    'Pending Payouts: ${o.currency} ${o.totalPendingPayouts.toStringAsFixed(2)} (${o.pendingPayoutCount}) · '
                    'Completed Payouts: ${o.currency} ${o.totalCompletedPayouts.toStringAsFixed(2)} (${o.completedPayoutCount}) · '
                    'Cancelled Payouts: ${o.currency} ${o.totalCancelledPayouts.toStringAsFixed(2)} (${o.cancelledPayoutCount})',
                  ),
                  const SizedBox(height: 10),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      OutlinedButton(
                        onPressed: () =>
                            widget.onNavigateTab(_SuperAdminLedgerTab.transactions),
                        child: const Text('View Transactions'),
                      ),
                      OutlinedButton(
                        onPressed: () =>
                            widget.onNavigateTab(_SuperAdminLedgerTab.refunds),
                        child: const Text('View Refunds'),
                      ),
                      OutlinedButton(
                        onPressed: () =>
                            widget.onNavigateTab(_SuperAdminLedgerTab.payouts),
                        child: const Text('View Payouts'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          const SizedBox(height: 12),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Wrap(
                    alignment: WrapAlignment.spaceBetween,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    spacing: 12,
                    runSpacing: 8,
                    children: [
                      const Text(
                        'Financial Period Reports',
                        style: TextStyle(
                          fontSize: 15,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                      SegmentedButton<bool>(
                        segments: const [
                          ButtonSegment<bool>(
                            value: false,
                            label: Text('Daily'),
                          ),
                          ButtonSegment<bool>(
                            value: true,
                            label: Text('Monthly'),
                          ),
                        ],
                        selected: {_showMonthly},
                        onSelectionChanged: (sel) =>
                            setState(() => _showMonthly = sel.first),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  if (rows.isEmpty)
                    const Text(
                      'No settled transactions, refunds, or payouts match the selected period.',
                      style: TextStyle(color: AppColors.textSecondary),
                    )
                  else
                    for (final row in rows) ...[
                      ListTile(
                        contentPadding: EdgeInsets.zero,
                        title: Text(
                          '${row.periodKey} • ${row.transactionCount} settled tx',
                          style: const TextStyle(fontWeight: FontWeight.w700),
                        ),
                        subtitle: Text(
                          'Gross: ${o.currency} ${row.grossPaymentVolume.toStringAsFixed(2)} · '
                          'Commission: ${o.currency} ${row.platformCommissionsEarned.toStringAsFixed(2)} · '
                          'Net Vendor: ${o.currency} ${row.netVendorEarnings.toStringAsFixed(2)}\n'
                          'Refunded: ${o.currency} ${row.refundedAmount.toStringAsFixed(2)} · '
                          'Payouts Paid: ${o.currency} ${row.completedPayoutAmount.toStringAsFixed(2)}',
                        ),
                        isThreeLine: true,
                      ),
                      const Divider(height: 1),
                    ],
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _OverviewKpiCard extends StatelessWidget {
  const _OverviewKpiCard({
    required this.label,
    required this.value,
    required this.subtitle,
    this.color,
  });

  final String label;
  final String value;
  final String subtitle;
  final Color? color;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 240,
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                label,
                style: const TextStyle(
                  fontSize: 12.5,
                  color: AppColors.textSecondary,
                ),
              ),
              const SizedBox(height: 4),
              Text(
                value,
                style: TextStyle(
                  fontSize: 17,
                  fontWeight: FontWeight.w800,
                  color: color,
                ),
              ),
              const SizedBox(height: 4),
              Text(
                subtitle,
                style: const TextStyle(
                  fontSize: 12,
                  color: AppColors.textSecondary,
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
