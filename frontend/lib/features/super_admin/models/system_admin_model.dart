import '../../admin/models/admin_model.dart';

/// Alias aligned with the Handaan architecture specification.
typedef SystemAdminModel = SystemAdminAccount;

/// A System Administrator record returned by the Python backend.
///
/// The backend is authoritative for authorization; this model is only a
/// presentation/transport representation.
class SystemAdminAccount {
  const SystemAdminAccount({
    required this.id,
    required this.userId,
    required this.firstName,
    required this.lastName,
    required this.email,
    required this.username,
    required this.role,
    required this.accountStatus,
    required this.createdAt,
    required this.updatedAt,
    this.contactNumber,
    this.createdBy,
    this.lastModifiedBy,
    this.deletedAt,
    this.deletedBy,
    this.deletionReason,
  });

  final String id;
  final String userId;
  final String firstName;
  final String lastName;
  final String email;
  final String username;
  final String? contactNumber;
  final AdminRole role;
  final AdminStatus accountStatus;
  final DateTime createdAt;
  final DateTime updatedAt;
  final String? createdBy;
  final String? lastModifiedBy;
  final DateTime? deletedAt;
  final String? deletedBy;
  final String? deletionReason;

  String get fullName => '$firstName $lastName'.trim();
  bool get isActive => accountStatus == AdminStatus.active;

  factory SystemAdminAccount.fromJson(Map<String, dynamic> json) {
    return SystemAdminAccount(
      id: '${json['id'] ?? ''}',
      userId: '${json['userId'] ?? ''}',
      firstName: '${json['firstName'] ?? ''}',
      lastName: '${json['lastName'] ?? ''}',
      email: '${json['email'] ?? ''}',
      username: '${json['username'] ?? ''}',
      contactNumber: json['contactNumber'] as String?,
      role: AdminRole.fromString(json['role'] as String?),
      accountStatus: AdminStatus.fromString(json['accountStatus'] as String?),
      createdAt: _parseDate(json['createdAt']) ?? DateTime.now(),
      updatedAt: _parseDate(json['updatedAt']) ?? DateTime.now(),
      createdBy: json['createdBy'] as String?,
      lastModifiedBy: json['lastModifiedBy'] as String?,
      deletedAt: _parseDate(json['deletedAt']),
      deletedBy: json['deletedBy'] as String?,
      deletionReason: json['deletionReason'] as String?,
    );
  }

  factory SystemAdminAccount.fromMap(Map<String, dynamic> map) =>
      SystemAdminAccount.fromJson(map);

  Map<String, dynamic> toJson() {
    return <String, dynamic>{
      'id': id,
      'userId': userId,
      'firstName': firstName,
      'lastName': lastName,
      'email': email,
      'username': username,
      'contactNumber': contactNumber,
      'role': role.value,
      'accountStatus': accountStatus.value,
      'createdAt': createdAt.toUtc().toIso8601String(),
      'updatedAt': updatedAt.toUtc().toIso8601String(),
      'createdBy': createdBy,
      'lastModifiedBy': lastModifiedBy,
      'deletedAt': deletedAt?.toUtc().toIso8601String(),
      'deletedBy': deletedBy,
      'deletionReason': deletionReason,
    };
  }

  Map<String, dynamic> toMap() => toJson();

  SystemAdminAccount copyWith({
    String? id,
    String? userId,
    String? firstName,
    String? lastName,
    String? email,
    String? username,
    String? contactNumber,
    AdminRole? role,
    AdminStatus? accountStatus,
    DateTime? createdAt,
    DateTime? updatedAt,
    String? createdBy,
    String? lastModifiedBy,
    DateTime? deletedAt,
    String? deletedBy,
    String? deletionReason,
  }) {
    return SystemAdminAccount(
      id: id ?? this.id,
      userId: userId ?? this.userId,
      firstName: firstName ?? this.firstName,
      lastName: lastName ?? this.lastName,
      email: email ?? this.email,
      username: username ?? this.username,
      contactNumber: contactNumber ?? this.contactNumber,
      role: role ?? this.role,
      accountStatus: accountStatus ?? this.accountStatus,
      createdAt: createdAt ?? this.createdAt,
      updatedAt: updatedAt ?? this.updatedAt,
      createdBy: createdBy ?? this.createdBy,
      lastModifiedBy: lastModifiedBy ?? this.lastModifiedBy,
      deletedAt: deletedAt ?? this.deletedAt,
      deletedBy: deletedBy ?? this.deletedBy,
      deletionReason: deletionReason ?? this.deletionReason,
    );
  }
}

class SystemAdminPage {
  const SystemAdminPage({
    required this.items,
    required this.page,
    required this.pageSize,
    required this.total,
    required this.hasMore,
  });

  final List<SystemAdminAccount> items;
  final int page;
  final int pageSize;
  final int total;
  final bool hasMore;

  factory SystemAdminPage.fromJson(Map<String, dynamic> json) {
    final raw = (json['items'] as List<dynamic>?) ?? const [];
    return SystemAdminPage(
      items: raw
          .whereType<Map<dynamic, dynamic>>()
          .map(
            (item) =>
                SystemAdminAccount.fromJson(Map<String, dynamic>.from(item)),
          )
          .toList(),
      page: (json['page'] as num?)?.toInt() ?? 1,
      pageSize: (json['pageSize'] as num?)?.toInt() ?? 20,
      total: (json['total'] as num?)?.toInt() ?? 0,
      hasMore: json['hasMore'] as bool? ?? false,
    );
  }
}

/// Response returned after creating an administrator. The setup link is
/// generated by the configured identity provider and must never be logged.
class AdminProvisionResult {
  const AdminProvisionResult({
    required this.administrator,
    required this.requiresPasswordSetup,
    required this.message,
    this.setupLink,
  });

  final SystemAdminAccount administrator;
  final String? setupLink;
  final bool requiresPasswordSetup;
  final String message;

  factory AdminProvisionResult.fromJson(Map<String, dynamic> json) {
    return AdminProvisionResult(
      administrator: SystemAdminAccount.fromJson(
        Map<String, dynamic>.from(
          (json['administrator'] as Map<dynamic, dynamic>?) ?? const {},
        ),
      ),
      setupLink: json['setupLink'] as String?,
      requiresPasswordSetup: json['requiresPasswordSetup'] as bool? ?? true,
      message: '${json['message'] ?? ''}',
    );
  }
}

/// Response returned after asking the identity provider for a recovery link.
class AdminRecoveryResult {
  const AdminRecoveryResult({
    required this.administratorId,
    required this.email,
    required this.requestedAt,
    required this.provider,
    required this.message,
    this.recoveryLink,
  });

  final String administratorId;
  final String email;
  final String? recoveryLink;
  final DateTime requestedAt;
  final String provider;
  final String message;

  factory AdminRecoveryResult.fromJson(Map<String, dynamic> json) {
    return AdminRecoveryResult(
      administratorId: '${json['administratorId'] ?? ''}',
      email: '${json['email'] ?? ''}',
      recoveryLink: json['recoveryLink'] as String?,
      requestedAt: _parseDate(json['requestedAt']) ?? DateTime.now(),
      provider: '${json['provider'] ?? 'firebase_auth'}',
      message: '${json['message'] ?? ''}',
    );
  }
}

DateTime? _parseDate(dynamic value) {
  if (value is! String || value.isEmpty) return null;
  return DateTime.tryParse(value)?.toLocal();
}
