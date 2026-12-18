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

/// System Admin Customer Account Management & Restriction/Recovery console.
class AdminCustomersScreen extends StatefulWidget {
  const AdminCustomersScreen({
    super.key,
    this.serviceOverride,
    this.adminOverride,
  });

  final SystemAdminApiService? serviceOverride;
  final AdminAccount? adminOverride;

  @override
  State<AdminCustomersScreen> createState() => _AdminCustomersScreenState();
}

class _AdminCustomersScreenState extends State<AdminCustomersScreen> {
  late final SystemAdminApiService _service =
      widget.serviceOverride ?? SystemAdminApiService();

  final _searchController = TextEditingController();
  String _statusFilter = '';
  bool _loading = true;
  String? _error;
  List<AdminCustomerSummary> _items = const [];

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

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final page = await _service.listCustomers(
        search: _searchController.text,
        accountStatus: _statusFilter.isEmpty ? null : _statusFilter,
      );
      if (!mounted) return;
      setState(() => _items = page.items);
    } catch (e) {
      if (!mounted) return;
      setState(() => _error = formatAdminActionError(e));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _openCustomerDetail(AdminCustomerSummary summary) async {
    showDialog<void>(
      context: context,
      barrierDismissible: false,
      builder: (_) => const Center(child: CircularProgressIndicator()),
    );
    late final AdminCustomerDetail detail;
    try {
      detail = await _service.getCustomerDetail(summary.userId);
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
      builder: (sheetCtx) => _CustomerDetailSheet(
        detail: detail,
        service: _service,
        onChanged: _load,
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
            title: 'Customer Management',
            activeItemId: 'admin_customers',
          );
        }

        return Scaffold(
          appBar: AdminAppBar(
            title: 'Customer Management',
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
            currentRoute: 'admin_customers',
          ),
          body: Column(
            children: [
              Container(
                color: AppColors.surface,
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 12),
                child: Column(
                  children: [
                    TextField(
                      controller: _searchController,
                      onSubmitted: (_) => _load(),
                      decoration: InputDecoration(
                        hintText: 'Search customer by name, email, or username',
                        prefixIcon: const Icon(Icons.search_rounded),
                        suffixIcon: IconButton(
                          tooltip: 'Search',
                          icon: const Icon(Icons.arrow_forward_rounded),
                          onPressed: _load,
                        ),
                      ),
                    ),
                    const SizedBox(height: 10),
                    SingleChildScrollView(
                      scrollDirection: Axis.horizontal,
                      child: Row(
                        children: [
                          for (final filter in const [
                            ('', 'All'),
                            ('active', 'Active'),
                            ('unverified', 'Unverified'),
                            ('suspended', 'Suspended'),
                          ])
                            Padding(
                              padding: const EdgeInsets.only(right: 8),
                              child: ChoiceChip(
                                label: Text(filter.$2),
                                selected: _statusFilter == filter.$1,
                                onSelected: (_) {
                                  setState(() => _statusFilter = filter.$1);
                                  _load();
                                },
                              ),
                            ),
                        ],
                      ),
                    ),
                  ],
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
                                    icon: Icons.people_outline_rounded,
                                    title: 'No Customers Found',
                                    subtitle:
                                        'No customer accounts match the current search or filter.',
                                  ),
                                ],
                              )
                            : ListView.separated(
                                padding: const EdgeInsets.all(16),
                                itemCount: _items.length,
                                separatorBuilder: (_, _) =>
                                    const SizedBox(height: 10),
                                itemBuilder: (context, index) {
                                  final c = _items[index];
                                  return Card(
                                    child: ListTile(
                                      contentPadding: const EdgeInsets.all(14),
                                      onTap: () => _openCustomerDetail(c),
                                      title: Row(
                                        children: [
                                          Expanded(
                                            child: Text(
                                              c.fullName.isNotEmpty
                                                  ? c.fullName
                                                  : c.username,
                                              style: const TextStyle(
                                                fontWeight: FontWeight.w700,
                                              ),
                                            ),
                                          ),
                                          AppStatusBadge.fromStatus(
                                            c.accountStatus,
                                          ),
                                        ],
                                      ),
                                      subtitle: Padding(
                                        padding: const EdgeInsets.only(top: 6),
                                        child: Column(
                                          crossAxisAlignment:
                                              CrossAxisAlignment.start,
                                          children: [
                                            Text(
                                              '${c.email} · @${c.username}',
                                            ),
                                            const SizedBox(height: 4),
                                            Wrap(
                                              spacing: 10,
                                              children: [
                                                Text(
                                                  'KYC: ${c.verificationStatus}',
                                                  style: const TextStyle(
                                                    fontSize: 12,
                                                    color: AppColors
                                                        .textSecondary,
                                                  ),
                                                ),
                                                Text(
                                                  'Bookings: ${c.bookingsCount}',
                                                  style: const TextStyle(
                                                    fontSize: 12,
                                                    color: AppColors
                                                        .textSecondary,
                                                  ),
                                                ),
                                                if (c.activeRestrictionsCount >
                                                    0)
                                                  Text(
                                                    '${c.activeRestrictionsCount} active restriction(s)',
                                                    style: const TextStyle(
                                                      fontSize: 12,
                                                      color: AppColors.error,
                                                      fontWeight:
                                                          FontWeight.w600,
                                                    ),
                                                  ),
                                              ],
                                            ),
                                          ],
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

class _CustomerDetailSheet extends StatefulWidget {
  const _CustomerDetailSheet({
    required this.detail,
    required this.service,
    required this.onChanged,
  });

  final AdminCustomerDetail detail;
  final SystemAdminApiService service;
  final Future<void> Function() onChanged;

  @override
  State<_CustomerDetailSheet> createState() => _CustomerDetailSheetState();
}

class _CustomerDetailSheetState extends State<_CustomerDetailSheet> {
  late AdminCustomerDetail _detail = widget.detail;
  bool _busy = false;

  Future<void> _reloadDetail() async {
    final fresh = await widget.service.getCustomerDetail(_detail.userId);
    if (!mounted) return;
    setState(() => _detail = fresh);
    await widget.onChanged();
  }

  Future<void> _triggerPasswordReset() async {
    final ok = await confirmAdminReviewAction(
      context,
      title: 'Send Password Reset Email?',
      message:
          'Handaan will trigger a secure Firebase password-reset email for ${_detail.email}. Passwords are never visible to administrators.',
      confirmLabel: 'Send Reset Email',
    );
    if (!ok) return;

    setState(() => _busy = true);
    try {
      final msg = await widget.service.triggerCustomerRecovery(_detail.userId);
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(msg)));
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(SnackBar(content: Text(formatAdminActionError(e))));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _showIssueRestrictionDialog() async {
    String selectedType = 'suspension';
    String reasonText = '';
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          backgroundColor: AppColors.surface,
          title: const Text('Issue Account Restriction'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButtonFormField<String>(
                  initialValue: selectedType,
                  decoration: const InputDecoration(
                    labelText: 'Restriction Type',
                  ),
                  items: const [
                    DropdownMenuItem(value: 'warning', child: Text('Warning')),
                    DropdownMenuItem(
                      value: 'booking_hold',
                      child: Text('Booking Hold'),
                    ),
                    DropdownMenuItem(
                      value: 'suspension',
                      child: Text('Suspension'),
                    ),
                    DropdownMenuItem(
                      value: 'permanent_ban',
                      child: Text('Permanent Ban'),
                    ),
                  ],
                  onChanged: (v) {
                    if (v != null) setDialogState(() => selectedType = v);
                  },
                ),
                const SizedBox(height: 12),
                TextField(
                  maxLines: 3,
                  onChanged: (v) => reasonText = v,
                  decoration: const InputDecoration(
                    labelText: 'Reason',
                    hintText: 'Provide clear justification...',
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
              child: const Text('Submit'),
            ),
          ],
        ),
      ),
    );
    final reason = reasonText.trim();
    if (ok != true || reason.isEmpty) return;

    setState(() => _busy = true);
    try {
      await widget.service.issueCustomerRestriction(
        userId: _detail.userId,
        restrictionType: selectedType,
        reason: reason,
      );
      await _reloadDetail();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text(formatAdminActionError(e))));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _liftRestriction(AccountRestrictionItem item) async {
    String reasonText = '';
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        backgroundColor: AppColors.surface,
        title: const Text('Lift Account Restriction'),
        content: TextField(
          maxLines: 2,
          onChanged: (v) => reasonText = v,
          decoration: const InputDecoration(
            labelText: 'Reason for lifting restriction',
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Lift'),
          ),
        ],
      ),
    );
    final reason = reasonText.trim();
    if (ok != true || reason.isEmpty) return;

    setState(() => _busy = true);
    try {
      await widget.service.liftCustomerRestriction(
        userId: _detail.userId,
        restrictionId: item.id,
        reason: reason,
      );
      await _reloadDetail();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(
          context,
        ).showSnackBar(SnackBar(content: Text(formatAdminActionError(e))));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return DraggableScrollableSheet(
      expand: false,
      initialChildSize: 0.78,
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
                      _detail.fullName.isNotEmpty
                          ? _detail.fullName
                          : _detail.username,
                      style: const TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    Text(
                      '${_detail.email} · @${_detail.username}',
                      style: const TextStyle(
                        fontSize: 13,
                        color: AppColors.textSecondary,
                      ),
                    ),
                  ],
                ),
              ),
              AppStatusBadge.fromStatus(_detail.accountStatus),
            ],
          ),
          const SizedBox(height: 14),
          Wrap(
            spacing: 12,
            runSpacing: 8,
            children: [
              Chip(label: Text('KYC: ${_detail.verificationStatus}')),
              Chip(label: Text('Bookings: ${_detail.bookingsCount}')),
              Chip(label: Text('Inquiries: ${_detail.inquiriesCount}')),
              if (_detail.isApprovedVendor)
                const Chip(label: Text('Approved Vendor')),
            ],
          ),
          const SizedBox(height: 14),
          Wrap(
            spacing: 10,
            runSpacing: 10,
            children: [
              ElevatedButton.icon(
                onPressed: _busy ? null : _showIssueRestrictionDialog,
                icon: const Icon(Icons.gavel_outlined),
                label: const Text('Issue Restriction'),
              ),
              OutlinedButton.icon(
                onPressed: _busy ? null : _triggerPasswordReset,
                icon: const Icon(Icons.mark_email_read_outlined),
                label: const Text('Send Password Reset'),
              ),
            ],
          ),
          const SizedBox(height: 20),
          const Text(
            'Restrictions & Enforcement History',
            style: TextStyle(fontSize: 14.5, fontWeight: FontWeight.w700),
          ),
          const SizedBox(height: 8),
          if (_detail.restrictions.isEmpty)
            const Text(
              'No restrictions recorded.',
              style: TextStyle(fontSize: 13, color: AppColors.textMuted),
            )
          else
            ..._detail.restrictions.map(
              (r) => Card(
                margin: const EdgeInsets.only(bottom: 8),
                child: ListTile(
                  title: Text('${r.restrictionType} (${r.isActive ? "Active" : "Lifted"})'),
                  subtitle: Text(r.reason),
                  trailing: r.isActive
                      ? TextButton(
                          onPressed: _busy ? null : () => _liftRestriction(r),
                          child: const Text('Lift'),
                        )
                      : null,
                ),
              ),
            ),
        ],
      ),
    );
  }
}
