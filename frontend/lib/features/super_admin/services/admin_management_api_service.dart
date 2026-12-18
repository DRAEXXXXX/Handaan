import '../../admin/models/admin_model.dart';
import '../models/soft_deleted_admin_model.dart';
import '../models/system_admin_model.dart';
import 'super_admin_api_client.dart';

/// Backend-backed operations for System Administrator lifecycle management.
class AdminManagementApiService {
  AdminManagementApiService({SuperAdminApiClient? client})
    : _client = client ?? SuperAdminApiClient();

  final SuperAdminApiClient _client;

  static const _basePath = '/api/super-admin';

  Future<SystemAdminPage> listAdministrators({
    int page = 1,
    int pageSize = 20,
    String? search,
    AdminRole? role = AdminRole.systemAdmin,
    bool includeDeleted = false,
  }) async {
    final query = <String, String>{
      'page': '$page',
      'pageSize': '$pageSize',
      'includeDeleted': '$includeDeleted',
      if (search != null && search.trim().isNotEmpty) 'search': search.trim(),
      if (role != null) 'role': role.value,
    };
    final json = await _client.get('$_basePath/administrators', query: query);
    return SystemAdminPage.fromJson(json);
  }

  Future<AdminProvisionResult> createSystemAdmin({
    required String firstName,
    required String lastName,
    required String email,
    required String username,
    required String contactNumber,
    required AdminStatus accountStatus,
  }) async {
    final json = await _client.post(
      '$_basePath/administrators',
      body: {
        'firstName': firstName.trim(),
        'lastName': lastName.trim(),
        'email': email.trim(),
        'username': username.trim(),
        'contactNumber': contactNumber.trim(),
        'accountStatus': accountStatus.value,
      },
    );
    return AdminProvisionResult.fromJson(json);
  }

  Future<SystemAdminAccount> updateSystemAdmin({
    required String administratorId,
    String? firstName,
    String? lastName,
    String? contactNumber,
    AdminStatus? accountStatus,
  }) async {
    final body = <String, dynamic>{
      if (firstName != null) 'firstName': firstName.trim(),
      if (lastName != null) 'lastName': lastName.trim(),
      if (contactNumber != null) 'contactNumber': contactNumber.trim(),
      if (accountStatus != null) 'accountStatus': accountStatus.value,
    };
    final json = await _client.patch(
      '$_basePath/administrators/$administratorId',
      body: body,
    );
    return SystemAdminAccount.fromJson(json);
  }

  Future<AdminRecoveryResult> initiateRecovery(String administratorId) async {
    final json = await _client.post(
      '$_basePath/administrators/$administratorId/recovery',
    );
    return AdminRecoveryResult.fromJson(json);
  }

  Future<SoftDeletedAdminRecord> softDeleteSystemAdmin({
    required String administratorId,
    required String reason,
  }) async {
    final json = await _client.post(
      '$_basePath/administrators/$administratorId/soft-delete',
      body: {'reason': reason.trim()},
    );
    return SoftDeletedAdminRecord.fromJson(json);
  }

  Future<SoftDeletedAdminPage> listSoftDeleted({
    int page = 1,
    int pageSize = 20,
    String? search,
    bool includeRestored = false,
  }) async {
    final query = <String, String>{
      'page': '$page',
      'pageSize': '$pageSize',
      'includeRestored': '$includeRestored',
      if (search != null && search.trim().isNotEmpty) 'search': search.trim(),
    };
    final json = await _client.get(
      '$_basePath/soft-deleted-admins',
      query: query,
    );
    return SoftDeletedAdminPage.fromJson(json);
  }

  Future<SoftDeletedAdminRecord> getSoftDeleted(String recordId) async {
    final json = await _client.get('$_basePath/soft-deleted-admins/$recordId');
    return SoftDeletedAdminRecord.fromJson(json);
  }

  Future<SystemAdminAccount> restoreSystemAdmin(String recordId) async {
    final json = await _client.post(
      '$_basePath/soft-deleted-admins/$recordId/restore',
    );
    return SystemAdminAccount.fromJson(json);
  }
}
