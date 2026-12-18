/// Administrative privilege levels in Handaan.
enum AdminRole {
  superAdmin('super_admin', 'Super Admin'),
  systemAdmin('system_admin', 'System Admin');

  const AdminRole(this.value, this.label);
  final String value;
  final String label;

  static AdminRole fromString(String? raw) {
    return AdminRole.values.firstWhere(
      (r) => r.value == raw,
      orElse: () => AdminRole.systemAdmin,
    );
  }
}

/// Administrative account lifecycle status.
enum AdminStatus {
  active('active', 'Active'),
  suspended('suspended', 'Suspended');

  const AdminStatus(this.value, this.label);
  final String value;
  final String label;

  static AdminStatus fromString(String? raw) {
    return AdminStatus.values.firstWhere(
      (s) => s.value == raw,
      orElse: () => AdminStatus.suspended,
    );
  }
}

/// Represents a persisted administrator record from `administrators/{uid}`.
class AdminAccount {
  const AdminAccount({
    required this.uid,
    required this.firstName,
    required this.surname,
    required this.email,
    required this.role,
    required this.status,
    required this.permissions,
    this.createdAt,
    this.updatedAt,
  });

  final String uid;
  final String firstName;
  final String surname;
  final String email;
  final AdminRole role;
  final AdminStatus status;
  final List<String> permissions;
  final DateTime? createdAt;
  final DateTime? updatedAt;

  String get fullName => '$firstName $surname'.trim();
  bool get isActive => status == AdminStatus.active;
  bool get isSuperAdmin => role == AdminRole.superAdmin;

  bool hasPermission(String permission) =>
      isSuperAdmin || permissions.contains('*') || permissions.contains(permission);

  factory AdminAccount.fromMap(Map<String, dynamic> map) {
    final createdMs = map['createdAtMs'] as int?;
    final updatedMs = map['updatedAtMs'] as int?;

    return AdminAccount(
      uid: (map['uid'] as String?) ?? '',
      firstName: (map['firstName'] as String?) ?? '',
      surname: (map['surname'] as String?) ?? '',
      email: (map['email'] as String?) ?? '',
      role: AdminRole.fromString(map['role'] as String?),
      status: AdminStatus.fromString(map['status'] as String?),
      permissions: List<String>.from(
        (map['permissions'] as List<dynamic>?) ?? const [],
      ),
      createdAt: createdMs != null
          ? DateTime.fromMillisecondsSinceEpoch(createdMs)
          : null,
      updatedAt: updatedMs != null
          ? DateTime.fromMillisecondsSinceEpoch(updatedMs)
          : null,
    );
  }
}
