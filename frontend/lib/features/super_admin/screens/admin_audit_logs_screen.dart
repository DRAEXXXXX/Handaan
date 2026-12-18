import 'package:flutter/material.dart';

import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../admin/models/admin_audit_log_model.dart';
import '../../admin/models/admin_model.dart';
import '../../admin/services/admin_service.dart';
import '../../admin/widgets/admin_app_bar.dart';
import '../../admin/widgets/admin_navigation_drawer.dart';

/// Super Admin audit log viewer backed by `getAdminAuditLogs`.
class AdminAuditLogsScreen extends StatefulWidget {
  const AdminAuditLogsScreen({super.key});

  @override
  State<AdminAuditLogsScreen> createState() => _AdminAuditLogsScreenState();
}

class _AdminAuditLogsScreenState extends State<AdminAuditLogsScreen> {
  final _adminService = AdminService();

  bool _loading = true;
  String? _error;
  List<AdminAuditLog> _logs = [];

  @override
  void initState() {
    super.initState();
    _loadLogs();
  }

  Future<void> _loadLogs() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final list = await _adminService.getAdminAuditLogs(limit: 100);
      if (!mounted) return;
      setState(() => _logs = list);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = 'Failed to load audit logs: $e');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final admin = AppSession.instance.currentAdmin;

    return Scaffold(
      appBar: AdminAppBar(
        title: 'Admin Audit Logs',
        role: admin?.role ?? AdminRole.superAdmin,
        actions: [
          IconButton(
            onPressed: _loading ? null : _loadLogs,
            icon: const Icon(Icons.refresh_rounded),
          ),
        ],
      ),
      endDrawer: AdminNavigationDrawer(
        admin: admin,
        currentRoute: 'audit_logs',
        onSignOut: () => AppSession.instance.signOut(),
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
          ? Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Text(
                  _error!,
                  style: const TextStyle(color: AppColors.error),
                ),
              ),
            )
          : _logs.isEmpty
          ? const Center(
              child: Text(
                'No administrative audit records yet.',
                style: TextStyle(color: AppColors.textMuted),
              ),
            )
          : ListView.separated(
              padding: const EdgeInsets.all(16),
              itemCount: _logs.length,
              separatorBuilder: (_, _) => const SizedBox(height: 10),
              itemBuilder: (context, index) {
                final log = _logs[index];
                return Card(
                  child: Padding(
                    padding: const EdgeInsets.all(14),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          log.actionPerformed,
                          style: const TextStyle(
                            fontWeight: FontWeight.w700,
                            color: AppColors.primary,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          'Target: ${log.targetRecordType} (${log.targetRecordId})',
                          style: const TextStyle(fontSize: 13),
                        ),
                        Text(
                          'Transition: ${log.previousStatus} -> ${log.newStatus}',
                          style: const TextStyle(
                            fontSize: 12.5,
                            color: AppColors.textSecondary,
                          ),
                        ),
                        if (log.reason.isNotEmpty)
                          Text(
                            'Reason: ${log.reason}',
                            style: const TextStyle(
                              fontSize: 12.5,
                              color: AppColors.textSecondary,
                            ),
                          ),
                        const SizedBox(height: 4),
                        Text(
                          'Actor: ${log.actingAdminRole} (${log.actingAdminUid})',
                          style: const TextStyle(
                            fontSize: 11.5,
                            color: AppColors.textMuted,
                          ),
                        ),
                      ],
                    ),
                  ),
                );
              },
            ),
    );
  }
}
