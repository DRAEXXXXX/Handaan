class ReviewModel {
  const ReviewModel({
    required this.id,
    required this.bookingId,
    required this.bookingReference,
    this.serviceId,
    this.serviceName,
    required this.customerId,
    required this.customerName,
    required this.vendorId,
    required this.vendorName,
    required this.ratingScore,
    this.title,
    this.comment,
    required this.isPublished,
    this.vendorResponse,
    this.vendorRespondedAt,
    required this.createdAt,
  });

  final String id;
  final String bookingId;
  final String bookingReference;
  final String? serviceId;
  final String? serviceName;
  final String customerId;
  final String customerName;
  final String vendorId;
  final String vendorName;
  final int ratingScore;
  final String? title;
  final String? comment;
  final bool isPublished;
  final String? vendorResponse;
  final DateTime? vendorRespondedAt;
  final DateTime createdAt;

  factory ReviewModel.fromJson(Map<String, dynamic> json) {
    return ReviewModel(
      id: (json['id'] ?? '').toString(),
      bookingId: (json['booking_id'] ?? '').toString(),
      bookingReference: (json['booking_reference'] ?? '').toString(),
      serviceId: json['service_id']?.toString(),
      serviceName: json['service_name']?.toString(),
      customerId: (json['customer_id'] ?? '').toString(),
      customerName: (json['customer_name'] ?? 'Customer').toString(),
      vendorId: (json['vendor_id'] ?? '').toString(),
      vendorName: (json['vendor_name'] ?? 'Vendor').toString(),
      ratingScore: (json['rating_score'] as num?)?.toInt() ?? 5,
      title: json['title']?.toString(),
      comment: json['comment']?.toString(),
      isPublished: json['is_published'] != false,
      vendorResponse: json['vendor_response']?.toString(),
      vendorRespondedAt: json['vendor_responded_at'] != null
          ? DateTime.tryParse(json['vendor_responded_at'].toString())
          : null,
      createdAt:
          DateTime.tryParse((json['created_at'] ?? '').toString()) ??
          DateTime.now(),
    );
  }
}

class RatingSummaryModel {
  const RatingSummaryModel({
    required this.vendorId,
    required this.averageScore,
    required this.totalReviews,
    this.fiveStarCount = 0,
    this.fourStarCount = 0,
    this.threeStarCount = 0,
    this.twoStarCount = 0,
    this.oneStarCount = 0,
  });

  final String vendorId;
  final double averageScore;
  final int totalReviews;
  final int fiveStarCount;
  final int fourStarCount;
  final int threeStarCount;
  final int twoStarCount;
  final int oneStarCount;

  factory RatingSummaryModel.fromJson(Map<String, dynamic> json) {
    return RatingSummaryModel(
      vendorId: (json['vendor_id'] ?? '').toString(),
      averageScore:
          double.tryParse((json['average_score'] ?? '0').toString()) ?? 0.0,
      totalReviews: (json['total_reviews'] as num?)?.toInt() ?? 0,
      fiveStarCount: (json['five_star_count'] as num?)?.toInt() ?? 0,
      fourStarCount: (json['four_star_count'] as num?)?.toInt() ?? 0,
      threeStarCount: (json['three_star_count'] as num?)?.toInt() ?? 0,
      twoStarCount: (json['two_star_count'] as num?)?.toInt() ?? 0,
      oneStarCount: (json['one_star_count'] as num?)?.toInt() ?? 0,
    );
  }
}

class PublicVendorReviewsPageModel {
  const PublicVendorReviewsPageModel({
    required this.ratingSummary,
    required this.items,
    required this.page,
    required this.pageSize,
    required this.total,
    required this.hasMore,
  });

  final RatingSummaryModel ratingSummary;
  final List<ReviewModel> items;
  final int page;
  final int pageSize;
  final int total;
  final bool hasMore;

  factory PublicVendorReviewsPageModel.fromJson(Map<String, dynamic> json) {
    final rawItems = (json['items'] as List<dynamic>?) ?? const [];
    final rawSummary =
        (json['rating_summary'] as Map<String, dynamic>?) ?? const {};
    return PublicVendorReviewsPageModel(
      ratingSummary: RatingSummaryModel.fromJson(rawSummary),
      items: rawItems
          .whereType<Map<String, dynamic>>()
          .map(ReviewModel.fromJson)
          .toList(),
      page: (json['page'] as num?)?.toInt() ?? 1,
      pageSize: (json['page_size'] as num?)?.toInt() ?? 20,
      total: (json['total'] as num?)?.toInt() ?? 0,
      hasMore: json['has_more'] == true,
    );
  }
}

class SupportTicketModel {
  const SupportTicketModel({
    required this.id,
    required this.ticketReference,
    required this.userId,
    required this.subject,
    required this.description,
    required this.priority,
    required this.status,
    this.resolutionNotes,
    this.resolvedAt,
    required this.createdAt,
  });

  final String id;
  final String ticketReference;
  final String userId;
  final String subject;
  final String description;
  final String priority;
  final String status;
  final String? resolutionNotes;
  final DateTime? resolvedAt;
  final DateTime createdAt;

  factory SupportTicketModel.fromJson(Map<String, dynamic> json) {
    return SupportTicketModel(
      id: (json['id'] ?? '').toString(),
      ticketReference: (json['ticket_reference'] ?? '').toString(),
      userId: (json['user_id'] ?? '').toString(),
      subject: (json['subject'] ?? '').toString(),
      description: (json['description'] ?? '').toString(),
      priority: (json['priority'] ?? 'medium').toString(),
      status: (json['status'] ?? 'open').toString(),
      resolutionNotes: json['resolution_notes']?.toString(),
      resolvedAt: json['resolved_at'] != null
          ? DateTime.tryParse(json['resolved_at'].toString())
          : null,
      createdAt:
          DateTime.tryParse((json['created_at'] ?? '').toString()) ??
          DateTime.now(),
    );
  }
}

class SupportTicketPageModel {
  const SupportTicketPageModel({
    required this.items,
    required this.page,
    required this.pageSize,
    required this.total,
    required this.hasMore,
  });

  final List<SupportTicketModel> items;
  final int page;
  final int pageSize;
  final int total;
  final bool hasMore;

  factory SupportTicketPageModel.fromJson(Map<String, dynamic> json) {
    final rawItems = (json['items'] as List<dynamic>?) ?? const [];
    return SupportTicketPageModel(
      items: rawItems
          .whereType<Map<String, dynamic>>()
          .map(SupportTicketModel.fromJson)
          .toList(),
      page: (json['page'] as num?)?.toInt() ?? 1,
      pageSize: (json['page_size'] as num?)?.toInt() ?? 20,
      total: (json['total'] as num?)?.toInt() ?? 0,
      hasMore: json['has_more'] == true,
    );
  }
}

class ComplaintModel {
  const ComplaintModel({
    required this.id,
    this.bookingId,
    this.bookingReference,
    required this.complainantId,
    this.againstUserId,
    required this.subject,
    required this.description,
    required this.status,
    this.resolutionNotes,
    this.escalatedForRefund = false,
    this.resolvedAt,
    required this.createdAt,
  });

  final String id;
  final String? bookingId;
  final String? bookingReference;
  final String complainantId;
  final String? againstUserId;
  final String subject;
  final String description;
  final String status;
  final String? resolutionNotes;
  final bool escalatedForRefund;
  final DateTime? resolvedAt;
  final DateTime createdAt;

  factory ComplaintModel.fromJson(Map<String, dynamic> json) {
    return ComplaintModel(
      id: (json['id'] ?? '').toString(),
      bookingId: json['booking_id']?.toString(),
      bookingReference: json['booking_reference']?.toString(),
      complainantId: (json['complainant_id'] ?? '').toString(),
      againstUserId: json['against_user_id']?.toString(),
      subject: (json['subject'] ?? '').toString(),
      description: (json['description'] ?? '').toString(),
      status: (json['status'] ?? 'submitted').toString(),
      resolutionNotes: json['resolution_notes']?.toString(),
      escalatedForRefund: json['escalated_for_refund'] == true,
      resolvedAt: json['resolved_at'] != null
          ? DateTime.tryParse(json['resolved_at'].toString())
          : null,
      createdAt:
          DateTime.tryParse((json['created_at'] ?? '').toString()) ??
          DateTime.now(),
    );
  }
}

class ComplaintPageModel {
  const ComplaintPageModel({
    required this.items,
    required this.page,
    required this.pageSize,
    required this.total,
    required this.hasMore,
  });

  final List<ComplaintModel> items;
  final int page;
  final int pageSize;
  final int total;
  final bool hasMore;

  factory ComplaintPageModel.fromJson(Map<String, dynamic> json) {
    final rawItems = (json['items'] as List<dynamic>?) ?? const [];
    return ComplaintPageModel(
      items: rawItems
          .whereType<Map<String, dynamic>>()
          .map(ComplaintModel.fromJson)
          .toList(),
      page: (json['page'] as num?)?.toInt() ?? 1,
      pageSize: (json['page_size'] as num?)?.toInt() ?? 20,
      total: (json['total'] as num?)?.toInt() ?? 0,
      hasMore: json['has_more'] == true,
    );
  }
}
