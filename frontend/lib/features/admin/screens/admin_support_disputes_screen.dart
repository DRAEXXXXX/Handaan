import 'package:flutter/material.dart';

import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../../shared/widgets/app_status_badge.dart';
import '../models/admin_model.dart';
import '../models/system_admin_ops_models.dart';
import '../services/system_admin_api_service.dart';
import '../widgets/admin_app_bar.dart';
import '../widgets/admin_navigation_drawer.dart';
import '../widgets/admin_review_widgets.dart';

/// System Admin Support Tickets, Complaints/Disputes (with refund escalation flag),
/// and Review Moderation console.
class AdminSupportDisputesScreen extends StatefulWidget {
  const AdminSupportDisputesScreen({
    super.key,
    this.serviceOverride,
    this.adminOverride,
  });

  final SystemAdminApiService? serviceOverride;
  final AdminAccount? adminOverride;

  @override
  State<AdminSupportDisputesScreen> createState() =>
      _AdminSupportDisputesScreenState();
}

class _AdminSupportDisputesScreenState
    extends State<AdminSupportDisputesScreen> {
  late final SystemAdminApiService _service =
      widget.serviceOverride ?? SystemAdminApiService();

  bool _loading = true;
  String? _error;
  List<AdminSupportTicketItem> _tickets = const [];
  List<AdminComplaintItem> _complaints = const [];
  List<AdminReviewItem> _reviews = const [];

  @override
  void initState() {
    super.initState();
    _loadAll();
  }

  Future<void> _loadAll() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final results = await Future.wait([
        _service.listSupportTickets(),
        _service.listComplaints(),
        _service.listReviews(),
      ]);
      if (!mounted) return;
      setState(() {
        _tickets =
            (results[0] as PaginatedAdminResult<AdminSupportTicketItem>).items;
        _complaints =
            (results[1] as PaginatedAdminResult<AdminComplaintItem>).items;
        _reviews =
            (results[2] as PaginatedAdminResult<AdminReviewItem>).items;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = formatAdminActionError(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _updateTicketDialog(AdminSupportTicketItem ticket) async {
    String selectedStatus = ticket.status;
    String notesText = ticket.resolutionNotes ?? '';
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDlg) => AlertDialog(
          backgroundColor: AppColors.surface,
          title: Text('Update Ticket ${ticket.ticketReference}'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButtonFormField<String>(
                  initialValue: selectedStatus,
                  decoration: const InputDecoration(labelText: 'Status'),
                  items: const [
                    DropdownMenuItem(value: 'open', child: Text('Open')),
                    DropdownMenuItem(
                      value: 'in_progress',
                      child: Text('In Progress'),
                    ),
                    DropdownMenuItem(
                      value: 'awaiting_user',
                      child: Text('Awaiting User'),
                    ),
                    DropdownMenuItem(
                      value: 'resolved',
                      child: Text('Resolved'),
                    ),
                    DropdownMenuItem(value: 'closed', child: Text('Closed')),
                  ],
                  onChanged: (v) {
                    if (v != null) setDlg(() => selectedStatus = v);
                  },
                ),
                const SizedBox(height: 12),
                TextFormField(
                  initialValue: notesText,
                  maxLines: 3,
                  onChanged: (v) => notesText = v,
                  decoration: const InputDecoration(
                    labelText: 'Resolution Notes',
                  ),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(ctx).pop(false),
              child: const Text('Cancel'),
            ),
            ElevatedButton(
              onPressed: () => Navigator.of(ctx).pop(true),
              child: const Text('Save'),
            ),
          ],
        ),
      ),
    );
    final notes = notesText.trim();
    if (ok != true) return;

    try {
      await _service.updateSupportTicket(
        ticketId: ticket.id,
        assignToMe: true,
        status: selectedStatus,
        resolutionNotes: notes,
      );
      await _loadAll();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text(formatAdminActionError(e))));
      }
    }
  }

  Future<void> _updateComplaintDialog(AdminComplaintItem complaint) async {
    String selectedStatus = complaint.status;
    bool escalateRefund = complaint.escalatedForRefund;
    String notesText = complaint.resolutionNotes ?? '';
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDlg) => AlertDialog(
          backgroundColor: AppColors.surface,
          title: const Text('Investigate Dispute / Complaint'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButtonFormField<String>(
                  initialValue: selectedStatus,
                  decoration: const InputDecoration(labelText: 'Status'),
                  items: const [
                    DropdownMenuItem(
                      value: 'submitted',
                      child: Text('Submitted'),
                    ),
                    DropdownMenuItem(
                      value: 'under_investigation',
                      child: Text('Under Investigation'),
                    ),
                    DropdownMenuItem(
                      value: 'resolved',
                      child: Text('Resolved'),
                    ),
                    DropdownMenuItem(
                      value: 'dismissed',
                      child: Text('Dismissed'),
                    ),
                  ],
                  onChanged: (v) {
                    if (v != null) setDlg(() => selectedStatus = v);
                  },
                ),
                const SizedBox(height: 8),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Escalate for Refund Review'),
                  subtitle: const Text(
                    'Flags booking for refund policy review only; no payment refund is executed here.',
                    style: TextStyle(fontSize: 11.5),
                  ),
                  value: escalateRefund,
                  onChanged: (v) => setDlg(() => escalateRefund = v),
                ),
                const SizedBox(height: 8),
                TextFormField(
                  initialValue: notesText,
                  maxLines: 3,
                  onChanged: (v) => notesText = v,
                  decoration: const InputDecoration(
                    labelText: 'Investigation Notes',
                  ),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(ctx).pop(false),
              child: const Text('Cancel'),
            ),
            ElevatedButton(
              onPressed: () => Navigator.of(ctx).pop(true),
              child: const Text('Save'),
            ),
          ],
        ),
      ),
    );
    final notes = notesText.trim();
    if (ok != true) return;

    try {
      await _service.updateComplaint(
        complaintId: complaint.id,
        assignToMe: true,
        status: selectedStatus,
        resolutionNotes: notes,
        escalatedForRefund: escalateRefund,
      );
      await _loadAll();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text(formatAdminActionError(e))));
      }
    }
  }

  Future<void> _moderateReviewDialog(AdminReviewItem review) async {
    final targetPublished = !review.isPublished;
    String reasonText = '';
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: AppColors.surface,
        title: Text(targetPublished ? 'Publish Review' : 'Hide Review'),
        content: TextField(
          maxLines: 3,
          onChanged: (v) => reasonText = v,
          decoration: const InputDecoration(
            labelText: 'Moderation Reason',
            hintText: 'State reason for hiding or restoring this review...',
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Confirm'),
          ),
        ],
      ),
    );
    final reason = reasonText.trim();
    if (ok != true || reason.isEmpty) return;

    try {
      await _service.moderateReview(
        reviewId: review.id,
        isPublished: targetPublished,
        reason: reason,
      );
      await _loadAll();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text(formatAdminActionError(e))));
      }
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
            title: 'Support & Disputes',
            activeItemId: 'admin_support',
          );
        }

        return DefaultTabController(
          length: 3,
          child: Scaffold(
            appBar: AdminAppBar(
              title: 'Support & Disputes',
              role: admin?.role ?? AdminRole.systemAdmin,
              actions: [
                IconButton(
                  onPressed: _loading ? null : _loadAll,
                  icon: const Icon(Icons.refresh_rounded),
                  tooltip: 'Refresh',
                ),
              ],
            ),
            endDrawer: AdminNavigationDrawer(
              admin: admin,
              currentRoute: 'admin_support',
            ),
            body: Column(
              children: [
                Container(
                  color: AppColors.surface,
                  child: const TabBar(
                    labelColor: AppColors.primary,
                    indicatorColor: AppColors.primary,
                    tabs: [
                      Tab(text: 'Tickets'),
                      Tab(text: 'Complaints'),
                      Tab(text: 'Reviews'),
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
                            child: AppErrorBanner(
                              message: _error!,
                              onRetry: _loadAll,
                            ),
                          ),
                        )
                      : TabBarView(
                          children: [
                            _tickets.isEmpty
                                ? const AppEmptyState(
                                    icon: Icons.support_agent_outlined,
                                    title: 'No Support Tickets',
                                    subtitle:
                                        'No customer or vendor support tickets exist right now.',
                                  )
                                : ListView.separated(
                                    padding: const EdgeInsets.all(16),
                                    itemCount: _tickets.length,
                                    separatorBuilder: (_, _) =>
                                        const SizedBox(height: 10),
                                    itemBuilder: (_, i) {
                                      final t = _tickets[i];
                                      return Card(
                                        child: ListTile(
                                          contentPadding:
                                              const EdgeInsets.all(14),
                                          onTap: () => _updateTicketDialog(t),
                                          title: Row(
                                            children: [
                                              Expanded(
                                                child: Text(
                                                  '${t.ticketReference}: ${t.subject}',
                                                  style: const TextStyle(
                                                    fontWeight: FontWeight.w700,
                                                  ),
                                                ),
                                              ),
                                              AppStatusBadge.fromStatus(
                                                t.status,
                                              ),
                                            ],
                                          ),
                                          subtitle: Text(
                                            '${t.userName} (${t.priority})\n${t.description}',
                                          ),
                                        ),
                                      );
                                    },
                                  ),
                            _complaints.isEmpty
                                ? const AppEmptyState(
                                    icon: Icons.report_problem_outlined,
                                    title: 'No Complaints',
                                    subtitle:
                                        'No disputes or complaints have been filed.',
                                  )
                                : ListView.separated(
                                    padding: const EdgeInsets.all(16),
                                    itemCount: _complaints.length,
                                    separatorBuilder: (_, _) =>
                                        const SizedBox(height: 10),
                                    itemBuilder: (_, i) {
                                      final c = _complaints[i];
                                      return Card(
                                        child: ListTile(
                                          contentPadding:
                                              const EdgeInsets.all(14),
                                          onTap: () =>
                                              _updateComplaintDialog(c),
                                          title: Row(
                                            children: [
                                              Expanded(
                                                child: Text(
                                                  c.subject,
                                                  style: const TextStyle(
                                                    fontWeight: FontWeight.w700,
                                                  ),
                                                ),
                                              ),
                                              AppStatusBadge.fromStatus(
                                                c.status,
                                              ),
                                            ],
                                          ),
                                          subtitle: Text(
                                            'By: ${c.complainantName}${c.bookingReference != null ? " · Booking ${c.bookingReference}" : ""}${c.escalatedForRefund ? "\n[Escalated for Refund Review]" : ""}\n${c.description}',
                                          ),
                                        ),
                                      );
                                    },
                                  ),
                            _reviews.isEmpty
                                ? const AppEmptyState(
                                    icon: Icons.rate_review_outlined,
                                    title: 'No Reviews Found',
                                    subtitle:
                                        'No customer booking reviews require moderation.',
                                  )
                                : ListView.separated(
                                    padding: const EdgeInsets.all(16),
                                    itemCount: _reviews.length,
                                    separatorBuilder: (_, _) =>
                                        const SizedBox(height: 10),
                                    itemBuilder: (_, i) {
                                      final r = _reviews[i];
                                      return Card(
                                        child: ListTile(
                                          contentPadding:
                                              const EdgeInsets.all(14),
                                          title: Text(
                                            '${r.vendorBusinessName} · ${r.ratingScore}/5',
                                            style: const TextStyle(
                                              fontWeight: FontWeight.w700,
                                            ),
                                          ),
                                          subtitle: Text(
                                            '${r.customerName}: ${r.comment ?? r.title ?? "(No comment)"}\nStatus: ${r.isPublished ? "Published" : "Hidden"}',
                                          ),
                                          trailing: TextButton(
                                            onPressed: () =>
                                                _moderateReviewDialog(r),
                                            child: Text(
                                              r.isPublished ? 'Hide' : 'Publish',
                                            ),
                                          ),
                                        ),
                                      );
                                    },
                                  ),
                          ],
                        ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }
}
