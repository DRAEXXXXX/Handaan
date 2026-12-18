import 'dart:convert';

import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../models/audit_trail_model.dart';
import '../services/audit_trail_api_service.dart';
import '../utils/format.dart';
import '../widgets/super_admin_badge.dart';

/// Read-only, filterable, paginated view of the system-wide audit trail.
class AuditTrailScreen extends StatefulWidget {
  const AuditTrailScreen({
    super.key,
    this.initialFilter = const AuditTrailFilter(),
    this.service,
  });

  final AuditTrailFilter initialFilter;
  final AuditTrailApiService? service;

  @override
  State<AuditTrailScreen> createState() => _AuditTrailScreenState();
}

class _AuditTrailScreenState extends State<AuditTrailScreen> {
  late final AuditTrailApiService _service =
      widget.service ?? AuditTrailApiService();
  final _userController = TextEditingController();
  final _scrollController = ScrollController();

  DateTime? _startDate;
  DateTime? _endDate;
  AuditEntryStatus? _status;
  AuditActionCategory? _actionType;
  AuditSeverityLevel? _severity;
  String? _actorRole;
  String? _targetEntity;
  String? _targetId;

  final _entries = <AuditTrailEntry>[];
  int _page = 0;
  int _total = 0;
  bool _hasMore = false;
  bool _loading = true;
  bool _loadingMore = false;
  String? _error;
  int _requestId = 0;

  @override
  void initState() {
    super.initState();
    _userController.text = widget.initialFilter.user ?? '';
    _startDate = widget.initialFilter.startDate;
    _endDate = widget.initialFilter.endDate;
    _status = widget.initialFilter.status;
    _actionType = widget.initialFilter.actionType;
    _severity = widget.initialFilter.severity;
    _actorRole = widget.initialFilter.actorRole;
    _targetEntity = widget.initialFilter.targetEntity;
    _targetId = widget.initialFilter.targetId;
    _scrollController.addListener(_handleScroll);
    _fetch(reset: true);
  }

  @override
  void dispose() {
    _scrollController
      ..removeListener(_handleScroll)
      ..dispose();
    _userController.dispose();
    super.dispose();
  }

  AuditTrailFilter get _filter => AuditTrailFilter(
    user: _userController.text,
    startDate: _startDate,
    endDate: _endDate,
    status: _status,
    actionType: _actionType,
    severity: _severity,
    actorRole: _actorRole,
    targetEntity: _targetEntity,
    targetId: _targetId,
  );

  bool get _hasRelatedRecordFilter =>
      (_targetId?.isNotEmpty ?? false) || (_targetEntity?.isNotEmpty ?? false);

  void _handleScroll() {
    if (!_scrollController.hasClients) return;
    final position = _scrollController.position;
    if (position.pixels >= position.maxScrollExtent - 240) {
      _loadMore();
    }
  }

  Future<void> _loadMore() async {
    if (_loading || _loadingMore || !_hasMore) return;
    await _fetch(reset: false);
  }

  Future<void> _fetch({required bool reset}) async {
    final requestId = ++_requestId;
    setState(() {
      _error = null;
      if (reset) {
        _loading = true;
      } else {
        _loadingMore = true;
      }
    });
    try {
      final page = await _service.query(
        filter: _filter,
        page: reset ? 1 : _page + 1,
      );
      if (!mounted || requestId != _requestId) return;
      setState(() {
        if (reset) {
          _entries
            ..clear()
            ..addAll(page.items);
        } else {
          final known = _entries.map((e) => e.id).toSet();
          _entries.addAll(page.items.where((e) => !known.contains(e.id)));
        }
        _page = page.page;
        _total = page.total;
        _hasMore = page.hasMore;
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

  Future<void> _pickStartDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _startDate ?? DateTime.now(),
      firstDate: DateTime(2020),
      lastDate: DateTime.now().add(const Duration(days: 366)),
      helpText: 'Filter from date',
    );
    if (picked == null) return;
    setState(() {
      _startDate = DateTime(picked.year, picked.month, picked.day);
    });
  }

  Future<void> _pickEndDate() async {
    final picked = await showDatePicker(
      context: context,
      initialDate: _endDate ?? DateTime.now(),
      firstDate: DateTime(2020),
      lastDate: DateTime.now().add(const Duration(days: 366)),
      helpText: 'Filter through date',
    );
    if (picked == null) return;
    setState(() {
      _endDate = DateTime(picked.year, picked.month, picked.day, 23, 59, 59);
    });
  }

  void _resetFilters() {
    _userController.clear();
    setState(() {
      _startDate = null;
      _endDate = null;
      _status = null;
      _actionType = null;
      _severity = null;
      _actorRole = null;
      _targetEntity = null;
      _targetId = null;
    });
    _fetch(reset: true);
  }

  @override
  Widget build(BuildContext context) {
    return RefreshIndicator(
      onRefresh: () => _fetch(reset: true),
      child: ListView(
        controller: _scrollController,
        physics: const AlwaysScrollableScrollPhysics(),
        padding: const EdgeInsets.fromLTRB(20, 18, 20, 28),
        children: [
          Card(
            child: Padding(
              padding: const EdgeInsets.all(18),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'System-Wide Audit Trail',
                              style: TextStyle(
                                fontSize: 18,
                                fontWeight: FontWeight.w800,
                                color: AppColors.textPrimary,
                                letterSpacing: -0.2,
                              ),
                            ),
                            SizedBox(height: 5),
                            Text(
                              'Append-only and read-only. Every attempt, success, '
                              'and failure across customers, vendors, administrators, '
                              'and system processes.',
                              style: TextStyle(
                                fontSize: 12.5,
                                height: 1.4,
                                color: AppColors.textSecondary,
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(width: 12),
                      const SuperAdminBadge(
                        label: 'Immutable',
                        tone: SuperAdminBadgeTone.info,
                        icon: Icons.lock_outline_rounded,
                      ),
                    ],
                  ),
                  if (_hasRelatedRecordFilter) ...[
                    const SizedBox(height: 12),
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(11),
                      decoration: BoxDecoration(
                        color: AppColors.primaryLight,
                        borderRadius: BorderRadius.circular(9),
                      ),
                      child: Row(
                        children: [
                          const Icon(
                            Icons.filter_alt_outlined,
                            size: 16,
                            color: AppColors.primary,
                          ),
                          const SizedBox(width: 7),
                          Expanded(
                            child: Text(
                              'Showing audit records related to '
                              '${_targetEntity ?? 'record'} '
                              '${shortId(_targetId)}',
                              style: const TextStyle(
                                fontSize: 12,
                                color: AppColors.primary,
                                fontWeight: FontWeight.w600,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ],
                  const SizedBox(height: 16),
                  Wrap(
                    spacing: 12,
                    runSpacing: 12,
                    crossAxisAlignment: WrapCrossAlignment.end,
                    children: [
                      SizedBox(
                        width: 240,
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const _FilterLabel('User ID or name'),
                            const SizedBox(height: 6),
                            TextField(
                              controller: _userController,
                              textInputAction: TextInputAction.search,
                              onSubmitted: (_) => _fetch(reset: true),
                              decoration: const InputDecoration(
                                hintText: 'e.g. Super Admin',
                                prefixIcon: Icon(Icons.person_search_outlined),
                              ),
                            ),
                          ],
                        ),
                      ),
                      _DateFilterButton(
                        label: 'From date',
                        value: _startDate,
                        onPressed: _pickStartDate,
                        onClear: _startDate == null
                            ? null
                            : () => setState(() => _startDate = null),
                      ),
                      _DateFilterButton(
                        label: 'To date',
                        value: _endDate,
                        onPressed: _pickEndDate,
                        onClear: _endDate == null
                            ? null
                            : () => setState(() => _endDate = null),
                      ),
                      _FilterDropdown<AuditEntryStatus>(
                        title: 'Status',
                        value: _status,
                        options: [
                          const _FilterOption(null, 'Any status'),
                          ...AuditEntryStatus.values.map(
                            (value) => _FilterOption(value, value.label),
                          ),
                        ],
                        onChanged: (value) => setState(() => _status = value),
                      ),
                      _FilterDropdown<AuditActionCategory>(
                        title: 'Action type',
                        value: _actionType,
                        width: 230,
                        options: [
                          const _FilterOption(null, 'Any action'),
                          ...AuditActionCategory.values.map(
                            (value) => _FilterOption(value, value.label),
                          ),
                        ],
                        onChanged: (value) =>
                            setState(() => _actionType = value),
                      ),
                      _FilterDropdown<AuditSeverityLevel>(
                        title: 'Severity',
                        value: _severity,
                        options: [
                          const _FilterOption(null, 'Any severity'),
                          ...AuditSeverityLevel.values.map(
                            (value) => _FilterOption(value, value.label),
                          ),
                        ],
                        onChanged: (value) => setState(() => _severity = value),
                      ),
                      _FilterDropdown<String>(
                        title: 'Actor role',
                        value: _actorRole,
                        options: [
                          const _FilterOption(null, 'Any role'),
                          ...ActorRoleOption.options.map(
                            (role) => _FilterOption(role.value, role.label),
                          ),
                        ],
                        onChanged: (value) =>
                            setState(() => _actorRole = value),
                      ),
                      FilledButton.icon(
                        onPressed: () => _fetch(reset: true),
                        icon: const Icon(Icons.filter_alt_rounded, size: 18),
                        label: const Text('Apply Filters'),
                      ),
                      TextButton.icon(
                        onPressed: _resetFilters,
                        icon: const Icon(
                          Icons.filter_alt_off_outlined,
                          size: 18,
                        ),
                        label: const Text('Reset'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ),
          if (_error != null) ...[
            const SizedBox(height: 14),
            _AuditError(message: _error!, onRetry: () => _fetch(reset: true)),
          ],
          const SizedBox(height: 14),
          if (_loading)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 60),
              child: Center(child: CircularProgressIndicator()),
            )
          else if (_entries.isEmpty)
            Card(
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  vertical: 48,
                  horizontal: 20,
                ),
                child: Column(
                  children: const [
                    Icon(
                      Icons.history_toggle_off_rounded,
                      size: 38,
                      color: AppColors.textMuted,
                    ),
                    SizedBox(height: 10),
                    Text(
                      'No audit records match these filters.',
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
            Row(
              children: [
                Text(
                  '$_total audit record${_total == 1 ? '' : 's'}',
                  style: const TextStyle(
                    fontSize: 12.5,
                    fontWeight: FontWeight.w700,
                    color: AppColors.textSecondary,
                  ),
                ),
                const Spacer(),
                const Text(
                  'Read-only · backend append-only',
                  style: TextStyle(fontSize: 11.5, color: AppColors.textMuted),
                ),
              ],
            ),
            const SizedBox(height: 10),
            ..._entries.map(
              (entry) => Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: _AuditEntryCard(entry: entry),
              ),
            ),
            if (_hasMore || _loadingMore)
              Padding(
                padding: const EdgeInsets.only(top: 6),
                child: Center(
                  child: _loadingMore
                      ? const SizedBox(
                          width: 22,
                          height: 22,
                          child: CircularProgressIndicator(strokeWidth: 2.4),
                        )
                      : OutlinedButton.icon(
                          onPressed: _loadMore,
                          icon: const Icon(Icons.expand_more_rounded),
                          label: const Text('Load more records'),
                        ),
                ),
              ),
          ],
        ],
      ),
    );
  }
}

class _AuditEntryCard extends StatelessWidget {
  const _AuditEntryCard({required this.entry});

  final AuditTrailEntry entry;

  SuperAdminBadgeTone get _statusTone => switch (entry.status) {
    AuditEntryStatus.success => SuperAdminBadgeTone.success,
    AuditEntryStatus.failed => SuperAdminBadgeTone.error,
    AuditEntryStatus.attempt => SuperAdminBadgeTone.warning,
  };

  SuperAdminBadgeTone get _severityTone => switch (entry.severity) {
    AuditSeverityLevel.info => SuperAdminBadgeTone.neutral,
    AuditSeverityLevel.low => SuperAdminBadgeTone.info,
    AuditSeverityLevel.medium => SuperAdminBadgeTone.warning,
    AuditSeverityLevel.high ||
    AuditSeverityLevel.critical => SuperAdminBadgeTone.error,
  };

  @override
  Widget build(BuildContext context) {
    final metadata = entry.metadata;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Wrap(
              spacing: 8,
              runSpacing: 8,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                SuperAdminBadge(label: entry.status.label, tone: _statusTone),
                SuperAdminBadge(
                  label: entry.actionType.label,
                  tone: SuperAdminBadgeTone.info,
                ),
                SuperAdminBadge(
                  label: entry.severity.label,
                  tone: _severityTone,
                ),
                Text(
                  formatDateTime(entry.dateTime),
                  style: const TextStyle(
                    fontSize: 11.5,
                    color: AppColors.textMuted,
                    fontWeight: FontWeight.w600,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Icon(
                  Icons.person_outline_rounded,
                  size: 16,
                  color: AppColors.textSecondary,
                ),
                const SizedBox(width: 6),
                Expanded(
                  child: Text.rich(
                    TextSpan(
                      children: [
                        TextSpan(
                          text: entry.userName,
                          style: const TextStyle(
                            fontWeight: FontWeight.w700,
                            color: AppColors.textPrimary,
                          ),
                        ),
                        TextSpan(
                          text:
                              '  ·  ${ActorRoleOption.labelFor(entry.actorRole)}',
                          style: const TextStyle(
                            color: AppColors.textSecondary,
                          ),
                        ),
                        if (entry.userId != null && entry.userId!.isNotEmpty)
                          TextSpan(
                            text: '  ·  ${shortId(entry.userId, length: 12)}',
                            style: const TextStyle(
                              color: AppColors.textMuted,
                              fontFamily: 'monospace',
                            ),
                          ),
                      ],
                    ),
                    style: const TextStyle(fontSize: 12.5),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Wrap(
              spacing: 16,
              runSpacing: 6,
              children: [
                if (entry.targetEntity != null)
                  Text(
                    'Target: ${entry.targetEntity}'
                    '${entry.targetId != null ? ' · ${shortId(entry.targetId)}' : ''}',
                    style: const TextStyle(
                      fontSize: 11.5,
                      color: AppColors.textSecondary,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                Text(
                  'Correlation: ${shortId(entry.correlationId, length: 14)}',
                  style: const TextStyle(
                    fontSize: 11.5,
                    color: AppColors.textMuted,
                    fontFamily: 'monospace',
                  ),
                ),
              ],
            ),
            if (entry.description != null && entry.description!.isNotEmpty) ...[
              const SizedBox(height: 9),
              Text(
                entry.description!,
                style: const TextStyle(
                  fontSize: 12.5,
                  height: 1.4,
                  color: AppColors.textPrimary,
                ),
              ),
            ],
            if (entry.failureReason != null &&
                entry.failureReason!.isNotEmpty) ...[
              const SizedBox(height: 9),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: AppColors.errorLight,
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(
                  'Failure: ${entry.failureReason}',
                  style: const TextStyle(fontSize: 12, color: AppColors.error),
                ),
              ),
            ],
            if (metadata != null && metadata.isNotEmpty) ...[
              const SizedBox(height: 8),
              Theme(
                data: Theme.of(context)
                    .copyWith(dividerColor: Colors.transparent),
                child: ExpansionTile(
                  tilePadding: EdgeInsets.zero,
                  childrenPadding: const EdgeInsets.only(bottom: 6),
                  dense: true,
                  title: const Text(
                    'Metadata',
                    style: TextStyle(
                      fontSize: 12,
                      fontWeight: FontWeight.w700,
                      color: AppColors.textSecondary,
                    ),
                  ),
                  children: [
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: AppColors.background,
                        borderRadius: BorderRadius.circular(8),
                        border: Border.all(color: AppColors.border),
                      ),
                      child: SelectableText(
                        const JsonEncoder.withIndent('  ').convert(metadata),
                        style: const TextStyle(
                          fontSize: 11.2,
                          height: 1.35,
                          fontFamily: 'monospace',
                          color: AppColors.textPrimary,
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _FilterOption<T> {
  const _FilterOption(this.value, this.label);
  final T? value;
  final String label;
}

class _FilterDropdown<T> extends StatelessWidget {
  const _FilterDropdown({
    required this.title,
    required this.value,
    required this.options,
    required this.onChanged,
    this.width = 190,
  });

  final String title;
  final T? value;
  final List<_FilterOption<T>> options;
  final ValueChanged<T?> onChanged;
  final double width;

  @override
  Widget build(BuildContext context) {
    final selectedIndex = options.indexWhere((option) => option.value == value);
    final initialIndex = selectedIndex < 0 ? 0 : selectedIndex;
    return SizedBox(
      width: width,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _FilterLabel(title),
          const SizedBox(height: 6),
          DropdownButtonFormField<int>(
            key: ValueKey('$title-${value ?? 'any'}'),
            initialValue: initialIndex,
            isExpanded: true,
            decoration: const InputDecoration(),
            items: [
              for (var index = 0; index < options.length; index++)
                DropdownMenuItem<int>(
                  value: index,
                  child: Text(
                    options[index].label,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontSize: 13),
                  ),
                ),
            ],
            onChanged: (index) {
              if (index == null) return;
              onChanged(options[index].value);
            },
          ),
        ],
      ),
    );
  }
}

class _FilterLabel extends StatelessWidget {
  const _FilterLabel(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    return Text(
      text,
      style: const TextStyle(
        fontSize: 11.5,
        fontWeight: FontWeight.w700,
        color: AppColors.textSecondary,
      ),
    );
  }
}

class _DateFilterButton extends StatelessWidget {
  const _DateFilterButton({
    required this.label,
    required this.value,
    required this.onPressed,
    required this.onClear,
  });

  final String label;
  final DateTime? value;
  final VoidCallback onPressed;
  final VoidCallback? onClear;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      width: 178,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _FilterLabel(label),
          const SizedBox(height: 6),
          InkWell(
            onTap: onPressed,
            borderRadius: BorderRadius.circular(12),
            child: InputDecorator(
              decoration: const InputDecoration(
                suffixIcon: Icon(Icons.calendar_today_outlined, size: 17),
              ),
              child: Text(
                formatDate(value),
                style: TextStyle(
                  fontSize: 13,
                  color: value == null
                      ? AppColors.textMuted
                      : AppColors.textPrimary,
                ),
              ),
            ),
          ),
          if (onClear != null)
            TextButton(
              onPressed: onClear,
              style: TextButton.styleFrom(
                padding: const EdgeInsets.only(top: 2, bottom: 0),
                minimumSize: const Size(0, 26),
                tapTargetSize: MaterialTapTargetSize.shrinkWrap,
              ),
              child: const Text('Clear date', style: TextStyle(fontSize: 11)),
            ),
        ],
      ),
    );
  }
}

class _AuditError extends StatelessWidget {
  const _AuditError({required this.message, required this.onRetry});

  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppColors.errorLight,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: AppColors.error.withValues(alpha: 0.2)),
      ),
      child: Row(
        children: [
          Expanded(
            child: Text(
              message,
              style: const TextStyle(fontSize: 12.5, color: AppColors.error),
            ),
          ),
          TextButton(onPressed: onRetry, child: const Text('Retry')),
        ],
      ),
    );
  }
}
