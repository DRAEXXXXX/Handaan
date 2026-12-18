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

/// Allows System Admins to submit operational escalations to Super Admins.
class AdminSupportEscalationScreen extends StatefulWidget {
  const AdminSupportEscalationScreen({
    super.key,
    this.serviceOverride,
    this.adminOverride,
  });

  final SystemAdminApiService? serviceOverride;
  final AdminAccount? adminOverride;

  @override
  State<AdminSupportEscalationScreen> createState() =>
      _AdminSupportEscalationScreenState();
}

class _AdminSupportEscalationScreenState
    extends State<AdminSupportEscalationScreen> {
  late final SystemAdminApiService _service =
      widget.serviceOverride ?? SystemAdminApiService();

  bool _loading = true;
  String? _error;
  List<AdminSupportRequestItem> _items = const [];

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
      final page = await _service.listMySupportRequests();
      if (!mounted) return;
      setState(() => _items = page.items);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = formatAdminActionError(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _openCreateDialog() async {
    String category = 'operational';
    String priority = 'medium';
    String subjectText = '';
    String descText = '';
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDlg) => AlertDialog(
          backgroundColor: AppColors.surface,
          title: const Text('Request Super Admin Support'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButtonFormField<String>(
                  initialValue: category,
                  decoration: const InputDecoration(labelText: 'Category'),
                  items: const [
                    DropdownMenuItem(
                      value: 'operational',
                      child: Text('Operational Guidance'),
                    ),
                    DropdownMenuItem(
                      value: 'dispute_escalation',
                      child: Text('Dispute / Refund Escalation'),
                    ),
                    DropdownMenuItem(
                      value: 'security',
                      child: Text('Account Security'),
                    ),
                  ],
                  onChanged: (v) {
                    if (v != null) setDlg(() => category = v);
                  },
                ),
                const SizedBox(height: 10),
                DropdownButtonFormField<String>(
                  initialValue: priority,
                  decoration: const InputDecoration(labelText: 'Priority'),
                  items: const [
                    DropdownMenuItem(value: 'low', child: Text('Low')),
                    DropdownMenuItem(value: 'medium', child: Text('Medium')),
                    DropdownMenuItem(value: 'high', child: Text('High')),
                    DropdownMenuItem(value: 'urgent', child: Text('Urgent')),
                  ],
                  onChanged: (v) {
                    if (v != null) setDlg(() => priority = v);
                  },
                ),
                const SizedBox(height: 10),
                TextField(
                  onChanged: (v) => subjectText = v,
                  decoration: const InputDecoration(labelText: 'Subject'),
                ),
                const SizedBox(height: 10),
                TextField(
                  onChanged: (v) => descText = v,
                  maxLines: 4,
                  decoration: const InputDecoration(
                    labelText: 'Details',
                    hintText: 'Describe the issue requiring Super Admin input...',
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
              child: const Text('Submit Request'),
            ),
          ],
        ),
      ),
    );
    final subject = subjectText.trim();
    final description = descText.trim();
    if (ok != true || subject.length < 4 || description.length < 10) return;

    try {
      await _service.submitSupportRequest(
        category: category,
        subject: subject,
        description: description,
        priority: priority,
      );
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Support request submitted to Super Admin.'),
          ),
        );
      }
      await _load();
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
            title: 'Escalate to Super Admin',
            activeItemId: 'admin_escalations',
          );
        }

        return Scaffold(
          appBar: AdminAppBar(
            title: 'Escalate to Super Admin',
            role: admin?.role ?? AdminRole.systemAdmin,
            actions: [
              IconButton(
                onPressed: _loading ? null : _load,
                icon: const Icon(Icons.refresh_rounded),
                tooltip: 'Refresh',
              ),
            ],
          ),
          endDrawer: AdminNavigationDrawer(
            admin: admin,
            currentRoute: 'admin_escalations',
          ),
          floatingActionButton: FloatingActionButton.extended(
            onPressed: _openCreateDialog,
            backgroundColor: AppColors.primary,
            foregroundColor: Colors.white,
            icon: const Icon(Icons.add_rounded),
            label: const Text('New Request'),
          ),
          body: _loading
              ? const Center(child: CircularProgressIndicator())
              : RefreshIndicator(
                  onRefresh: _load,
                  child: _error != null
                      ? ListView(
                          padding: const EdgeInsets.all(20),
                          children: [
                            AppErrorBanner(message: _error!, onRetry: _load),
                          ],
                        )
                      : _items.isEmpty
                      ? ListView(
                          children: const [
                            SizedBox(height: 64),
                            AppEmptyState(
                              icon: Icons.support_outlined,
                              title: 'No Support Requests',
                              subtitle:
                                  'Tap New Request to escalate an operational issue or question to a Super Admin.',
                            ),
                          ],
                        )
                      : ListView.separated(
                          padding: const EdgeInsets.fromLTRB(16, 16, 16, 90),
                          itemCount: _items.length,
                          separatorBuilder: (_, _) =>
                              const SizedBox(height: 10),
                          itemBuilder: (_, index) {
                            final item = _items[index];
                            return Card(
                              child: Padding(
                                padding: const EdgeInsets.all(14),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Row(
                                      children: [
                                        Expanded(
                                          child: Text(
                                            '${item.requestReference} · ${item.subject}',
                                            style: const TextStyle(
                                              fontWeight: FontWeight.w700,
                                            ),
                                          ),
                                        ),
                                        AppStatusBadge.fromStatus(item.status),
                                      ],
                                    ),
                                    const SizedBox(height: 6),
                                    Text(item.description),
                                    if (item.responseNotes != null &&
                                        item.responseNotes!.isNotEmpty) ...[
                                      const SizedBox(height: 8),
                                      Container(
                                        padding: const EdgeInsets.all(10),
                                        decoration: BoxDecoration(
                                          color: AppColors.background,
                                          borderRadius: BorderRadius.circular(
                                            8,
                                          ),
                                        ),
                                        child: Text(
                                          'Super Admin Response: ${item.responseNotes}',
                                          style: const TextStyle(
                                            fontSize: 12.5,
                                            color: AppColors.primary,
                                            fontWeight: FontWeight.w600,
                                          ),
                                        ),
                                      ),
                                    ],
                                  ],
                                ),
                              ),
                            );
                          },
                        ),
                ),
        );
      },
    );
  }
}
