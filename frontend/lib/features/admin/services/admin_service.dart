import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:cloud_functions/cloud_functions.dart';
import 'package:firebase_auth/firebase_auth.dart';

import '../models/admin_audit_log_model.dart';
import '../models/admin_invitation_model.dart';
import '../models/admin_model.dart';

/// Handles Super Admin and System Admin identity lookup, administrator account
/// listing, suspension/reactivation, and audit log retrieval via Cloud Functions.
class AdminService {
  AdminService({
    FirebaseFunctions? functions,
    FirebaseAuth? auth,
    FirebaseFirestore? firestore,
  })  : _functionsOverride = functions,
        _authOverride = auth,
        _firestoreOverride = firestore;

  final FirebaseFunctions? _functionsOverride;
  final FirebaseAuth? _authOverride;
  final FirebaseFirestore? _firestoreOverride;

  FirebaseFunctions get _functions =>
      _functionsOverride ?? FirebaseFunctions.instance;
  FirebaseAuth get _auth => _authOverride ?? FirebaseAuth.instance;
  FirebaseFirestore get _firestore =>
      _firestoreOverride ?? FirebaseFirestore.instance;

  /// Resolves the signed-in user's current [AdminAccount] if they hold
  /// an administrative custom claim and active `administrators/{uid}` record.
  Future<AdminAccount?> fetchCurrentAdminProfile() async {
    final user = _auth.currentUser;
    if (user == null) return null;

    final tokenResult = await user.getIdTokenResult(true);
    final claimRole = tokenResult.claims?['adminRole'];
    if (claimRole != 'super_admin' && claimRole != 'system_admin') {
      return null;
    }

    final doc = await _firestore.collection('administrators').doc(user.uid).get();
    if (!doc.exists) return null;

    final data = Map<String, dynamic>.from(doc.data() ?? {});
    data['uid'] = doc.id;
    return AdminAccount.fromMap(data);
  }

  /// Super Admin only: retrieves all administrator accounts and invitations.
  Future<({List<AdminAccount> administrators, List<AdminInvitation> invitations})>
      getAdminAccounts() async {
    final callable = _functions.httpsCallable('getAdminAccounts');
    final result = await callable.call<Map<dynamic, dynamic>>();
    final data = Map<String, dynamic>.from(result.data);

    final adminsRaw = (data['administrators'] as List<dynamic>?) ?? const [];
    final invitesRaw = (data['invitations'] as List<dynamic>?) ?? const [];

    return (
      administrators: adminsRaw
          .whereType<Map<dynamic, dynamic>>()
          .map((m) => AdminAccount.fromMap(Map<String, dynamic>.from(m)))
          .toList(),
      invitations: invitesRaw
          .whereType<Map<dynamic, dynamic>>()
          .map((m) => AdminInvitation.fromMap(Map<String, dynamic>.from(m)))
          .toList(),
    );
  }

  /// Super Admin only: suspends or reactivates a System Admin account.
  Future<void> updateAdminStatus({
    required String targetUid,
    required AdminStatus status,
    required String reason,
  }) async {
    final callable = _functions.httpsCallable('updateAdminStatus');
    await callable.call<Map<dynamic, dynamic>>({
      'targetUid': targetUid,
      'status': status.value,
      'reason': reason.trim(),
    });
  }

  /// Retrieves administrative audit logs scoped by the caller's role.
  Future<List<AdminAuditLog>> getAdminAuditLogs({int limit = 50}) async {
    final callable = _functions.httpsCallable('getAdminAuditLogs');
    final result = await callable.call<Map<dynamic, dynamic>>({
      'limit': limit,
    });
    final data = Map<String, dynamic>.from(result.data);
    final logsRaw = (data['logs'] as List<dynamic>?) ?? const [];

    return logsRaw
        .whereType<Map<dynamic, dynamic>>()
        .map((m) => AdminAuditLog.fromMap(Map<String, dynamic>.from(m)))
        .toList();
  }
}
