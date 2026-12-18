import '../../admin/models/admin_model.dart';

/// Alias aligned with the Handaan architecture specification.
typedef SoftDeletedAdminModel = SoftDeletedAdminRecord;

/// Lifecycle of a soft-deletion record. Only [pending] records can be restored.
enum SoftDeletionStatus {
  pending('pending', 'Pending Restore'),
  restored('restored', 'Restored'),
  failed('failed', 'Restore Failed');

  const SoftDeletionStatus(this.value, this.label);
  final String value;
  final String label;

  static SoftDeletionStatus fromString(String? raw) {
    return SoftDeletionStatus.values.firstWhere(
      (status) => status.value == raw,
      orElse: () => SoftDeletionStatus.pending,
    );
  }
}

/// Historical record of a soft-deleted System Administrator.
class SoftDeletedAdminRecord {
  const SoftDeletedAdminRecord({
    required this.id,
    required this.originalAdminId,
    required this.userId,
    required this.firstName,
    required this.lastName,
    required this.email,
    required this.username,
    required this.originalRole,
    required this.deletionDate,
    required this.deletedBy,
    required this.deletionReason,
    required this.previousAccountStatus,
    required this.restorationStatus,
    this.contactNumber,
    this.deletedByName,
    this.restorationDate,
    this.restoredBy,
    this.restoredByName,
  });

  final String id;
  final String originalAdminId;
  final String userId;
  final String firstName;
  final String lastName;
  final String email;
  final String username;
  final String? contactNumber;
  final AdminRole originalRole;
  final DateTime deletionDate;
  final String deletedBy;
  final String? deletedByName;
  final String deletionReason;
  final AdminStatus previousAccountStatus;
  final DateTime? restorationDate;
  final String? restoredBy;
  final String? restoredByName;
  final SoftDeletionStatus restorationStatus;

  String get fullName => '$firstName $lastName'.trim();
  bool get canRestore => restorationStatus == SoftDeletionStatus.pending;

  factory SoftDeletedAdminRecord.fromJson(Map<String, dynamic> json) {
    return SoftDeletedAdminRecord(
      id: '${json['id'] ?? ''}',
      originalAdminId: '${json['originalAdminId'] ?? ''}',
      userId: '${json['userId'] ?? ''}',
      firstName: '${json['firstName'] ?? ''}',
      lastName: '${json['lastName'] ?? ''}',
      email: '${json['email'] ?? ''}',
      username: '${json['username'] ?? ''}',
      contactNumber: json['contactNumber'] as String?,
      originalRole: AdminRole.fromString(json['originalRole'] as String?),
      deletionDate: _parseDate(json['deletionDate']) ?? DateTime.now(),
      deletedBy: '${json['deletedBy'] ?? ''}',
      deletedByName: json['deletedByName'] as String?,
      deletionReason: '${json['deletionReason'] ?? ''}',
      previousAccountStatus: AdminStatus.fromString(
        json['previousAccountStatus'] as String?,
      ),
      restorationDate: _parseDate(json['restorationDate']),
      restoredBy: json['restoredBy'] as String?,
      restoredByName: json['restoredByName'] as String?,
      restorationStatus: SoftDeletionStatus.fromString(
        json['restorationStatus'] as String?,
      ),
    );
  }

  factory SoftDeletedAdminRecord.fromMap(Map<String, dynamic> map) =>
      SoftDeletedAdminRecord.fromJson(map);

  Map<String, dynamic> toJson() {
    return <String, dynamic>{
      'id': id,
      'originalAdminId': originalAdminId,
      'userId': userId,
      'firstName': firstName,
      'lastName': lastName,
      'email': email,
      'username': username,
      'contactNumber': contactNumber,
      'originalRole': originalRole.value,
      'deletionDate': deletionDate.toUtc().toIso8601String(),
      'deletedBy': deletedBy,
      'deletedByName': deletedByName,
      'deletionReason': deletionReason,
      'previousAccountStatus': previousAccountStatus.value,
      'restorationDate': restorationDate?.toUtc().toIso8601String(),
      'restoredBy': restoredBy,
      'restoredByName': restoredByName,
      'restorationStatus': restorationStatus.value,
    };
  }

  Map<String, dynamic> toMap() => toJson();

  SoftDeletedAdminRecord copyWith({
    String? id,
    String? originalAdminId,
    String? userId,
    String? firstName,
    String? lastName,
    String? email,
    String? username,
    String? contactNumber,
    AdminRole? originalRole,
    DateTime? deletionDate,
    String? deletedBy,
    String? deletedByName,
    String? deletionReason,
    AdminStatus? previousAccountStatus,
    DateTime? restorationDate,
    String? restoredBy,
    String? restoredByName,
    SoftDeletionStatus? restorationStatus,
  }) {
    return SoftDeletedAdminRecord(
      id: id ?? this.id,
      originalAdminId: originalAdminId ?? this.originalAdminId,
      userId: userId ?? this.userId,
      firstName: firstName ?? this.firstName,
      lastName: lastName ?? this.lastName,
      email: email ?? this.email,
      username: username ?? this.username,
      contactNumber: contactNumber ?? this.contactNumber,
      originalRole: originalRole ?? this.originalRole,
      deletionDate: deletionDate ?? this.deletionDate,
      deletedBy: deletedBy ?? this.deletedBy,
      deletedByName: deletedByName ?? this.deletedByName,
      deletionReason: deletionReason ?? this.deletionReason,
      previousAccountStatus:
          previousAccountStatus ?? this.previousAccountStatus,
      restorationDate: restorationDate ?? this.restorationDate,
      restoredBy: restoredBy ?? this.restoredBy,
      restoredByName: restoredByName ?? this.restoredByName,
      restorationStatus: restorationStatus ?? this.restorationStatus,
    );
  }
}

class SoftDeletedAdminPage {
  const SoftDeletedAdminPage({
    required this.items,
    required this.page,
    required this.pageSize,
    required this.total,
    required this.hasMore,
  });

  final List<SoftDeletedAdminRecord> items;
  final int page;
  final int pageSize;
  final int total;
  final bool hasMore;

  factory SoftDeletedAdminPage.fromJson(Map<String, dynamic> json) {
    final raw = (json['items'] as List<dynamic>?) ?? const [];
    return SoftDeletedAdminPage(
      items: raw
          .whereType<Map<dynamic, dynamic>>()
          .map(
            (item) => SoftDeletedAdminRecord.fromJson(
              Map<String, dynamic>.from(item),
            ),
          )
          .toList(),
      page: (json['page'] as num?)?.toInt() ?? 1,
      pageSize: (json['pageSize'] as num?)?.toInt() ?? 20,
      total: (json['total'] as num?)?.toInt() ?? 0,
      hasMore: json['hasMore'] as bool? ?? false,
    );
  }
}

DateTime? _parseDate(dynamic value) {
  if (value is! String || value.isEmpty) return null;
  return DateTime.tryParse(value)?.toLocal();
}
