import '../../../core/services/handaan_api_client.dart';
import '../models/super_admin_ops_models.dart';

/// FastAPI-backed service for Milestone 4 Super Admin operational modules.
class SuperAdminOpsApiService {
  SuperAdminOpsApiService({HandaanApiClient? apiClient})
    : _api = apiClient ?? HandaanApiClient();

  final HandaanApiClient _api;

  Future<SuperAdminOverview> getOverview() async {
    final json = await _api.get('/api/super-admin/overview');
    return SuperAdminOverview.fromJson(json);
  }

  Future<SuperAdminFinancialOverview> getFinancialOverview({
    DateTime? startDate,
    DateTime? endDate,
    String? vendorId,
    String? paymentStatus,
  }) async {
    final query = <String, String>{
      if (startDate != null)
        'startDate': startDate.toIso8601String().split('T').first,
      if (endDate != null) 'endDate': endDate.toIso8601String().split('T').first,
      if (vendorId != null && vendorId.isNotEmpty) 'vendorId': vendorId,
      if (paymentStatus != null && paymentStatus.isNotEmpty)
        'paymentStatus': paymentStatus,
    };
    final json = await _api.get(
      '/api/super-admin/financial-overview',
      query: query,
    );
    return SuperAdminFinancialOverview.fromJson(json);
  }

  Future<SuperAdminTransactionPage> listTransactions({
    int page = 1,
    int pageSize = 20,
    String? paymentStatus,
    String? search,
  }) async {
    final query = <String, String>{
      'page': '$page',
      'pageSize': '$pageSize',
      if (paymentStatus != null && paymentStatus.isNotEmpty)
        'paymentStatus': paymentStatus,
      if (search != null && search.trim().isNotEmpty) 'search': search.trim(),
    };
    final json = await _api.get('/api/super-admin/transactions', query: query);
    return SuperAdminTransactionPage.fromJson(json);
  }

  Future<SuperAdminPayoutPage> listPayouts({
    int page = 1,
    int pageSize = 20,
    String? payoutStatus,
    String? vendorId,
  }) async {
    final query = <String, String>{
      'page': '$page',
      'pageSize': '$pageSize',
      if (payoutStatus != null && payoutStatus.isNotEmpty)
        'payoutStatus': payoutStatus,
      if (vendorId != null && vendorId.isNotEmpty) 'vendorId': vendorId,
    };
    final json = await _api.get('/api/super-admin/payouts', query: query);
    return SuperAdminPayoutPage.fromJson(json);
  }

  Future<SuperAdminPayoutItem> completeManualPayout(
    String payoutId, {
    required String payoutReference,
    required DateTime disbursedAt,
    required String adminNotes,
    required bool confirmed,
  }) async {
    final json = await _api.post(
      '/api/super-admin/payouts/$payoutId/complete',
      body: {
        'payoutReference': payoutReference,
        'disbursedAt': disbursedAt.toUtc().toIso8601String(),
        'adminNotes': adminNotes,
        'confirmed': confirmed,
      },
    );
    return SuperAdminPayoutItem.fromJson(json);
  }

  Future<SuperAdminRefundPage> listRefunds({
    int page = 1,
    int pageSize = 20,
    String? refundStatus,
  }) async {
    final query = <String, String>{
      'page': '$page',
      'pageSize': '$pageSize',
      if (refundStatus != null && refundStatus.isNotEmpty)
        'refundStatus': refundStatus,
    };
    final json = await _api.get('/api/super-admin/refunds', query: query);
    return SuperAdminRefundPage.fromJson(json);
  }

  Future<SuperAdminRefundItem> decideRefund(
    String refundId, {
    required bool approve,
    required String decisionReason,
  }) async {
    final json = await _api.post(
      '/api/super-admin/refunds/$refundId/decision',
      body: {
        'approve': approve,
        'decisionReason': decisionReason,
      },
    );
    return SuperAdminRefundItem.fromJson(json);
  }

  Future<SuperAdminSupportRequestPage> listSupportRequests({
    int page = 1,
    int pageSize = 20,
    String? status,
  }) async {
    final query = <String, String>{
      'page': '$page',
      'pageSize': '$pageSize',
      if (status != null && status.isNotEmpty) 'status': status,
    };
    final json = await _api.get(
      '/api/super-admin/support-requests',
      query: query,
    );
    return SuperAdminSupportRequestPage.fromJson(json);
  }

  Future<SuperAdminSupportRequestItem> updateSupportRequest({
    required String requestId,
    String? status,
    bool assignToSelf = false,
    String? responseNotes,
  }) async {
    final json = await _api.patch(
      '/api/super-admin/support-requests/$requestId',
      body: {
        if (status != null && status.isNotEmpty) 'status': status,
        'assignToSelf': assignToSelf,
        if (responseNotes != null) 'responseNotes': responseNotes.trim(),
      },
    );
    return SuperAdminSupportRequestItem.fromJson(json);
  }
}
