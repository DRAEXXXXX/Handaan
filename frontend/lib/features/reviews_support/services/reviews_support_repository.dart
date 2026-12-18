import '../../../core/services/handaan_api_client.dart';
import '../models/reviews_support_models.dart';

abstract class ReviewsSupportRepository {
  Future<ReviewModel> submitBookingReview(
    String bookingId, {
    required int ratingScore,
    String? title,
    required String comment,
  });

  Future<List<ReviewModel>> listMyReviews({
    int page = 1,
    int pageSize = 20,
  });

  Future<PublicVendorReviewsPageModel> listPublicVendorReviews(
    String vendorId, {
    String? serviceId,
    int page = 1,
    int pageSize = 20,
  });

  Future<PublicVendorReviewsPageModel> listVendorPortalReviews({
    int page = 1,
    int pageSize = 20,
  });

  Future<ReviewModel> submitVendorResponse(String reviewId, String response);

  Future<SupportTicketModel> submitSupportTicket({
    required String subject,
    required String description,
    String priority = 'medium',
  });

  Future<SupportTicketPageModel> listMySupportTickets({
    int page = 1,
    int pageSize = 20,
  });

  Future<ComplaintModel> submitComplaint({
    String? bookingId,
    required String subject,
    required String description,
  });

  Future<ComplaintPageModel> listMyComplaints({
    int page = 1,
    int pageSize = 20,
  });
}

class LiveReviewsSupportRepository implements ReviewsSupportRepository {
  LiveReviewsSupportRepository({HandaanApiClient? apiClient})
    : _apiClient = apiClient ?? HandaanApiClient();

  final HandaanApiClient _apiClient;

  @override
  Future<ReviewModel> submitBookingReview(
    String bookingId, {
    required int ratingScore,
    String? title,
    required String comment,
  }) async {
    final payload = await _apiClient.post(
      '/api/bookings/$bookingId/review',
      body: {
        'rating_score': ratingScore,
        if (title != null && title.trim().isNotEmpty) 'title': title.trim(),
        'comment': comment.trim(),
      },
    );
    return ReviewModel.fromJson(payload);
  }

  @override
  Future<List<ReviewModel>> listMyReviews({
    int page = 1,
    int pageSize = 20,
  }) async {
    final payload = await _apiClient.get(
      '/api/reviews/my',
      query: {'page': '$page', 'page_size': '$pageSize'},
    );
    final rawItems = (payload['items'] as List<dynamic>?) ?? const [];
    return rawItems
        .whereType<Map<String, dynamic>>()
        .map(ReviewModel.fromJson)
        .toList();
  }

  @override
  Future<PublicVendorReviewsPageModel> listPublicVendorReviews(
    String vendorId, {
    String? serviceId,
    int page = 1,
    int pageSize = 20,
  }) async {
    final payload = await _apiClient.get(
      '/api/marketplace/vendors/$vendorId/reviews',
      query: {
        'page': '$page',
        'page_size': '$pageSize',
        if (serviceId != null && serviceId.isNotEmpty) 'service_id': serviceId,
      },
      requireAuth: false,
    );
    return PublicVendorReviewsPageModel.fromJson(payload);
  }

  @override
  Future<PublicVendorReviewsPageModel> listVendorPortalReviews({
    int page = 1,
    int pageSize = 20,
  }) async {
    final payload = await _apiClient.get(
      '/api/vendor/reviews',
      query: {'page': '$page', 'page_size': '$pageSize'},
    );
    return PublicVendorReviewsPageModel.fromJson(payload);
  }

  @override
  Future<ReviewModel> submitVendorResponse(
    String reviewId,
    String response,
  ) async {
    final payload = await _apiClient.post(
      '/api/reviews/$reviewId/response',
      body: {'response': response.trim()},
    );
    return ReviewModel.fromJson(payload);
  }

  @override
  Future<SupportTicketModel> submitSupportTicket({
    required String subject,
    required String description,
    String priority = 'medium',
  }) async {
    final payload = await _apiClient.post(
      '/api/support-tickets',
      body: {
        'subject': subject.trim(),
        'description': description.trim(),
        'priority': priority,
      },
    );
    return SupportTicketModel.fromJson(payload);
  }

  @override
  Future<SupportTicketPageModel> listMySupportTickets({
    int page = 1,
    int pageSize = 20,
  }) async {
    final payload = await _apiClient.get(
      '/api/support-tickets',
      query: {'page': '$page', 'page_size': '$pageSize'},
    );
    return SupportTicketPageModel.fromJson(payload);
  }

  @override
  Future<ComplaintModel> submitComplaint({
    String? bookingId,
    required String subject,
    required String description,
  }) async {
    final payload = await _apiClient.post(
      '/api/complaints',
      body: {
        if (bookingId != null && bookingId.isNotEmpty) 'booking_id': bookingId,
        'subject': subject.trim(),
        'description': description.trim(),
      },
    );
    return ComplaintModel.fromJson(payload);
  }

  @override
  Future<ComplaintPageModel> listMyComplaints({
    int page = 1,
    int pageSize = 20,
  }) async {
    final payload = await _apiClient.get(
      '/api/complaints',
      query: {'page': '$page', 'page_size': '$pageSize'},
    );
    return ComplaintPageModel.fromJson(payload);
  }
}
