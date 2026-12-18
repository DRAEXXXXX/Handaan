import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../../shared/widgets/app_status_badge.dart';
import '../models/super_admin_ops_models.dart';
import '../services/super_admin_ops_api_service.dart';

/// Super Admin Administrative Support Inbox (handles escalations from System Admins).
class SuperAdminSupportInboxScreen extends StatefulWidget {
  const SuperAdminSupportInboxScreen({super.key, this.serviceOverride});

  final SuperAdminOpsApiService? serviceOverride;

  @override
  State<SuperAdminSupportInboxScreen> createState() =>
      _SuperAdminSupportInboxScreenState();
}

class _SuperAdminSupportInboxScreenState
    extends State<SuperAdminSupportInboxScreen> {
  late final SuperAdminOpsApiService _service =
      widget.serviceOverride ?? SuperAdminOpsApiService();

  bool _loading = true;
  String? _error;
  String _statusFilter = '';
  List<SuperAdminSupportRequestItem> _items = const [];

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
      final page = await _service.listSupportRequests(
        status: _statusFilter.isEmpty ? null : _statusFilter,
      );
      if (!mounted) return;
      setState(() => _items = page.items);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _respondDialog(SuperAdminSupportRequestItem item) async {
    String selectedStatus = item.status;
    bool assignSelf = true;
    String notesText = item.responseNotes ?? '';
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDlg) => AlertDialog(
          backgroundColor: AppColors.surface,
          title: Text('Respond to ${item.requestReference}'),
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
                      child: Text('Awaiting System Admin'),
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
                CheckboxListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Assign to me'),
                  value: assignSelf,
                  onChanged: (v) => setDlg(() => assignSelf = v ?? true),
                ),
                TextFormField(
                  initialValue: notesText,
                  maxLines: 3,
                  onChanged: (v) => notesText = v,
                  decoration: const InputDecoration(
                    labelText: 'Response Notes (required to resolve)',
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
      await _service.updateSupportRequest(
        requestId: item.id,
        status: selectedStatus,
        assignToSelf: assignSelf,
        responseNotes: notes,
      );
      await _load();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text(e.toString())));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Container(
          width: double.infinity,
          color: AppColors.surface,
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
          child: Wrap(
            spacing: 8,
            runSpacing: 8,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              for (final f in const [
                ('', 'All'),
                ('open', 'Open'),
                ('in_progress', 'In Progress'),
                ('resolved', 'Resolved'),
              ])
                ChoiceChip(
                  label: Text(f.$2),
                  selected: _statusFilter == f.$1,
                  onSelected: (_) {
                    setState(() => _statusFilter = f.$1);
                    _load();
                  },
                ),
              IconButton(
                onPressed: _loading ? null : _load,
                icon: const Icon(Icons.refresh_rounded),
                tooltip: 'Refresh',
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
              : _items.isEmpty
              ? const AppEmptyState(
                  icon: Icons.mark_chat_read_outlined,
                  title: 'Support Inbox Clear',
                  subtitle:
                      'No System Admin escalations match the current filter.',
                )
              : RefreshIndicator(
                  onRefresh: _load,
                  child: ListView.separated(
                    padding: const EdgeInsets.all(16),
                    itemCount: _items.length,
                    separatorBuilder: (_, _) => const SizedBox(height: 10),
                    itemBuilder: (_, index) {
                      final item = _items[index];
                      return Card(
                        child: ListTile(
                          contentPadding: const EdgeInsets.all(14),
                          onTap: () => _respondDialog(item),
                          title: Row(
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
                          subtitle: Padding(
                            padding: const EdgeInsets.only(top: 6),
                            child: Text(
                              'From: ${item.submittedByName} (${item.submittedByEmail}) · Priority: ${item.priority}\n'
                              '${item.description}'
                              '${item.responseNotes != null ? "\nResponse: ${item.responseNotes}" : ""}',
                            ),
                          ),
                        ),
                      );
                    },
                  ),
                ),
        ),
      ],
    );
  }
}
