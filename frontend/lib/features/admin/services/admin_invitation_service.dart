import 'package:cloud_functions/cloud_functions.dart';

import '../models/admin_invitation_model.dart';

/// Handles Super Admin invitations and System Admin onboarding acceptance
/// via protected Cloud Functions.
class AdminInvitationService {
  AdminInvitationService({FirebaseFunctions? functions})
      : _functionsOverride = functions;

  final FirebaseFunctions? _functionsOverride;

  FirebaseFunctions get _functions =>
      _functionsOverride ?? FirebaseFunctions.instance;

  Future<AdminInvitation> createAdminInvitation({
    required String firstName,
    required String surname,
    required String email,
    List<String>? permissions,
  }) async {
    final callable = _functions.httpsCallable('createAdminInvitation');
    final result = await callable.call<Map<dynamic, dynamic>>({
      'firstName': firstName.trim(),
      'surname': surname.trim(),
      'email': email.trim().toLowerCase(),
      'permissions': ?permissions,
    });

    final data = Map<String, dynamic>.from(result.data);
    return AdminInvitation(
      invitationId: (data['invitationId'] as String?) ?? '',
      firstName: firstName.trim(),
      surname: surname.trim(),
      email: (data['email'] as String?) ?? email.trim().toLowerCase(),
      role: (data['role'] as String?) ?? 'system_admin',
      status: AdminInvitationStatus.fromString(data['status'] as String?),
      permissions: permissions ??
          const ['review_verifications', 'review_vendor_applications'],
      invitedByUid: '',
      expiresAt: data['expiresAtMs'] is int
          ? DateTime.fromMillisecondsSinceEpoch(data['expiresAtMs'] as int)
          : null,
      setupToken: data['setupToken'] as String?,
    );
  }

  Future<void> acceptAdminInvitation({
    required String invitationId,
    required String email,
    required String setupToken,
    required String password,
  }) async {
    final callable = _functions.httpsCallable('acceptAdminInvitation');
    await callable.call<Map<dynamic, dynamic>>({
      'invitationId': invitationId.trim(),
      'email': email.trim().toLowerCase(),
      'setupToken': setupToken.trim(),
      'password': password,
    });
  }

  Future<void> cancelAdminInvitation({
    required String invitationId,
    String? reason,
  }) async {
    final callable = _functions.httpsCallable('cancelAdminInvitation');
    await callable.call<Map<dynamic, dynamic>>({
      'invitationId': invitationId,
      'reason': ?reason,
    });
  }
}
