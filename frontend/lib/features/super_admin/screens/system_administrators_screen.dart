import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_dropdown_field.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../../shared/widgets/app_text_field.dart';
import '../../admin/models/admin_model.dart';
import '../../admin/widgets/admin_status_badge.dart';
import '../models/system_admin_model.dart';
import '../services/admin_management_api_service.dart';
import '../utils/format.dart';

/// Super Admin section for creating, editing, recovering, and soft-deleting
/// System Administrator accounts through the authenticated Python backend.
class SystemAdministratorsScreen extends StatefulWidget {
  const SystemAdministratorsScreen({super.key, this.service});

  final AdminManagementApiService? service;

  @override
  State<SystemAdministratorsScreen> createState() =>
      _SystemAdministratorsScreenState();
}

class _SystemAdministratorsScreenState
    extends State<SystemAdministratorsScreen> {
  late final AdminManagementApiService _service =
      widget.service ?? AdminManagementApiService();
  final _searchController = TextEditingController();

  SystemAdminPage? _page;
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
      final page = await _service.listAdministrators(
        page: reset ? 1 : ((_page?.page ?? 0) + 1),
        search: appliedSearch,
      );
      if (!mounted || requestId != _requestId) return;
      setState(() {
        _search = appliedSearch;
        _page = reset || _page == null
            ? page
            : SystemAdminPage(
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

  Future<void> _openCreate() async {
    final result = await showDialog<AdminProvisionResult>(
      context: context,
      builder: (_) => _CreateAdminDialog(service: _service),
    );
    if (!mounted || result == null) return;
    await _load();
    if (!mounted) return;
    await showDialog<void>(
      context: context,
      builder: (_) => _SecureLinkDialog(
        title: 'System Administrator Provisioned',
        message: result.message,
        link: result.setupLink,
        linkLabel: 'Password setup link',
      ),
    );
  }

  Future<void> _openDetails(SystemAdminAccount account) async {
    await showDialog<void>(
      context: context,
      builder: (_) => _AdminDetailsDialog(account: account),
    );
  }

  Future<void> _openEdit(SystemAdminAccount account) async {
    final updated = await showDialog<SystemAdminAccount>(
      context: context,
      builder: (_) => _EditAdminDialog(service: _service, account: account),
    );
    if (!mounted || updated == null) return;
    await _load();
    if (!mounted) return;
    _showMessage('${updated.fullName} was updated.');
  }

  Future<void> _recover(SystemAdminAccount account) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        backgroundColor: AppColors.surface,
        title: const Text('Initiate Account Recovery'),
        content: Text(
          'Generate a single-use password recovery link for '
          '${account.email}?\n\n'
          'Handaan never displays or stores existing passwords. The configured '
          'identity provider issues and validates the link.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          ElevatedButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Generate Link'),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;

    try {
      final result = await _withProgress(
        () => _service.initiateRecovery(account.id),
      );
      if (!mounted || result == null) return;
      await showDialog<void>(
        context: context,
        builder: (_) => _SecureLinkDialog(
          title: 'Recovery Link Generated',
          message: result.message,
          link: result.recoveryLink,
          linkLabel: 'Password recovery link',
        ),
      );
    } catch (error) {
      if (!mounted) return;
      _showMessage('Recovery failed: $error', isError: true);
    }
  }

  Future<void> _softDelete(SystemAdminAccount account) async {
    final reason = await showDialog<String>(
      context: context,
      builder: (_) => _SoftDeleteDialog(account: account),
    );
    if (reason == null || !mounted) return;

    try {
      await _withProgress(
        () => _service.softDeleteSystemAdmin(
          administratorId: account.id,
          reason: reason,
        ),
      );
      if (!mounted) return;
      await _load();
      if (!mounted) return;
      _showMessage('${account.fullName} was soft-deleted. History preserved.');
    } catch (error) {
      if (!mounted) return;
      _showMessage('Soft delete failed: $error', isError: true);
    }
  }

  Future<T?> _withProgress<T>(Future<T> Function() task) async {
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
              Text('Contacting the backend…'),
            ],
          ),
        ),
      ),
    );
    try {
      final result = await task();
      if (mounted) Navigator.of(context, rootNavigator: true).pop();
      return result;
    } catch (_) {
      if (mounted) Navigator.of(context, rootNavigator: true).pop();
      rethrow;
    }
  }

  void _showMessage(String message, {bool isError = false}) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(message),
        backgroundColor: isError ? AppColors.error : AppColors.primary,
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
          _SectionHeader(
            title: 'System Administrator Accounts',
            subtitle:
                'Provision backend-authorized administrator identities. '
                'Passwords are created only through the identity provider.',
            actions: [
              FilledButton.icon(
                onPressed: _openCreate,
                icon: const Icon(Icons.person_add_alt_1_rounded, size: 18),
                label: const Text('New System Administrator'),
              ),
            ],
          ),
          const SizedBox(height: 16),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(14),
              child: Row(
                children: [
                  Expanded(
                    child: TextField(
                      controller: _searchController,
                      textInputAction: TextInputAction.search,
                      onSubmitted: (value) => _load(search: value.trim()),
                      decoration: InputDecoration(
                        hintText: 'Search by name, email, or username',
                        prefixIcon: const Icon(Icons.search_rounded),
                        suffixIcon: _searchController.text.isNotEmpty
                            ? IconButton(
                                tooltip: 'Clear search',
                                icon: const Icon(Icons.clear_rounded, size: 18),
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
            const _EmptyState(
              icon: Icons.manage_accounts_outlined,
              message: 'No System Administrator accounts match this view.',
            )
          else ...[
            Row(
              children: [
                Text(
                  '${page.total} account${page.total == 1 ? '' : 's'}',
                  style: const TextStyle(
                    fontSize: 12.5,
                    fontWeight: FontWeight.w700,
                    color: AppColors.textSecondary,
                  ),
                ),
                const Spacer(),
                if (_search.isNotEmpty)
                  Text(
                    'Filter: "$_search"',
                    style: const TextStyle(
                      fontSize: 12,
                      color: AppColors.textMuted,
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 10),
            ...page.items.map(
              (account) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: _AdminAccountCard(
                  account: account,
                  onView: () => _openDetails(account),
                  onEdit: () => _openEdit(account),
                  onRecover: () => _recover(account),
                  onSoftDelete: () => _softDelete(account),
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

class _AdminAccountCard extends StatelessWidget {
  const _AdminAccountCard({
    required this.account,
    required this.onView,
    required this.onEdit,
    required this.onRecover,
    required this.onSoftDelete,
  });

  final SystemAdminAccount account;
  final VoidCallback onView;
  final VoidCallback onEdit;
  final VoidCallback onRecover;
  final VoidCallback onSoftDelete;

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
                  backgroundColor: AppColors.primaryLight,
                  child: Text(
                    _initials(account),
                    style: const TextStyle(
                      color: AppColors.primary,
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
                        account.fullName.isEmpty
                            ? account.email
                            : account.fullName,
                        style: const TextStyle(
                          fontSize: 15.5,
                          fontWeight: FontWeight.w700,
                          color: AppColors.textPrimary,
                        ),
                      ),
                      const SizedBox(height: 2),
                      Text(
                        account.email,
                        style: const TextStyle(
                          fontSize: 13,
                          color: AppColors.textSecondary,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 8),
                AdminStatusBadge(status: account.accountStatus.value),
              ],
            ),
            const SizedBox(height: 12),
            Wrap(
              spacing: 18,
              runSpacing: 8,
              children: [
                _Meta(label: 'Username', value: '@${account.username}'),
                _Meta(
                  label: 'Contact',
                  value: account.contactNumber?.isNotEmpty == true
                      ? account.contactNumber!
                      : 'Not provided',
                ),
                _Meta(label: 'Role', value: account.role.label),
                _Meta(
                  label: 'Updated',
                  value: formatDateTime(account.updatedAt),
                ),
              ],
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
                  onPressed: onEdit,
                  icon: const Icon(Icons.edit_outlined, size: 17),
                  label: const Text('Edit'),
                ),
                OutlinedButton.icon(
                  onPressed: onRecover,
                  icon: const Icon(Icons.key_rounded, size: 17),
                  label: const Text('Recovery'),
                ),
                OutlinedButton.icon(
                  onPressed: onSoftDelete,
                  style: OutlinedButton.styleFrom(
                    foregroundColor: AppColors.error,
                  ),
                  icon: const Icon(Icons.delete_outline_rounded, size: 17),
                  label: const Text('Soft Delete'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  String _initials(SystemAdminAccount account) {
    final first = account.firstName.isNotEmpty ? account.firstName[0] : '';
    final last = account.lastName.isNotEmpty ? account.lastName[0] : '';
    final initials = '$first$last'.trim();
    return initials.isEmpty ? 'A' : initials.toUpperCase();
  }
}

class _CreateAdminDialog extends StatefulWidget {
  const _CreateAdminDialog({required this.service});

  final AdminManagementApiService service;

  @override
  State<_CreateAdminDialog> createState() => _CreateAdminDialogState();
}

class _CreateAdminDialogState extends State<_CreateAdminDialog> {
  final _formKey = GlobalKey<FormState>();
  final _firstName = TextEditingController();
  final _lastName = TextEditingController();
  final _email = TextEditingController();
  final _username = TextEditingController();
  final _contact = TextEditingController();
  AdminStatus _status = AdminStatus.active;
  bool _submitting = false;
  String? _error;

  @override
  void dispose() {
    _firstName.dispose();
    _lastName.dispose();
    _email.dispose();
    _username.dispose();
    _contact.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate() || _submitting) return;
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final result = await widget.service.createSystemAdmin(
        firstName: _firstName.text,
        lastName: _lastName.text,
        email: _email.text,
        username: _username.text,
        contactNumber: _contact.text,
        accountStatus: _status,
      );
      if (!mounted) return;
      Navigator.pop(context, result);
    } catch (error) {
      if (!mounted) return;
      setState(() => _error = error.toString());
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      backgroundColor: AppColors.surface,
      title: const Text('New System Administrator'),
      content: SizedBox(
        width: 520,
        child: SingleChildScrollView(
          child: Form(
            key: _formKey,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Text(
                  'The backend creates the identity without a password and asks '
                  'the identity provider for a single-use setup link.',
                  style: TextStyle(
                    fontSize: 12.5,
                    color: AppColors.textSecondary,
                  ),
                ),
                const SizedBox(height: 16),
                Row(
                  children: [
                    Expanded(
                      child: AppTextField(
                        label: 'First Name',
                        controller: _firstName,
                        textInputAction: TextInputAction.next,
                        validator: (value) =>
                            (value == null || value.trim().isEmpty)
                            ? 'First name is required.'
                            : null,
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: AppTextField(
                        label: 'Last Name',
                        controller: _lastName,
                        textInputAction: TextInputAction.next,
                        validator: (value) =>
                            (value == null || value.trim().isEmpty)
                            ? 'Last name is required.'
                            : null,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                AppTextField(
                  label: 'Email',
                  controller: _email,
                  keyboardType: TextInputType.emailAddress,
                  textInputAction: TextInputAction.next,
                  validator: _validateEmail,
                ),
                const SizedBox(height: 12),
                AppTextField(
                  label: 'Username',
                  controller: _username,
                  textInputAction: TextInputAction.next,
                  hint: 'Letters, numbers, dots, underscores, hyphens (3–50)',
                  validator: (value) {
                    final text = value?.trim() ?? '';
                    if (!RegExp(r'^[a-zA-Z0-9._-]{3,50}$').hasMatch(text)) {
                      return 'Enter 3–50 valid username characters.';
                    }
                    return null;
                  },
                ),
                const SizedBox(height: 12),
                AppTextField(
                  label: 'Contact Number',
                  controller: _contact,
                  keyboardType: TextInputType.phone,
                  textInputAction: TextInputAction.done,
                  validator: (value) {
                    final text = value?.trim() ?? '';
                    if (text.length < 5 || text.length > 30) {
                      return 'Enter a valid contact number.';
                    }
                    return null;
                  },
                ),
                const SizedBox(height: 12),
                AppDropdownField<AdminStatus>(
                  label: 'Account Status',
                  items: AdminStatus.values,
                  value: _status,
                  itemLabelBuilder: (status) => status.label,
                  onChanged: (value) {
                    if (value != null) setState(() => _status = value);
                  },
                ),
                if (_error != null) ...[
                  const SizedBox(height: 12),
                  AppErrorBanner(message: _error!),
                ],
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _submitting ? null : () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _submitting ? null : _submit,
          child: Text(_submitting ? 'Provisioning…' : 'Create Account'),
        ),
      ],
    );
  }
}

class _EditAdminDialog extends StatefulWidget {
  const _EditAdminDialog({required this.service, required this.account});

  final AdminManagementApiService service;
  final SystemAdminAccount account;

  @override
  State<_EditAdminDialog> createState() => _EditAdminDialogState();
}

class _EditAdminDialogState extends State<_EditAdminDialog> {
  final _formKey = GlobalKey<FormState>();
  late final _firstName = TextEditingController(text: widget.account.firstName);
  late final _lastName = TextEditingController(text: widget.account.lastName);
  late final _contact = TextEditingController(
    text: widget.account.contactNumber ?? '',
  );
  late AdminStatus _status = widget.account.accountStatus;
  bool _submitting = false;
  String? _error;

  @override
  void dispose() {
    _firstName.dispose();
    _lastName.dispose();
    _contact.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate() || _submitting) return;
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final updated = await widget.service.updateSystemAdmin(
        administratorId: widget.account.id,
        firstName: _firstName.text,
        lastName: _lastName.text,
        contactNumber: _contact.text,
        accountStatus: _status,
      );
      if (!mounted) return;
      Navigator.pop(context, updated);
    } catch (error) {
      if (!mounted) return;
      setState(() => _error = error.toString());
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      backgroundColor: AppColors.surface,
      title: const Text('Edit System Administrator'),
      content: SizedBox(
        width: 520,
        child: SingleChildScrollView(
          child: Form(
            key: _formKey,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: AppColors.primaryLight,
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '${widget.account.email} · @${widget.account.username}',
                        style: const TextStyle(
                          fontSize: 12.5,
                          fontWeight: FontWeight.w700,
                          color: AppColors.primary,
                        ),
                      ),
                      const SizedBox(height: 3),
                      const Text(
                        'Email, username, role, and identifiers are protected and '
                        'cannot be edited here.',
                        style: TextStyle(
                          fontSize: 11.5,
                          color: AppColors.textSecondary,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 14),
                Row(
                  children: [
                    Expanded(
                      child: AppTextField(
                        label: 'First Name',
                        controller: _firstName,
                        validator: (value) =>
                            (value == null || value.trim().isEmpty)
                            ? 'First name is required.'
                            : null,
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: AppTextField(
                        label: 'Last Name',
                        controller: _lastName,
                        validator: (value) =>
                            (value == null || value.trim().isEmpty)
                            ? 'Last name is required.'
                            : null,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                AppTextField(
                  label: 'Contact Number',
                  controller: _contact,
                  keyboardType: TextInputType.phone,
                  validator: (value) {
                    final text = value?.trim() ?? '';
                    if (text.length < 5 || text.length > 30) {
                      return 'Enter a valid contact number.';
                    }
                    return null;
                  },
                ),
                const SizedBox(height: 12),
                AppDropdownField<AdminStatus>(
                  label: 'Account Status',
                  items: AdminStatus.values,
                  value: _status,
                  itemLabelBuilder: (status) => status.label,
                  onChanged: (value) {
                    if (value != null) setState(() => _status = value);
                  },
                ),
                if (_error != null) ...[
                  const SizedBox(height: 12),
                  AppErrorBanner(message: _error!),
                ],
              ],
            ),
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: _submitting ? null : () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _submitting ? null : _submit,
          child: Text(_submitting ? 'Saving…' : 'Save Changes'),
        ),
      ],
    );
  }
}

class _SoftDeleteDialog extends StatefulWidget {
  const _SoftDeleteDialog({required this.account});

  final SystemAdminAccount account;

  @override
  State<_SoftDeleteDialog> createState() => _SoftDeleteDialogState();
}

class _SoftDeleteDialogState extends State<_SoftDeleteDialog> {
  final _reason = TextEditingController();
  final _formKey = GlobalKey<FormState>();

  @override
  void dispose() {
    _reason.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      backgroundColor: AppColors.surface,
      title: const Text('Soft Delete Administrator'),
      content: SizedBox(
        width: 480,
        child: Form(
          key: _formKey,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: AppColors.errorLight,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Text(
                  '${widget.account.fullName} (${widget.account.email}) will '
                  'immediately lose privileged access. The account record, '
                  'history, and audit evidence are preserved and can be restored.',
                  style: const TextStyle(
                    fontSize: 12.5,
                    color: AppColors.error,
                  ),
                ),
              ),
              const SizedBox(height: 14),
              AppTextField(
                label: 'Reason (required)',
                hint: 'Describe why this account is being soft-deleted',
                controller: _reason,
                maxLines: 3,
                validator: (value) {
                  final text = value?.trim() ?? '';
                  if (text.length < 5) {
                    return 'Provide a reason of at least 5 characters.';
                  }
                  return null;
                },
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          style: ElevatedButton.styleFrom(backgroundColor: AppColors.error),
          onPressed: () {
            if (_formKey.currentState!.validate()) {
              Navigator.pop(context, _reason.text.trim());
            }
          },
          child: const Text('Soft Delete Account'),
        ),
      ],
    );
  }
}

class _SecureLinkDialog extends StatelessWidget {
  const _SecureLinkDialog({
    required this.title,
    required this.message,
    required this.linkLabel,
    this.link,
  });

  final String title;
  final String message;
  final String linkLabel;
  final String? link;

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      backgroundColor: AppColors.surface,
      title: Text(title),
      content: SizedBox(
        width: 520,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              message,
              style: const TextStyle(
                fontSize: 13,
                color: AppColors.textSecondary,
              ),
            ),
            if (link != null && link!.isNotEmpty) ...[
              const SizedBox(height: 14),
              Text(
                linkLabel,
                style: const TextStyle(
                  fontSize: 12,
                  fontWeight: FontWeight.w700,
                  color: AppColors.textPrimary,
                ),
              ),
              const SizedBox(height: 6),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: AppColors.background,
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: AppColors.border),
                ),
                child: SelectableText(
                  link!,
                  style: const TextStyle(
                    fontSize: 12,
                    fontFamily: 'monospace',
                    color: AppColors.textPrimary,
                  ),
                ),
              ),
            ],
            const SizedBox(height: 14),
            Container(
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(
                color: AppColors.warningLight,
                borderRadius: BorderRadius.circular(10),
              ),
              child: const Text(
                'This link grants access to the account. Share it only through a '
                'secure channel. It is intentionally excluded from audit metadata.',
                style: TextStyle(fontSize: 11.5, color: AppColors.warning),
              ),
            ),
          ],
        ),
      ),
      actions: [
        if (link != null && link!.isNotEmpty)
          TextButton.icon(
            onPressed: () async {
              await Clipboard.setData(ClipboardData(text: link!));
              if (!context.mounted) return;
              ScaffoldMessenger.of(context).showSnackBar(
                const SnackBar(content: Text('Link copied to clipboard.')),
              );
            },
            icon: const Icon(Icons.copy_rounded, size: 16),
            label: const Text('Copy Link'),
          ),
        ElevatedButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Done'),
        ),
      ],
    );
  }
}

class _SectionHeader extends StatelessWidget {
  const _SectionHeader({
    required this.title,
    required this.subtitle,
    this.actions = const [],
  });

  final String title;
  final String subtitle;
  final List<Widget> actions;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(18),
        child: Wrap(
          spacing: 16,
          runSpacing: 14,
          crossAxisAlignment: WrapCrossAlignment.center,
          alignment: WrapAlignment.spaceBetween,
          children: [
            SizedBox(
              width: 520,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    title,
                    style: const TextStyle(
                      fontSize: 18,
                      fontWeight: FontWeight.w800,
                      color: AppColors.textPrimary,
                      letterSpacing: -0.2,
                    ),
                  ),
                  const SizedBox(height: 5),
                  Text(
                    subtitle,
                    style: const TextStyle(
                      fontSize: 12.5,
                      height: 1.4,
                      color: AppColors.textSecondary,
                    ),
                  ),
                ],
              ),
            ),
            Wrap(spacing: 8, children: actions),
          ],
        ),
      ),
    );
  }
}

class _AdminDetailsDialog extends StatelessWidget {
  const _AdminDetailsDialog({required this.account});

  final SystemAdminAccount account;

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      backgroundColor: AppColors.surface,
      title: const Text('Administrator Details'),
      content: SizedBox(
        width: 500,
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _DetailRow(label: 'Full Name', value: account.fullName),
              _DetailRow(label: 'Email', value: account.email),
              _DetailRow(label: 'Username', value: '@${account.username}'),
              _DetailRow(
                label: 'Contact Number',
                value: account.contactNumber?.isNotEmpty == true
                    ? account.contactNumber!
                    : 'Not provided',
              ),
              _DetailRow(label: 'Role', value: account.role.label),
              _DetailRow(
                label: 'Account Status',
                value: account.accountStatus.label,
              ),
              _DetailRow(
                label: 'Created At',
                value: formatDateTime(account.createdAt),
              ),
              _DetailRow(
                label: 'Updated At',
                value: formatDateTime(account.updatedAt),
              ),
              if (account.createdBy != null)
                _DetailRow(label: 'Created By', value: account.createdBy!),
              if (account.lastModifiedBy != null)
                _DetailRow(
                  label: 'Last Modified By',
                  value: account.lastModifiedBy!,
                ),
              const SizedBox(height: 6),
              SelectableText(
                'Admin ID: ${account.id}\nUser ID: ${account.userId}',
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
    );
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

class _EmptyState extends StatelessWidget {
  const _EmptyState({required this.icon, required this.message});

  final IconData icon;
  final String message;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 48, horizontal: 20),
        child: Column(
          children: [
            Icon(icon, size: 38, color: AppColors.textMuted),
            const SizedBox(height: 10),
            Text(
              message,
              textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 13, color: AppColors.textMuted),
            ),
          ],
        ),
      ),
    );
  }
}

String? _validateEmail(String? value) {
  final text = value?.trim() ?? '';
  final pattern = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');
  if (!pattern.hasMatch(text)) return 'Enter a valid email address.';
  return null;
}
