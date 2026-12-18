import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../models/audit_trail_model.dart';
import '../models/soft_deleted_admin_model.dart';
import '../services/admin_management_api_service.dart';
import '../utils/format.dart';
import '../widgets/super_admin_badge.dart';

/// Dedicated queue of soft-deleted System Administrator accounts.
///
/// Restoration is only offered after the backend validates the record, the
/// caller, the final-Super-Admin protection rules, and the identity provider.
class SoftDeletedAccountsScreen extends StatefulWidget {
  const SoftDeletedAccountsScreen({
    super.key,
    required this.onOpenAudit,
    this.service,
  });

  final void Function(AuditTrailFilter filter) onOpenAudit;
  final AdminManagementApiService? service;

  @override
  State<SoftDeletedAccountsScreen> createState() =>
      _SoftDeletedAccountsScreenState();
}

class _SoftDeletedAccountsScreenState extends State<SoftDeletedAccountsScreen> {
  late final AdminManagementApiService _service =
      widget.service ?? AdminManagementApiService();
  final _searchController = TextEditingController();

  SoftDeletedAdminPage? _page;
  bool _loading = true;
  bool _loadingMore = false;
  String? _error;
  String _search = '';
  int _requestId = 0;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _searchController.dispose();
    super.dispose();
  }

  Future<void> _load({bool reset = true, String? search}) async {
    final requestId = ++_requestId;
    final appliedSearch = search ?? _search;
    setState(() {
      _error = null;
      if (reset) {
        _loading = true;
      } else {
        _loadingMore = true;
      }
    });
    try {
      final page = await _service.listSoftDeleted(
        page: reset ? 1 : ((_page?.page ?? 0) + 1),
        search: appliedSearch,
      );
      if (!mounted || requestId != _requestId) return;
      setState(() {
        _search = appliedSearch;
        _page = reset || _page == null
            ? page
            : SoftDeletedAdminPage(
                items: [..._page!.items, ...page.items],
                page: page.page,
                pageSize: page.pageSize,
                total: page.total,
                hasMore: page.hasMore,
              );
      });
    } catch (error) {
      if (!mounted || requestId != _requestId) return;
      setState(() => _error = error.toString());
    } finally {
      if (mounted && requestId == _requestId) {
        setState(() {
          _loading = false;
          _loadingMore = false;
        });
      }
    }
  }

  Future<void> _restore(SoftDeletedAdminRecord record) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        backgroundColor: AppColors.surface,
        title: const Text('Restore Administrator Account'),
        content: Text(
          'Restore ${record.fullName} (${record.email})?\n\n'
          'The backend will re-validate Super Admin privileges, confirm that the '
          'record is still pending, and synchronize reactivation with the '
          'identity provider before access is granted.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Restore Account'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;

    showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (_) => const Dialog(
        backgroundColor: AppColors.surface,
        child: Padding(
          padding: EdgeInsets.symmetric(horizontal: 32, vertical: 26),
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              SizedBox(
                width: 22,
                height: 22,
                child: CircularProgressIndicator(strokeWidth: 2.4),
              ),
              SizedBox(width: 16),
              Text('Coordinating restoration…'),
            ],
          ),
        ),
      ),
    );
    try {
      await _service.restoreSystemAdmin(record.id);
      if (mounted) Navigator.of(context, rootNavigator: true).pop();
      if (!mounted) return;
      await _load();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('${record.fullName} was restored and reactivated.'),
          backgroundColor: AppColors.primary,
        ),
      );
    } catch (error) {
      if (mounted) Navigator.of(context, rootNavigator: true).pop();
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text('Restore failed: $error'),
          backgroundColor: AppColors.error,
        ),
      );
    }
  }

  void _view(SoftDeletedAdminRecord record) {
    showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        backgroundColor: AppColors.surface,
        title: const Text('Soft-Deleted Account Details'),
        content: SizedBox(
          width: 520,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                _DetailRow(label: 'Name', value: record.fullName),
                _DetailRow(label: 'Email', value: record.email),
                _DetailRow(label: 'Username', value: '@${record.username}'),
                _DetailRow(
                  label: 'Contact',
                  value: record.contactNumber?.isNotEmpty == true
                      ? record.contactNumber!
                      : 'Not provided',
                ),
                _DetailRow(
                  label: 'Original role',
                  value: record.originalRole.label,
                ),
                _DetailRow(
                  label: 'Deletion date/time',
                  value: formatDateTime(record.deletionDate),
                ),
                _DetailRow(
                  label: 'Deleted by',
                  value: record.deletedByName?.isNotEmpty == true
                      ? record.deletedByName!
                      : record.deletedBy,
                ),
                _DetailRow(label: 'Reason', value: record.deletionReason),
                _DetailRow(
                  label: 'Previous status',
                  value: record.previousAccountStatus.label,
                ),
                _DetailRow(
                  label: 'Restoration status',
                  value: record.restorationStatus.label,
                ),
                if (record.restorationDate != null)
                  _DetailRow(
                    label: 'Restored at',
                    value: formatDateTime(record.restorationDate),
                  ),
                if (record.restoredByName != null)
                  _DetailRow(
                    label: 'Restored by',
                    value: record.restoredByName!,
                  ),
                const SizedBox(height: 6),
                SelectableText(
                  'Record ID: ${record.id}',
                  style: const TextStyle(
                    fontSize: 11,
                    color: AppColors.textMuted,
                    fontFamily: 'monospace',
                  ),
                ),
              ],
            ),
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Close'),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final page = _page;
    return RefreshIndicator(
      onRefresh: () => _load(),
      child: ListView(
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(20, 18, 20, 28),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(18),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Soft-Deleted Accounts',
                    style: TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.w800,
                      color: AppColors.textPrimary,
                      letterSpacing: -0.2,
                    ),
                  ),
                  const SizedBox(height: 5),
                  const Text(
                    'Accounts here have lost privileged access. Records and audit '
                    'evidence are preserved; restoration requires backend '
                    're-authorization and identity-provider synchronization.',
                    style: TextStyle(
                      fontSize: 12.5,
                      height: 1.4,
                      color: AppColors.textSecondary,
                    ),
                  ),
                  const SizedBox(height: 14),
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: _searchController,
                          textInputAction: TextInputAction.search,
                          onSubmitted: (value) => _load(search: value.trim()),
                          decoration: InputDecoration(
                            hintText: 'Search deleted accounts',
                            prefixIcon: const Icon(Icons.search_rounded),
                            suffixIcon: _searchController.text.isNotEmpty
                                ? IconButton(
                                    tooltip: 'Clear search',
                                    icon: const Icon(
                                      Icons.clear_rounded,
                                      size: 18,
                                    ),
                                    onPressed: () {
                                      _searchController.clear();
                                      _load(search: '');
                                    },
                                  )
                                : null,
                          ),
                        ),
                      ),
                      const SizedBox(width: 10),
                      IconButton.filledTonal(
                        tooltip: 'Search',
                        onPressed: () =>
                            _load(search: _searchController.text.trim()),
                        icon: const Icon(Icons.arrow_forward_rounded),
                      ),
                      const SizedBox(width: 4),
                      IconButton(
                        tooltip: 'Refresh',
                        onPressed: _loading ? null : () => _load(),
                        icon: const Icon(Icons.refresh_rounded),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          if (_error != null) ...[
            const SizedBox(height: 14),
            AppErrorBanner(message: _error!, onRetry: () => _load()),
          ],
          const SizedBox(height: 14),
          if (_loading)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 60),
              child: Center(child: CircularProgressIndicator()),
            )
          else if (page == null || page.items.isEmpty)
            Card(
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  vertical: 48,
                  horizontal: 20,
                ),
                child: Column(
                  children: const [
                    Icon(
                      Icons.restore_from_trash_outlined,
                      size: 38,
                      color: AppColors.textMuted,
                    ),
                    SizedBox(height: 10),
                    Text(
                      'No soft-deleted administrator accounts pending review.',
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        fontSize: 13,
                        color: AppColors.textMuted,
                      ),
                    ),
                  ],
                ),
              ),
            )
          else ...[
            Text(
              '${page.total} soft-deleted account'
              '${page.total == 1 ? '' : 's'}',
              style: const TextStyle(
                fontSize: 12.5,
                fontWeight: FontWeight.w700,
                color: AppColors.textSecondary,
              ),
            ),
            const SizedBox(height: 10),
            ...page.items.map(
              (record) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: _SoftDeletedCard(
                  record: record,
                  onView: () => _view(record),
                  onRestore: () => _restore(record),
                  onAudit: () => widget.onOpenAudit(
                    AuditTrailFilter(
                      targetEntity: 'administrator',
                      targetId: record.originalAdminId,
                    ),
                  ),
                ),
              ),
            ),
            if (page.hasMore)
              Center(
                child: Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: OutlinedButton.icon(
                    onPressed: _loadingMore ? null : () => _load(reset: false),
                    icon: _loadingMore
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : const Icon(Icons.expand_more_rounded),
                    label: Text(_loadingMore ? 'Loading…' : 'Load more'),
                  ),
                ),
              ),
          ],
        ],
      ),
    );
  }
}

class _SoftDeletedCard extends StatelessWidget {
  const _SoftDeletedCard({
    required this.record,
    required this.onView,
    required this.onRestore,
    required this.onAudit,
  });

  final SoftDeletedAdminRecord record;
  final VoidCallback onView;
  final VoidCallback onRestore;
  final VoidCallback onAudit;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                CircleAvatar(
                  radius: 21,
                  backgroundColor: AppColors.errorLight,
                  child: Text(
                    _initials,
                    style: const TextStyle(
                      color: AppColors.error,
                      fontWeight: FontWeight.w800,
                      fontSize: 13,
                    ),
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        record.fullName.isEmpty
                            ? record.email
                            : record.fullName,
                        style: const TextStyle(
                          fontSize: 15.5,
                          fontWeight: FontWeight.w700,
                          color: AppColors.textPrimary,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        '${record.email} · @${record.username}',
                        style: const TextStyle(
                          fontSize: 12.5,
                          color: AppColors.textSecondary,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 8),
                SuperAdminBadge(
                  label: record.restorationStatus.label,
                  tone: switch (record.restorationStatus) {
                    SoftDeletionStatus.pending => SuperAdminBadgeTone.warning,
                    SoftDeletionStatus.restored => SuperAdminBadgeTone.success,
                    SoftDeletionStatus.failed => SuperAdminBadgeTone.error,
                  },
                ),
              ],
            ),
            const SizedBox(height: 12),
            Wrap(
              spacing: 18,
              runSpacing: 8,
              children: [
                _Meta(
                  label: 'Deleted',
                  value: formatDateTime(record.deletionDate),
                ),
                _Meta(
                  label: 'Deleted by',
                  value: record.deletedByName?.isNotEmpty == true
                      ? record.deletedByName!
                      : record.deletedBy,
                ),
                _Meta(label: 'Original role', value: record.originalRole.label),
                _Meta(
                  label: 'Previous status',
                  value: record.previousAccountStatus.label,
                ),
              ],
            ),
            const SizedBox(height: 10),
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(11),
              decoration: BoxDecoration(
                color: AppColors.background,
                borderRadius: BorderRadius.circular(9),
                border: Border.all(color: AppColors.border),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'DELETION REASON',
                    style: TextStyle(
                      fontSize: 9.5,
                      letterSpacing: 0.6,
                      fontWeight: FontWeight.w700,
                      color: AppColors.textMuted,
                    ),
                  ),
                  const SizedBox(height: 3),
                  Text(
                    record.deletionReason,
                    style: const TextStyle(
                      fontSize: 12.5,
                      color: AppColors.textPrimary,
                    ),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 12),
            const Divider(),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              alignment: WrapAlignment.end,
              children: [
                OutlinedButton.icon(
                  onPressed: onView,
                  icon: const Icon(Icons.visibility_outlined, size: 17),
                  label: const Text('View'),
                ),
                OutlinedButton.icon(
                  onPressed: onAudit,
                  icon: const Icon(Icons.history_rounded, size: 17),
                  label: const Text('Related Audit'),
                ),
                if (record.canRestore)
                  OutlinedButton.icon(
                    onPressed: onRestore,
                    style: OutlinedButton.styleFrom(
                      foregroundColor: AppColors.primary,
                    ),
                    icon: const Icon(Icons.restore_rounded, size: 17),
                    label: const Text('Restore'),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  String get _initials {
    final first = record.firstName.isNotEmpty ? record.firstName[0] : '';
    final last = record.lastName.isNotEmpty ? record.lastName[0] : '';
    final initials = '$first$last'.trim();
    return initials.isEmpty ? 'A' : initials.toUpperCase();
  }
}

class _DetailRow extends StatelessWidget {
  const _DetailRow({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 140,
            child: Text(
              label,
              style: const TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w700,
                color: AppColors.textMuted,
              ),
            ),
          ),
          Expanded(
            child: Text(
              value,
              style: const TextStyle(
                fontSize: 12.5,
                color: AppColors.textPrimary,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

class _Meta extends StatelessWidget {
  const _Meta({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          label.toUpperCase(),
          style: const TextStyle(
            fontSize: 9.5,
            letterSpacing: 0.6,
            fontWeight: FontWeight.w700,
            color: AppColors.textMuted,
          ),
        ),
        const SizedBox(height: 2),
        Text(
          value,
          style: const TextStyle(
            fontSize: 12.5,
            fontWeight: FontWeight.w600,
            color: AppColors.textPrimary,
          ),
        ),
      ],
    );
  }
}
