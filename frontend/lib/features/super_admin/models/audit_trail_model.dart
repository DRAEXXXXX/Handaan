/// Aliases aligned with the Handaan architecture specification.
typedef AuditStatus = AuditEntryStatus;
typedef AuditSeverity = AuditSeverityLevel;
typedef AuditActionType = AuditActionCategory;
typedef AuditTrailModel = AuditTrailEntry;

/// Append-only audit record statuses required by the Super Admin audit trail.
enum AuditEntryStatus {
  attempt('attempt', 'Attempt'),
  success('success', 'Success'),
  failed('failed', 'Failed');

  const AuditEntryStatus(this.value, this.label);
  final String value;
  final String label;

  static AuditEntryStatus? fromString(String? raw) {
    if (raw == null || raw.isEmpty) return null;
    for (final status in AuditEntryStatus.values) {
      if (status.value == raw) return status;
    }
    return null;
  }
}

enum AuditSeverityLevel {
  info('info', 'Info'),
  low('low', 'Low'),
  medium('medium', 'Medium'),
  high('high', 'High'),
  critical('critical', 'Critical');

  const AuditSeverityLevel(this.value, this.label);
  final String value;
  final String label;

  static AuditSeverityLevel? fromString(String? raw) {
    if (raw == null || raw.isEmpty) return null;
    for (final severity in AuditSeverityLevel.values) {
      if (severity.value == raw) return severity;
    }
    return null;
  }
}

enum AuditActionCategory {
  authentication('authentication', 'Authentication'),
  accountManagement('account_management', 'Account Management'),
  accountRecovery('account_recovery', 'Account Recovery'),
  accountVerification('account_verification', 'Account Verification'),
  vendorManagement('vendor_management', 'Vendor Management'),
  serviceManagement('service_management', 'Service Management'),
  eventManagement('event_management', 'Event Management'),
  inquiryManagement('inquiry_management', 'Inquiry Management'),
  quotationManagement('quotation_management', 'Quotation Management'),
  bookingManagement('booking_management', 'Booking Management'),
  paymentManagement('payment_management', 'Payment Management'),
  refundManagement('refund_management', 'Refund Management'),
  payoutManagement('payout_management', 'Payout Management'),
  reviewManagement('review_management', 'Review Management'),
  administrativeAction('administrative_action', 'Administrative Action'),
  systemConfiguration('system_configuration', 'System Configuration'),
  dataAccess('data_access', 'Data Access'),
  other('other', 'Other');

  const AuditActionCategory(this.value, this.label);
  final String value;
  final String label;

  static AuditActionCategory? fromString(String? raw) {
    if (raw == null || raw.isEmpty) return null;
    for (final action in AuditActionCategory.values) {
      if (action.value == raw) return action;
    }
    return null;
  }
}

class ActorRoleOption {
  const ActorRoleOption(this.value, this.label);
  final String value;
  final String label;

  static const options = [
    ActorRoleOption('customer', 'Customer'),
    ActorRoleOption('vendor', 'Vendor'),
    ActorRoleOption('system_admin', 'System Admin'),
    ActorRoleOption('super_admin', 'Super Admin'),
    ActorRoleOption('system', 'System'),
    ActorRoleOption('unknown', 'Unknown'),
  ];

  static String labelFor(String? value) {
    if (value == null) return 'Unknown';
    return options
        .firstWhere(
          (option) => option.value == value,
          orElse: () => ActorRoleOption(value, value),
        )
        .label;
  }
}

class AuditTrailEntry {
  const AuditTrailEntry({
    required this.id,
    required this.userName,
    required this.actorRole,
    required this.dateTime,
    required this.status,
    required this.actionType,
    required this.severity,
    this.userId,
    this.targetEntity,
    this.targetId,
    this.description,
    this.failureReason,
    this.metadata,
    this.correlationId,
  });

  final String id;
  final String? userId;
  final String userName;
  final String actorRole;
  final DateTime dateTime;
  final AuditEntryStatus status;
  final AuditActionCategory actionType;
  final AuditSeverityLevel severity;
  final String? targetEntity;
  final String? targetId;
  final String? description;
  final String? failureReason;
  final Map<String, dynamic>? metadata;
  final String? correlationId;

  factory AuditTrailEntry.fromJson(Map<String, dynamic> json) {
    final rawMetadata = json['metadata'];
    return AuditTrailEntry(
      id: '${json['id'] ?? ''}',
      userId: json['userId'] as String?,
      userName: '${json['userName'] ?? 'Unknown'}',
      actorRole: '${json['actorRole'] ?? 'unknown'}',
      dateTime: _parseDate(json['dateTime']) ?? DateTime.now(),
      status:
          AuditEntryStatus.fromString(json['status'] as String?) ??
          AuditEntryStatus.attempt,
      actionType:
          AuditActionCategory.fromString(json['actionType'] as String?) ??
          AuditActionCategory.other,
      severity:
          AuditSeverityLevel.fromString(json['severity'] as String?) ??
          AuditSeverityLevel.info,
      targetEntity: json['targetEntity'] as String?,
      targetId: json['targetId'] as String?,
      description: json['description'] as String?,
      failureReason: json['failureReason'] as String?,
      metadata: rawMetadata is Map
          ? Map<String, dynamic>.from(rawMetadata)
          : null,
      correlationId: json['correlationId'] as String?,
    );
  }

  factory AuditTrailEntry.fromMap(Map<String, dynamic> map) =>
      AuditTrailEntry.fromJson(map);

  Map<String, dynamic> toJson() {
    return <String, dynamic>{
      'id': id,
      'userId': userId,
      'userName': userName,
      'actorRole': actorRole,
      'dateTime': dateTime.toUtc().toIso8601String(),
      'status': status.value,
      'actionType': actionType.value,
      'severity': severity.value,
      'targetEntity': targetEntity,
      'targetId': targetId,
      'description': description,
      'failureReason': failureReason,
      'metadata': metadata,
      'correlationId': correlationId,
    };
  }

  Map<String, dynamic> toMap() => toJson();

  AuditTrailEntry copyWith({
    String? id,
    String? userId,
    String? userName,
    String? actorRole,
    DateTime? dateTime,
    AuditEntryStatus? status,
    AuditActionCategory? actionType,
    AuditSeverityLevel? severity,
    String? targetEntity,
    String? targetId,
    String? description,
    String? failureReason,
    Map<String, dynamic>? metadata,
    String? correlationId,
  }) {
    return AuditTrailEntry(
      id: id ?? this.id,
      userId: userId ?? this.userId,
      userName: userName ?? this.userName,
      actorRole: actorRole ?? this.actorRole,
      dateTime: dateTime ?? this.dateTime,
      status: status ?? this.status,
      actionType: actionType ?? this.actionType,
      severity: severity ?? this.severity,
      targetEntity: targetEntity ?? this.targetEntity,
      targetId: targetId ?? this.targetId,
      description: description ?? this.description,
      failureReason: failureReason ?? this.failureReason,
      metadata: metadata ?? this.metadata,
      correlationId: correlationId ?? this.correlationId,
    );
  }
}

class AuditTrailPage {
  const AuditTrailPage({
    required this.items,
    required this.page,
    required this.pageSize,
    required this.total,
    required this.hasMore,
  });

  final List<AuditTrailEntry> items;
  final int page;
  final int pageSize;
  final int total;
  final bool hasMore;

  factory AuditTrailPage.fromJson(Map<String, dynamic> json) {
    final raw = (json['items'] as List<dynamic>?) ?? const [];
    return AuditTrailPage(
      items: raw
          .whereType<Map<dynamic, dynamic>>()
          .map(
            (item) => AuditTrailEntry.fromJson(Map<String, dynamic>.from(item)),
          )
          .toList(),
      page: (json['page'] as num?)?.toInt() ?? 1,
      pageSize: (json['pageSize'] as num?)?.toInt() ?? 20,
      total: (json['total'] as num?)?.toInt() ?? 0,
      hasMore: json['hasMore'] as bool? ?? false,
    );
  }
}

/// Immutable filter set used by both the audit screen and deep links from the
/// soft-deleted accounts screen.
class AuditTrailFilter {
  const AuditTrailFilter({
    this.user,
    this.startDate,
    this.endDate,
    this.status,
    this.actionType,
    this.severity,
    this.actorRole,
    this.targetEntity,
    this.targetId,
  });

  final String? user;
  final DateTime? startDate;
  final DateTime? endDate;
  final AuditEntryStatus? status;
  final AuditActionCategory? actionType;
  final AuditSeverityLevel? severity;
  final String? actorRole;
  final String? targetEntity;
  final String? targetId;

  bool get hasFilters =>
      (user?.trim().isNotEmpty ?? false) ||
      startDate != null ||
      endDate != null ||
      status != null ||
      actionType != null ||
      severity != null ||
      actorRole != null ||
      targetEntity != null ||
      targetId != null;

  Map<String, String> toQueryParameters() {
    final params = <String, String>{};
    final trimmedUser = user?.trim();
    if (trimmedUser != null && trimmedUser.isNotEmpty) {
      params['user'] = trimmedUser;
    }
    if (startDate != null) {
      params['startDate'] = startDate!.toUtc().toIso8601String();
    }
    if (endDate != null) {
      params['endDate'] = endDate!.toUtc().toIso8601String();
    }
    if (status != null) params['status'] = status!.value;
    if (actionType != null) params['actionType'] = actionType!.value;
    if (severity != null) params['severity'] = severity!.value;
    if (actorRole != null && actorRole!.isNotEmpty) {
      params['actorRole'] = actorRole!;
    }
    if (targetEntity != null && targetEntity!.isNotEmpty) {
      params['targetEntity'] = targetEntity!;
    }
    if (targetId != null && targetId!.isNotEmpty) {
      params['targetId'] = targetId!;
    }
    return params;
  }
}

DateTime? _parseDate(dynamic value) {
  if (value is! String || value.isEmpty) return null;
  return DateTime.tryParse(value)?.toLocal();
}
