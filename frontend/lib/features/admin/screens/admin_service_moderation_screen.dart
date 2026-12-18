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

/// System Admin marketplace service listing moderation queue (Decision 2).
class AdminServiceModerationScreen extends StatefulWidget {
  const AdminServiceModerationScreen({
    super.key,
    this.serviceOverride,
    this.adminOverride,
  });

  final SystemAdminApiService? serviceOverride;
  final AdminAccount? adminOverride;

  @override
  State<AdminServiceModerationScreen> createState() =>
      _AdminServiceModerationScreenState();
}

class _AdminServiceModerationScreenState
    extends State<AdminServiceModerationScreen> {
  late final SystemAdminApiService _service =
      widget.serviceOverride ?? SystemAdminApiService();

  static const _filters = [
    ('pending_review', 'Pending Review'),
    ('requires_revision', 'Needs Revision'),
    ('active', 'Active'),
    ('rejected', 'Rejected'),
    ('suspended', 'Suspended'),
  ];

  String _selectedStatus = 'pending_review';
  bool _loading = true;
  String? _error;
  List<AdminServiceQueueItem> _items = const [];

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
      final page = await _service.listServices(status: _selectedStatus);
      if (!mounted) return;
      setState(() => _items = page.items);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = formatAdminActionError(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _openServiceDetail(AdminServiceQueueItem item) async {
    showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (_) => const Center(child: CircularProgressIndicator()),
    );
    late final AdminServiceDetail detail;
    try {
      detail = await _service.getServiceDetail(item.serviceId);
    } catch (e) {
      if (mounted) {
        Navigator.of(context, rootNavigator: true).pop();
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text(formatAdminActionError(e))));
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
      builder: (sheetCtx) => _ServiceModerationSheet(
        detail: detail,
        onModerate: (decision, reason) async {
          await _service.moderateService(
            serviceId: detail.serviceId,
            decision: decision,
            reason: reason,
          );
          if (sheetCtx.mounted) Navigator.of(sheetCtx).pop();
          if (mounted) {
            ScaffoldMessenger.of(context).showSnackBar(
              const SnackBar(content: Text('Service moderation decision saved.')),
            );
            _load();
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
            title: 'Service Moderation',
            activeItemId: 'admin_services',
          );
        }

        return Scaffold(
          appBar: AdminAppBar(
            title: 'Service Moderation',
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
            currentRoute: 'admin_services',
          ),
          body: Column(
            children: [
              Container(
                width: double.infinity,
                color: AppColors.surface,
                padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
                child: SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: [
                      for (final f in _filters)
                        Padding(
                          padding: const EdgeInsets.only(right: 8),
                          child: ChoiceChip(
                            label: Text(f.$2),
                            selected: _selectedStatus == f.$1,
                            onSelected: (_) {
                              setState(() => _selectedStatus = f.$1);
                              _load();
                            },
                          ),
                        ),
                    ],
                  ),
                ),
              ),
              const Divider(height: 1),
              Expanded(
                child: _loading
                    ? const Center(child: CircularProgressIndicator())
                    : RefreshIndicator(
                        onRefresh: _load,
                        child: _error != null
                            ? ListView(
                                padding: const EdgeInsets.all(20),
                                children: [
                                  AppErrorBanner(
                                    message: _error!,
                                    onRetry: _load,
                                  ),
                                ],
                              )
                            : _items.isEmpty
                            ? ListView(
                                children: const [
                                  SizedBox(height: 64),
                                  AppEmptyState(
                                    icon: Icons.design_services_outlined,
                                    title: 'No Listings in Queue',
                                    subtitle:
                                        'No vendor service listings match this moderation filter.',
                                  ),
                                ],
                              )
                            : ListView.separated(
                                padding: const EdgeInsets.all(16),
                                itemCount: _items.length,
                                separatorBuilder: (_, _) =>
                                    const SizedBox(height: 10),
                                itemBuilder: (context, index) {
                                  final item = _items[index];
                                  return Card(
                                    child: ListTile(
                                      contentPadding: const EdgeInsets.all(14),
                                      onTap: () => _openServiceDetail(item),
                                      title: Row(
                                        children: [
                                          Expanded(
                                            child: Text(
                                              item.name,
                                              style: const TextStyle(
                                                fontWeight: FontWeight.w700,
                                              ),
                                            ),
                                          ),
                                          AppStatusBadge.fromStatus(
                                            item.status,
                                          ),
                                        ],
                                      ),
                                      subtitle: Padding(
                                        padding: const EdgeInsets.only(top: 6),
                                        child: Text(
                                          '${item.vendorBusinessName} · ${item.categoryName} · PHP ${item.startingPrice.toStringAsFixed(2)} (${item.pricingMethod})',
                                        ),
                                      ),
                                    ),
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

class _ServiceModerationSheet extends StatefulWidget {
  const _ServiceModerationSheet({
    required this.detail,
    required this.onModerate,
  });

  final AdminServiceDetail detail;
  final Future<void> Function(String decision, String? reason) onModerate;

  @override
  State<_ServiceModerationSheet> createState() =>
      _ServiceModerationSheetState();
}

class _ServiceModerationSheetState extends State<_ServiceModerationSheet> {
  bool _submitting = false;
  String? _error;

  Future<void> _submit(String decision, {bool requireReason = false}) async {
    String? reason;
    if (requireReason) {
      String typed = '';
      final ok = await showDialog<bool>(
        context: context,
        builder: (ctx) => AlertDialog(
          backgroundColor: AppColors.surface,
          title: const Text('Moderation Reason Required'),
          content: TextField(
            maxLines: 3,
            onChanged: (v) => typed = v,
            decoration: const InputDecoration(
              labelText: 'Explanation for vendor',
              hintText: 'Explain what must be corrected or why...',
            ),
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(ctx).pop(false),
              child: const Text('Cancel'),
            ),
            ElevatedButton(
              onPressed: () => Navigator.of(ctx).pop(true),
              child: const Text('Submit'),
            ),
          ],
        ),
      );
      reason = typed.trim();
      if (ok != true || reason.isEmpty) return;
    }

    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      await widget.onModerate(decision, reason);
    } catch (e) {
      if (mounted) setState(() => _error = formatAdminActionError(e));
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final d = widget.detail;
    return DraggableScrollableSheet(
      expand: false,
      initialChildSize: 0.8,
      maxChildSize: 0.94,
      builder: (context, controller) => ListView(
        controller: controller,
        padding: const EdgeInsets.all(20),
        children: [
          Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      d.name,
                      style: const TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    Text(
                      '${d.vendorBusinessName} · ${d.categoryName}',
                      style: const TextStyle(
                        fontSize: 13,
                        color: AppColors.textSecondary,
                      ),
                    ),
                  ],
                ),
              ),
              AppStatusBadge.fromStatus(d.status),
            ],
          ),
          const SizedBox(height: 12),
          Text(d.description),
          const SizedBox(height: 12),
          Text('Specialty: ${d.specialty}'),
          Text('Coverage: ${d.serviceCoverage}'),
          Text(
            'Starting Price: PHP ${d.startingPrice.toStringAsFixed(2)} (${d.pricingMethod})',
          ),
          if (d.additionalRequirements != null)
            Text('Requirements: ${d.additionalRequirements}'),
          if (d.moderationNotes != null && d.moderationNotes!.isNotEmpty) ...[
            const SizedBox(height: 10),
            Text(
              'Latest Moderation Note: ${d.moderationNotes}',
              style: const TextStyle(
                fontWeight: FontWeight.w600,
                color: AppColors.warning,
              ),
            ),
          ],
          if (_error != null) ...[
            const SizedBox(height: 12),
            Text(_error!, style: const TextStyle(color: AppColors.error)),
          ],
          const SizedBox(height: 16),
          Wrap(
            spacing: 10,
            runSpacing: 10,
            children: [
              ElevatedButton(
                onPressed: _submitting ? null : () => _submit('approve'),
                child: const Text('Approve Listing'),
              ),
              OutlinedButton(
                onPressed: _submitting
                    ? null
                    : () => _submit('request_revision', requireReason: true),
                child: const Text('Request Revision'),
              ),
              OutlinedButton(
                onPressed: _submitting
                    ? null
                    : () => _submit('suspend', requireReason: true),
                child: const Text('Suspend'),
              ),
              OutlinedButton(
                style: OutlinedButton.styleFrom(
                  foregroundColor: AppColors.error,
                ),
                onPressed: _submitting
                    ? null
                    : () => _submit('reject', requireReason: true),
                child: const Text('Reject'),
              ),
            ],
          ),
          const SizedBox(height: 20),
          const Text(
            'Moderation History',
            style: TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          if (d.moderationHistory.isEmpty)
            const Text(
              'No prior moderation actions recorded.',
              style: TextStyle(fontSize: 13, color: AppColors.textMuted),
            )
          else
            ...d.moderationHistory.map(
              (h) => ListTile(
                dense: true,
                contentPadding: EdgeInsets.zero,
                title: Text('${h.previousStatus} → ${h.newStatus}'),
                subtitle: Text(h.reason ?? 'No reason provided'),
              ),
            ),
        ],
      ),
    );
  }
}
