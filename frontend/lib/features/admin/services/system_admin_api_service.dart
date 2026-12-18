import '../../../core/services/handaan_api_client.dart';
import '../models/system_admin_ops_models.dart';

class PaginatedAdminResult<T> {
  const PaginatedAdminResult({
    required this.items,
    required this.total,
    required this.page,
    required this.pageSize,
    required this.hasMore,
  });

  final List<T> items;
  final int total;
  final int page;
  final int pageSize;
  final bool hasMore;
}

/// FastAPI-backed service for System Admin operational workflows (Phase 4).
class SystemAdminApiService {
  SystemAdminApiService({HandaanApiClient? apiClient})
    : _api = apiClient ?? HandaanApiClient();

  final HandaanApiClient _api;

  // ------------------------------------------------------------------
  // A. Customers & Restrictions & Recovery
  // ------------------------------------------------------------------

  Future<PaginatedAdminResult<AdminCustomerSummary>> listCustomers({
    int page = 1,
    int pageSize = 25,
    String? search,
    String? verificationStatus,
    String? accountStatus,
  }) async {
    final query = <String, String>{
      'page': '$page',
      'pageSize': '$pageSize',
      if (search != null && search.trim().isNotEmpty) 'search': search.trim(),
      if (verificationStatus != null && verificationStatus.isNotEmpty)
        'verificationStatus': verificationStatus,
      if (accountStatus != null && accountStatus.isNotEmpty)
        'accountStatus': accountStatus,
    };
    final json = await _api.get('/api/admin/customers', query: query);
    final items = ((json['items'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(AdminCustomerSummary.fromJson)
        .toList();
    return PaginatedAdminResult(
      items: items,
      total: (json['total'] as num?)?.toInt() ?? items.length,
      page: (json['page'] as num?)?.toInt() ?? page,
      pageSize: (json['page_size'] as num?)?.toInt() ?? pageSize,
      hasMore: json['has_more'] == true,
    );
  }

  Future<AdminCustomerDetail> getCustomerDetail(String userId) async {
    final json = await _api.get('/api/admin/customers/$userId');
    return AdminCustomerDetail.fromJson(json);
  }

  Future<AccountRestrictionItem> issueCustomerRestriction({
    required String userId,
    required String restrictionType,
    required String reason,
    DateTime? endsAt,
  }) async {
    final json = await _api.post(
      '/api/admin/customers/$userId/restrictions',
      body: {
        'restriction_type': restrictionType,
        'reason': reason.trim(),
        if (endsAt != null) 'ends_at': endsAt.toUtc().toIso8601String(),
      },
    );
    return AccountRestrictionItem.fromJson(json);
  }

  Future<AccountRestrictionItem> liftCustomerRestriction({
    required String userId,
    required String restrictionId,
    required String reason,
  }) async {
    final json = await _api.post(
      '/api/admin/customers/$userId/restrictions/$restrictionId/lift',
      body: {'reason': reason.trim()},
    );
    return AccountRestrictionItem.fromJson(json);
  }

  Future<String> triggerCustomerRecovery(String userId) async {
    final json = await _api.post('/api/admin/customers/$userId/recovery');
    return json['message']?.toString() ??
        'Password reset email instructions have been triggered.';
  }

  // ------------------------------------------------------------------
  // D. Service Listing Moderation
  // ------------------------------------------------------------------

  Future<PaginatedAdminResult<AdminServiceQueueItem>> listServices({
    int page = 1,
    int pageSize = 25,
    String? status,
    String? search,
  }) async {
    final query = <String, String>{
      'page': '$page',
      'pageSize': '$pageSize',
      if (status != null && status.isNotEmpty) 'status': status,
      if (search != null && search.trim().isNotEmpty) 'search': search.trim(),
    };
    final json = await _api.get('/api/admin/services', query: query);
    final items = ((json['items'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(AdminServiceQueueItem.fromJson)
        .toList();
    return PaginatedAdminResult(
      items: items,
      total: (json['total'] as num?)?.toInt() ?? items.length,
      page: (json['page'] as num?)?.toInt() ?? page,
      pageSize: (json['page_size'] as num?)?.toInt() ?? pageSize,
      hasMore: json['has_more'] == true,
    );
  }

  Future<AdminServiceDetail> getServiceDetail(String serviceId) async {
    final json = await _api.get('/api/admin/services/$serviceId');
    return AdminServiceDetail.fromJson(json);
  }

  Future<AdminServiceDetail> moderateService({
    required String serviceId,
    required String decision,
    String? reason,
  }) async {
    final json = await _api.post(
      '/api/admin/services/$serviceId/moderate',
      body: {
        'decision': decision,
        if (reason != null && reason.trim().isNotEmpty) 'reason': reason.trim(),
      },
    );
    return AdminServiceDetail.fromJson(json);
  }

  // ------------------------------------------------------------------
  // E. Support Tickets, Complaints & Review Moderation
  // ------------------------------------------------------------------

  Future<PaginatedAdminResult<AdminSupportTicketItem>> listSupportTickets({
    int page = 1,
    int pageSize = 25,
    String? status,
  }) async {
    final query = <String, String>{
      'page': '$page',
      'pageSize': '$pageSize',
      if (status != null && status.isNotEmpty) 'status': status,
    };
    final json = await _api.get('/api/admin/support-tickets', query: query);
    final items = ((json['items'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(AdminSupportTicketItem.fromJson)
        .toList();
    return PaginatedAdminResult(
      items: items,
      total: (json['total'] as num?)?.toInt() ?? items.length,
      page: (json['page'] as num?)?.toInt() ?? page,
      pageSize: (json['page_size'] as num?)?.toInt() ?? pageSize,
      hasMore: json['has_more'] == true,
    );
  }

  Future<AdminSupportTicketItem> updateSupportTicket({
    required String ticketId,
    bool assignToMe = false,
    String? status,
    String? resolutionNotes,
  }) async {
    final json = await _api.patch(
      '/api/admin/support-tickets/$ticketId',
      body: {
        'assign_to_me': assignToMe,
        if (status != null && status.isNotEmpty) 'status': status,
        if (resolutionNotes != null) 'resolution_notes': resolutionNotes.trim(),
      },
    );
    return AdminSupportTicketItem.fromJson(json);
  }

  Future<PaginatedAdminResult<AdminComplaintItem>> listComplaints({
    int page = 1,
    int pageSize = 25,
    String? status,
  }) async {
    final query = <String, String>{
      'page': '$page',
      'pageSize': '$pageSize',
      if (status != null && status.isNotEmpty) 'status': status,
    };
    final json = await _api.get('/api/admin/complaints', query: query);
    final items = ((json['items'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(AdminComplaintItem.fromJson)
        .toList();
    return PaginatedAdminResult(
      items: items,
      total: (json['total'] as num?)?.toInt() ?? items.length,
      page: (json['page'] as num?)?.toInt() ?? page,
      pageSize: (json['page_size'] as num?)?.toInt() ?? pageSize,
      hasMore: json['has_more'] == true,
    );
  }

  Future<AdminComplaintItem> updateComplaint({
    required String complaintId,
    bool assignToMe = false,
    String? status,
    String? resolutionNotes,
    bool? escalatedForRefund,
  }) async {
    final json = await _api.patch(
      '/api/admin/complaints/$complaintId',
      body: {
        'assign_to_me': assignToMe,
        if (status != null && status.isNotEmpty) 'status': status,
        if (resolutionNotes != null) 'resolution_notes': resolutionNotes.trim(),
        'escalated_for_refund': ?escalatedForRefund,
      },
    );
    return AdminComplaintItem.fromJson(json);
  }

  Future<PaginatedAdminResult<AdminReviewItem>> listReviews({
    int page = 1,
    int pageSize = 25,
    bool? isPublished,
  }) async {
    final query = <String, String>{
      'page': '$page',
      'pageSize': '$pageSize',
      if (isPublished != null) 'isPublished': isPublished ? 'true' : 'false',
    };
    final json = await _api.get('/api/admin/reviews', query: query);
    final items = ((json['items'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(AdminReviewItem.fromJson)
        .toList();
    return PaginatedAdminResult(
      items: items,
      total: (json['total'] as num?)?.toInt() ?? items.length,
      page: (json['page'] as num?)?.toInt() ?? page,
      pageSize: (json['page_size'] as num?)?.toInt() ?? pageSize,
      hasMore: json['has_more'] == true,
    );
  }

  Future<AdminReviewItem> moderateReview({
    required String reviewId,
    required bool isPublished,
    required String reason,
  }) async {
    final json = await _api.patch(
      '/api/admin/reviews/$reviewId',
      body: {
        'is_published': isPublished,
        'reason': reason.trim(),
      },
    );
    return AdminReviewItem.fromJson(json);
  }

  // ------------------------------------------------------------------
  // Admin Support Requests -> Super Admin
  // ------------------------------------------------------------------

  Future<PaginatedAdminResult<AdminSupportRequestItem>> listMySupportRequests({
    int page = 1,
    int pageSize = 25,
    String? status,
  }) async {
    final query = <String, String>{
      'page': '$page',
      'pageSize': '$pageSize',
      if (status != null && status.isNotEmpty) 'status': status,
    };
    final json = await _api.get('/api/admin/support-requests', query: query);
    final items = ((json['items'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(AdminSupportRequestItem.fromJson)
        .toList();
    return PaginatedAdminResult(
      items: items,
      total: (json['total'] as num?)?.toInt() ?? items.length,
      page: (json['page'] as num?)?.toInt() ?? page,
      pageSize: (json['page_size'] as num?)?.toInt() ?? pageSize,
      hasMore: json['has_more'] == true,
    );
  }

  Future<AdminSupportRequestItem> submitSupportRequest({
    required String category,
    required String subject,
    required String description,
    String priority = 'medium',
  }) async {
    final json = await _api.post(
      '/api/admin/support-requests',
      body: {
        'category': category.trim(),
        'subject': subject.trim(),
        'description': description.trim(),
        'priority': priority,
      },
    );
    return AdminSupportRequestItem.fromJson(json);
  }
}
