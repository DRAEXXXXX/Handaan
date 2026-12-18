import 'package:flutter/material.dart';

import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../models/admin_model.dart';
import '../services/vendor_review_service.dart';
import '../widgets/admin_app_bar.dart';
import '../widgets/admin_application_card.dart';
import '../widgets/admin_navigation_drawer.dart';
import '../widgets/admin_review_widgets.dart';
import '../widgets/admin_status_badge.dart';

/// System Admin & Super Admin vendor application review screen.
class VendorApplicationsScreen extends StatefulWidget {
  const VendorApplicationsScreen({
    super.key,
    this.serviceOverride,
    this.adminOverride,
  });

  final VendorReviewService? serviceOverride;
  final AdminAccount? adminOverride;

  @override
  State<VendorApplicationsScreen> createState() =>
      _VendorApplicationsScreenState();
}

class _VendorApplicationsScreenState extends State<VendorApplicationsScreen> {
  late final VendorReviewService _service =
      widget.serviceOverride ?? VendorReviewService();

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
  List<VendorApplicationQueueItem> _items = [];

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
      final list = await _service.getVendorApplicationQueue(
        status: _selectedStatus,
      );
      if (!mounted) return;
      setState(() => _items = list);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = formatAdminActionError(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _openDetails(VendorApplicationQueueItem item) async {
    showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (_) => const Center(child: CircularProgressIndicator()),
    );

    late final VendorApplicationReviewDetails details;
    try {
      details = await _service.getVendorApplicationDetails(item.applicationId);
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
      builder: (sheetContext) => _VendorDetailsSheet(
        details: details,
        onDecision: (action, reason) async {
          await _service.reviewVendorApplication(
            applicationId: details.applicationId,
            action: action,
            reason: reason,
          );
          if (sheetContext.mounted) Navigator.of(sheetContext).pop();
          if (mounted) {
            ScaffoldMessenger.of(context).showSnackBar(
              const SnackBar(
                content: Text('Vendor application decision recorded.'),
              ),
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
            title: 'Vendor Applications',
            activeItemId: 'admin_vendors',
          );
        }

        return Scaffold(
          appBar: AdminAppBar(
            title: 'Vendor Applications',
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
            currentRoute: 'vendor_applications',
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
                                    icon: Icons.storefront_outlined,
                                    title: 'No Vendor Applications Found',
                                    subtitle:
                                        'No vendor onboarding applications match the selected status filter.',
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
                                    title: item.businessName,
                                    subtitle:
                                        'Applicant: ${item.applicantName}',
                                    status: item.applicationStatus,
                                    tags: item.serviceCategories,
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

class _VendorDetailsSheet extends StatefulWidget {
  const _VendorDetailsSheet({
    required this.details,
    required this.onDecision,
  });

  final VendorApplicationReviewDetails details;
  final Future<void> Function(VendorReviewAction action, String? reason)
  onDecision;

  @override
  State<_VendorDetailsSheet> createState() => _VendorDetailsSheetState();
}

class _VendorDetailsSheetState extends State<_VendorDetailsSheet> {
  bool _submitting = false;
  String? _decisionError;

  Future<void> _executeDecision(
    VendorReviewAction action,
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
    VendorReviewAction action, {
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
    VendorReviewAction action,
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
              hintText: 'Enter reason or instructions for the applicant',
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
    final biz = details.businessDetails;
    final primaryContact = Map<String, dynamic>.from(
      (details.contactDetails['primaryContact'] as Map?) ?? {},
    );
    final onsiteContact = Map<String, dynamic>.from(
      (details.contactDetails['onsiteCoordinator'] as Map?) ?? {},
    );
    final canReview = isReviewableStatus(details.applicationStatus);
    final isUnderReview =
        details.applicationStatus.toLowerCase() == 'under_review';
    final businessTitle =
        (biz['legalBusinessName'] as String?) ?? 'Vendor Application';

    return DraggableScrollableSheet(
      expand: false,
      initialChildSize: 0.88,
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
                    businessTitle,
                    style: const TextStyle(
                      fontSize: 19,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ),
                AdminStatusBadge(status: details.applicationStatus),
              ],
            ),
            const SizedBox(height: 4),
            Text(
              'Applicant: ${details.applicantName} (KYC: ${details.applicantVerificationStatus})',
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
            _SectionCard(
              title: 'A. Business & Identity Details',
              lines: [
                'Entity Type: ${biz['businessEntityType'] ?? ''}',
                'Operating Address: ${biz['businessOperatingAddress'] ?? ''}',
                'Years in Operation: ${biz['yearsInOperation'] ?? 0}',
                'Staff Count: ${biz['numberOfStaff'] ?? 0}',
              ],
            ),
            _SectionCard(
              title: 'B. Primary & Event-Day Contacts',
              lines: [
                'Primary: ${primaryContact['fullName'] ?? ''} (${primaryContact['roleTitle'] ?? ''}) • ${primaryContact['mainNumber'] ?? ''} / ${primaryContact['backupNumber'] ?? ''} • ${primaryContact['email'] ?? ''}',
                'On-Site: ${onsiteContact['fullName'] ?? ''} (${onsiteContact['roleTitle'] ?? ''}) • ${onsiteContact['mainNumber'] ?? ''} / ${onsiteContact['backupNumber'] ?? ''} • ${onsiteContact['email'] ?? ''}',
              ],
            ),
            _SectionCard(
              title: 'C. Services & Portfolio',
              lines: [
                'Categories: ${details.serviceCategories.join(', ')}',
                'Specialties: ${details.serviceSpecialties.join(', ')}',
              ],
            ),
            if (details.portfolioDocuments.isNotEmpty) ...[
              const SizedBox(height: 4),
              for (var i = 0; i < details.portfolioDocuments.length; i++)
                AdminDocumentPreviewCard(
                  label: 'Portfolio Document ${i + 1}',
                  document: details.portfolioDocuments[i],
                ),
            ],
            _SectionCard(
              title: 'D. Compliance & Permits',
              lines: ['TIN: ${details.taxTin}'],
            ),
            if (details.complianceDocuments.isNotEmpty) ...[
              const SizedBox(height: 4),
              for (var i = 0; i < details.complianceDocuments.length; i++)
                AdminDocumentPreviewCard(
                  label: 'Business Permit / Compliance ${i + 1}',
                  document: details.complianceDocuments[i],
                ),
            ],
            _SectionCard(
              title: 'E. Payouts & Legal Agreements',
              lines: [
                'Payout Method: ${details.payoutOnboardingReference['payoutMethod'] ?? ''}',
                'Onboarding Status: ${details.payoutOnboardingReference['status'] ?? ''}',
                'Terms Accepted: ${details.termsAcceptance['accepted'] == true ? 'Yes' : 'No'}',
              ],
            ),
            const SizedBox(height: 16),
            if (!canReview)
              const Text(
                'This application has reached a terminal decision and can no longer be modified.',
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
                            VendorReviewAction.markUnderReview,
                            title: 'Mark Under Review?',
                            message:
                                'Claim $businessTitle\'s vendor application as Under Review.',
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
                            VendorReviewAction.approve,
                            title: 'Approve Vendor Application?',
                            message:
                                'Approve $businessTitle as a Verified Vendor on Handaan.',
                            confirmLabel: 'Approve',
                          ),
                    child: const Text('Approve'),
                  ),
                  OutlinedButton(
                    onPressed: _submitting
                        ? null
                        : () => _promptReasonAndSubmit(
                            VendorReviewAction.requestAdditionalInfo,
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
                            VendorReviewAction.reject,
                            'Reject Application',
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

class _SectionCard extends StatelessWidget {
  const _SectionCard({
    required this.title,
    required this.lines,
  });

  final String title;
  final List<String> lines;

  @override
  Widget build(BuildContext context) {
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: AppColors.background,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            title,
            style: const TextStyle(
              fontWeight: FontWeight.w700,
              fontSize: 13.5,
              color: AppColors.primary,
            ),
          ),
          const SizedBox(height: 6),
          ...lines.map(
            (line) => Padding(
              padding: const EdgeInsets.only(bottom: 4),
              child: Text(
                line,
                style: const TextStyle(
                  fontSize: 13,
                  color: AppColors.textPrimary,
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
