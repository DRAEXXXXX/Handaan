import '../models/audit_trail_model.dart';
import 'super_admin_api_client.dart';

/// Read-only access to the system-wide append-only audit trail.
class AuditTrailApiService {
  AuditTrailApiService({SuperAdminApiClient? client})
    : _client = client ?? SuperAdminApiClient();

  final SuperAdminApiClient _client;

  static const _path = '/api/super-admin/audit-trail';

  Future<AuditTrailPage> query({
    AuditTrailFilter filter = const AuditTrailFilter(),
    int page = 1,
    int pageSize = 20,
  }) async {
    final query = <String, String>{
      ...filter.toQueryParameters(),
      'page': '$page',
      'pageSize': '$pageSize',
    };
    final json = await _client.get(_path, query: query);
    return AuditTrailPage.fromJson(json);
  }

  Future<AuditTrailEntry> getById(String auditId) async {
    final json = await _client.get('$_path/$auditId');
    return AuditTrailEntry.fromJson(json);
  }
}
