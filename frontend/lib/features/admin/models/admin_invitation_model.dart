/// Lifecycle status for System Admin invitations.
enum AdminInvitationStatus {
  pending('pending', 'Pending'),
  accepted('accepted', 'Accepted'),
  cancelled('cancelled', 'Cancelled'),
  expired('expired', 'Expired');

  const AdminInvitationStatus(this.value, this.label);
  final String value;
  final String label;

  static AdminInvitationStatus fromString(String? raw) {
    return AdminInvitationStatus.values.firstWhere(
      (s) => s.value == raw,
      orElse: () => AdminInvitationStatus.pending,
    );
  }
}

/// Represents a System Admin invitation created by a Super Admin.
class AdminInvitation {
  const AdminInvitation({
    required this.invitationId,
    required this.firstName,
    required this.surname,
    required this.email,
    required this.role,
    required this.status,
    required this.permissions,
    required this.invitedByUid,
    this.expiresAt,
    this.createdAt,
    this.setupToken,
  });

  final String invitationId;
  final String firstName;
  final String surname;
  final String email;
  final String role;
  final AdminInvitationStatus status;
  final List<String> permissions;
  final String invitedByUid;
  final DateTime? expiresAt;
  final DateTime? createdAt;
  final String? setupToken;

  String get fullName => '$firstName $surname'.trim();

  factory AdminInvitation.fromMap(Map<String, dynamic> map) {
    final expiresMs = map['expiresAtMs'] as int?;
    final createdMs = map['createdAtMs'] as int?;

    return AdminInvitation(
      invitationId: (map['invitationId'] as String?) ?? '',
      firstName: (map['firstName'] as String?) ?? '',
      surname: (map['surname'] as String?) ?? '',
      email: (map['email'] as String?) ?? '',
      role: (map['role'] as String?) ?? 'system_admin',
      status: AdminInvitationStatus.fromString(map['status'] as String?),
      permissions: List<String>.from(
        (map['permissions'] as List<dynamic>?) ?? const [],
      ),
      invitedByUid: (map['invitedByUid'] as String?) ?? '',
      expiresAt: expiresMs != null
          ? DateTime.fromMillisecondsSinceEpoch(expiresMs)
          : null,
      createdAt: createdMs != null
          ? DateTime.fromMillisecondsSinceEpoch(createdMs)
          : null,
      setupToken: map['setupToken'] as String?,
    );
  }
}
