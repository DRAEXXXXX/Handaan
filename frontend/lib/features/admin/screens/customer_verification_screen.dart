import 'package:flutter/material.dart';

import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../models/admin_model.dart';
import '../services/verification_review_service.dart';
import '../widgets/admin_app_bar.dart';
import '../widgets/admin_application_card.dart';
import '../widgets/admin_navigation_drawer.dart';
import '../widgets/admin_review_widgets.dart';
import '../widgets/admin_status_badge.dart';

/// System Admin & Super Admin customer KYC verification review screen.
class CustomerVerificationScreen extends StatefulWidget {
  const CustomerVerificationScreen({
    super.key,
    this.serviceOverride,
    this.adminOverride,
  });

  final VerificationReviewService? serviceOverride;
  final AdminAccount? adminOverride;

  @override
  State<CustomerVerificationScreen> createState() =>
      _CustomerVerificationScreenState();
}

class _CustomerVerificationScreenState
    extends State<CustomerVerificationScreen> {
  late final VerificationReviewService _service =
      widget.serviceOverride ?? VerificationReviewService();

  static const _statusFilters = [
    ('submitted', 'Submitted'),
    ('under_review', 'Under Review'),
    ('requires_additional_information', 'Needs Info'),
    ('approved', 'Approved'),
    ('rejected', 'Rejected'),
  ];

  String _selectedStatus = 'submitted';
  bool _loading = true;
  String? _error;
  List<VerificationQueueItem> _items = [];

  @override
  void initState() {
    super.initState();
    _loadQueue();
  }

  Future<void> _loadQueue() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final list = await _service.getVerificationQueue(status: _selectedStatus);
      if (!mounted) return;
      setState(() => _items = list);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = formatAdminActionError(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _openDetails(VerificationQueueItem item) async {
    showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (_) => const Center(child: CircularProgressIndicator()),
    );

    late final VerificationReviewDetails details;
    try {
      details = await _service.getVerificationDetails(item.lookupId);
    } catch (e) {
      if (mounted) {
        Navigator.of(context, rootNavigator: true).pop();
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(formatAdminActionError(e))),
        );
      }
      return;
    }

    if (!mounted) return;
    Navigator.of(context, rootNavigator: true).pop();

    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: AppColors.surface,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      builder: (sheetContext) => _VerificationDetailsSheet(
        details: details,
        onDecision: (action, reason) async {
          await _service.reviewCustomerVerification(
            targetUid: details.lookupId,
            action: action,
            reason: reason,
          );
          if (sheetContext.mounted) Navigator.of(sheetContext).pop();
          if (mounted) {
            ScaffoldMessenger.of(context).showSnackBar(
              const SnackBar(content: Text('Verification decision recorded.')),
            );
            _loadQueue();
          }
        },
      ),
    );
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
            title: 'Customer Verifications',
            activeItemId: 'admin_verifications',
          );
        }

        return Scaffold(
          appBar: AdminAppBar(
            title: 'Customer Verifications',
            role: admin?.role,
            actions: [
              IconButton(
                onPressed: _loading ? null : _loadQueue,
                icon: const Icon(Icons.refresh_rounded),
                tooltip: 'Refresh',
              ),
            ],
          ),
          endDrawer: AdminNavigationDrawer(
            admin: admin,
            currentRoute: 'verifications',
          ),
          body: Column(
            children: [
              SizedBox(
                height: 52,
                child: ListView.separated(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 16,
                    vertical: 8,
                  ),
                  scrollDirection: Axis.horizontal,
                  itemCount: _statusFilters.length,
                  separatorBuilder: (_, _) => const SizedBox(width: 8),
                  itemBuilder: (context, index) {
                    final (value, label) = _statusFilters[index];
                    final selected = value == _selectedStatus;
                    return ChoiceChip(
                      label: Text(label),
                      selected: selected,
                      selectedColor: AppColors.primaryLight,
                      onSelected: _loading
                          ? null
                          : (_) {
                              setState(() => _selectedStatus = value);
                              _loadQueue();
                            },
                    );
                  },
                ),
              ),
              const Divider(),
              Expanded(
                child: _loading
                    ? const Center(child: CircularProgressIndicator())
                    : RefreshIndicator(
                        onRefresh: _loadQueue,
                        child: _error != null
                            ? ListView(
                                physics: const AlwaysScrollableScrollPhysics(),
                                padding: const EdgeInsets.all(20),
                                children: [
                                  AppErrorBanner(
                                    message: _error!,
                                    onRetry: _loadQueue,
                                  ),
                                ],
                              )
                            : _items.isEmpty
                            ? ListView(
                                physics: const AlwaysScrollableScrollPhysics(),
                                children: const [
                                  SizedBox(height: 64),
                                  AppEmptyState(
                                    icon: Icons.verified_user_outlined,
                                    title: 'No Submissions Found',
                                    subtitle:
                                        'No customer verification submissions match the selected status filter.',
                                  ),
                                ],
                              )
                            : ListView.separated(
                                physics:
                                    const AlwaysScrollableScrollPhysics(),
                                padding: const EdgeInsets.all(16),
                                itemCount: _items.length,
                                separatorBuilder: (_, _) =>
                                    const SizedBox(height: 12),
                                itemBuilder: (context, index) {
                                  final item = _items[index];
                                  return AdminApplicationCard(
                                    title: item.customerName,
                                    subtitle: item.email.isNotEmpty
                                        ? item.email
                                        : 'User ID: ${item.uid}',
                                    status: item.verificationStatus,
                                    submittedAt: item.submittedAt,
                                    onTap: () => _openDetails(item),
                                  );
                                },
                              ),
                      ),
              ),
            ],
          ),
        );
      },
    );
  }
}

class _VerificationDetailsSheet extends StatefulWidget {
  const _VerificationDetailsSheet({
    required this.details,
    required this.onDecision,
  });

  final VerificationReviewDetails details;
  final Future<void> Function(VerificationReviewAction action, String? reason)
  onDecision;

  @override
  State<_VerificationDetailsSheet> createState() =>
      _VerificationDetailsSheetState();
}

class _VerificationDetailsSheetState extends State<_VerificationDetailsSheet> {
  bool _submitting = false;
  String? _decisionError;

  Future<void> _executeDecision(
    VerificationReviewAction action,
    String? reason,
  ) async {
    if (_submitting) return;
    setState(() {
      _submitting = true;
      _decisionError = null;
    });
    try {
      await widget.onDecision(action, reason);
    } catch (e) {
      if (mounted) {
        setState(() => _decisionError = formatAdminActionError(e));
      }
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  Future<void> _confirmAndSubmit(
    VerificationReviewAction action, {
    required String title,
    required String message,
    required String confirmLabel,
  }) async {
    final confirmed = await confirmAdminReviewAction(
      context,
      title: title,
      message: message,
      confirmLabel: confirmLabel,
    );
    if (confirmed) {
      await _executeDecision(action, null);
    }
  }

  Future<void> _promptReasonAndSubmit(
    VerificationReviewAction action,
    String title,
  ) async {
    final controller = TextEditingController();
    final formKey = GlobalKey<FormState>();

    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        backgroundColor: AppColors.surface,
        title: Text(title),
        content: Form(
          key: formKey,
          child: TextFormField(
            controller: controller,
            maxLines: 3,
            decoration: const InputDecoration(
              hintText: 'Enter reason or instructions for the customer',
            ),
            validator: (v) => (v == null || v.trim().isEmpty)
                ? 'A reason is required'
                : null,
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(minimumSize: const Size(100, 40)),
            onPressed: () {
              if (formKey.currentState?.validate() == true) {
                Navigator.of(context).pop(true);
              }
            },
            child: const Text('Submit'),
          ),
        ],
      ),
    );

    if (confirmed == true) {
      await _executeDecision(action, controller.text.trim());
    }
    controller.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final details = widget.details;
    final canReview = isReviewableStatus(details.verificationStatus);
    final isUnderReview =
        details.verificationStatus.toLowerCase() == 'under_review';

    return DraggableScrollableSheet(
      expand: false,
      initialChildSize: 0.85,
      maxChildSize: 0.95,
      builder: (context, scrollController) {
        return ListView(
          controller: scrollController,
          padding: const EdgeInsets.all(20),
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    details.customerName,
                    style: const TextStyle(
                      fontSize: 19,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                AdminStatusBadge(status: details.verificationStatus),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              '${details.email} • @${details.username}',
              style: const TextStyle(color: AppColors.textSecondary),
            ),
            if (details.submittedAt != null || details.reviewedAt != null) ...[
              const SizedBox(height: 6),
              Text(
                [
                  if (details.submittedAt != null)
                    'Submitted: ${formatAdminDateTime(details.submittedAt!)}',
                  if (details.reviewedAt != null)
                    'Reviewed: ${formatAdminDateTime(details.reviewedAt!)}',
                ].join(' • '),
                style: const TextStyle(
                  fontSize: 12,
                  color: AppColors.textMuted,
                ),
              ),
            ],
            if (details.rejectionReason != null &&
                details.rejectionReason!.isNotEmpty) ...[
              const SizedBox(height: 10),
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: AppColors.warningLight,
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(
                  'Prior Reviewer Note: ${details.rejectionReason!}',
                  style: const TextStyle(
                    fontSize: 12.5,
                    color: AppColors.warning,
                  ),
                ),
              ),
            ],
            if (_decisionError != null) ...[
              const SizedBox(height: 12),
              AppErrorBanner(message: _decisionError!),
            ],
            const SizedBox(height: 16),
            _DetailField('Residential Address', details.residentialAddress),
            _DetailField('Primary Contact', details.primaryContactNumber),
            _DetailField('Backup Contact', details.backupContactNumber),
            _DetailField('Billing Address', details.billingAddress),
            if (details.identificationDocument != null) ...[
              const SizedBox(height: 8),
              AdminDocumentPreviewCard(
                label: 'Government-Issued ID',
                document: details.identificationDocument!,
              ),
            ],
            if (details.faceVerification != null)
              AdminDocumentPreviewCard(
                label: 'Face Scan',
                document: details.faceVerification!,
              ),
            const SizedBox(height: 16),
            if (!canReview)
              const Text(
                'This submission has reached a terminal decision and can no longer be modified.',
                style: TextStyle(fontSize: 12.5, color: AppColors.textMuted),
              )
            else ...[
              if (_submitting) ...[
                const LinearProgressIndicator(color: AppColors.primary),
                const SizedBox(height: 12),
              ],
              Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  OutlinedButton(
                    onPressed: (_submitting || isUnderReview)
                        ? null
                        : () => _confirmAndSubmit(
                            VerificationReviewAction.markUnderReview,
                            title: 'Mark Under Review?',
                            message:
                                'Claim ${details.customerName}\'s KYC submission as Under Review.',
                            confirmLabel: 'Confirm',
                          ),
                    child: const Text('Mark Under Review'),
                  ),
                  ElevatedButton(
                    style: ElevatedButton.styleFrom(
                      minimumSize: const Size(120, 44),
                    ),
                    onPressed: _submitting
                        ? null
                        : () => _confirmAndSubmit(
                            VerificationReviewAction.approve,
                            title: 'Approve Verification?',
                            message:
                                'Approve ${details.customerName} as a Verified Customer on Handaan.',
                            confirmLabel: 'Approve',
                          ),
                    child: const Text('Approve'),
                  ),
                  OutlinedButton(
                    onPressed: _submitting
                        ? null
                        : () => _promptReasonAndSubmit(
                            VerificationReviewAction.requestAdditionalInfo,
                            'Request Additional Information',
                          ),
                    child: const Text('Request Info'),
                  ),
                  OutlinedButton(
                    style: OutlinedButton.styleFrom(
                      foregroundColor: AppColors.error,
                    ),
                    onPressed: _submitting
                        ? null
                        : () => _promptReasonAndSubmit(
                            VerificationReviewAction.reject,
                            'Reject Verification',
                          ),
                    child: const Text('Reject'),
                  ),
                ],
              ),
            ],
          ],
        );
      },
    );
  }
}

class _DetailField extends StatelessWidget {
  const _DetailField(this.label, this.value);

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            label,
            style: const TextStyle(fontSize: 12, color: AppColors.textMuted),
          ),
          const SizedBox(height: 2),
          Text(
            value,
            style: const TextStyle(
              fontSize: 14,
              fontWeight: FontWeight.w500,
              color: AppColors.textPrimary,
            ),
          ),
        ],
      ),
    );
  }
}
