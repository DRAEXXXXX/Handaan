class AccountRestrictionItem {
  const AccountRestrictionItem({
    required this.id,
    required this.userId,
    required this.issuedByAdminId,
    required this.restrictionType,
    required this.reason,
    required this.startsAt,
    this.endsAt,
    required this.isActive,
  });

  final String id;
  final String userId;
  final String issuedByAdminId;
  final String restrictionType;
  final String reason;
  final DateTime? startsAt;
  final DateTime? endsAt;
  final bool isActive;

  factory AccountRestrictionItem.fromJson(Map<String, dynamic> json) {
    return AccountRestrictionItem(
      id: json['id']?.toString() ?? '',
      userId: json['user_id']?.toString() ?? '',
      issuedByAdminId: json['issued_by_admin_id']?.toString() ?? '',
      restrictionType: json['restriction_type']?.toString() ?? 'warning',
      reason: json['reason']?.toString() ?? '',
      startsAt: DateTime.tryParse(json['starts_at']?.toString() ?? ''),
      endsAt: DateTime.tryParse(json['ends_at']?.toString() ?? ''),
      isActive: json['is_active'] == true,
    );
  }
}

class ReviewDecisionHistoryItem {
  const ReviewDecisionHistoryItem({
    required this.id,
    required this.reviewerAdminId,
    required this.decision,
    this.reason,
    this.reviewedAt,
  });

  final String id;
  final String reviewerAdminId;
  final String decision;
  final String? reason;
  final DateTime? reviewedAt;

  factory ReviewDecisionHistoryItem.fromJson(Map<String, dynamic> json) {
    return ReviewDecisionHistoryItem(
      id: json['id']?.toString() ?? '',
      reviewerAdminId: json['reviewer_admin_id']?.toString() ?? '',
      decision: json['decision']?.toString() ?? '',
      reason: json['reason']?.toString(),
      reviewedAt: DateTime.tryParse(json['reviewed_at']?.toString() ?? ''),
    );
  }
}

class AdminCustomerSummary {
  const AdminCustomerSummary({
    required this.userId,
    required this.email,
    required this.username,
    required this.fullName,
    required this.accountStatus,
    required this.verificationStatus,
    required this.isApprovedVendor,
    required this.activeRestrictionsCount,
    required this.bookingsCount,
    this.createdAt,
  });

  final String userId;
  final String email;
  final String username;
  final String fullName;
  final String accountStatus;
  final String verificationStatus;
  final bool isApprovedVendor;
  final int activeRestrictionsCount;
  final int bookingsCount;
  final DateTime? createdAt;

  factory AdminCustomerSummary.fromJson(Map<String, dynamic> json) {
    return AdminCustomerSummary(
      userId: json['user_id']?.toString() ?? '',
      email: json['email']?.toString() ?? '',
      username: json['username']?.toString() ?? '',
      fullName: json['full_name']?.toString() ?? '',
      accountStatus: json['account_status']?.toString() ?? 'unverified',
      verificationStatus:
          json['verification_status']?.toString() ?? 'unverified',
      isApprovedVendor: json['is_approved_vendor'] == true,
      activeRestrictionsCount:
          (json['active_restrictions_count'] as num?)?.toInt() ?? 0,
      bookingsCount: (json['bookings_count'] as num?)?.toInt() ?? 0,
      createdAt: DateTime.tryParse(json['created_at']?.toString() ?? ''),
    );
  }
}

class AdminCustomerDetail {
  const AdminCustomerDetail({
    required this.userId,
    required this.email,
    required this.username,
    required this.firstName,
    required this.lastName,
    required this.accountStatus,
    required this.emailVerified,
    required this.phoneVerified,
    required this.verificationStatus,
    required this.isApprovedVendor,
    required this.bookingsCount,
    required this.inquiriesCount,
    this.latestVerificationId,
    required this.verificationHistory,
    required this.restrictions,
    this.createdAt,
  });

  final String userId;
  final String email;
  final String username;
  final String firstName;
  final String lastName;
  final String accountStatus;
  final bool emailVerified;
  final bool phoneVerified;
  final String verificationStatus;
  final bool isApprovedVendor;
  final int bookingsCount;
  final int inquiriesCount;
  final String? latestVerificationId;
  final List<ReviewDecisionHistoryItem> verificationHistory;
  final List<AccountRestrictionItem> restrictions;
  final DateTime? createdAt;

  String get fullName => '$firstName $lastName'.trim();

  factory AdminCustomerDetail.fromJson(Map<String, dynamic> json) {
    final verHist =
        (json['verification_history'] as List<dynamic>?) ?? const [];
    final restr = (json['restrictions'] as List<dynamic>?) ?? const [];
    return AdminCustomerDetail(
      userId: json['user_id']?.toString() ?? '',
      email: json['email']?.toString() ?? '',
      username: json['username']?.toString() ?? '',
      firstName: json['first_name']?.toString() ?? '',
      lastName: json['last_name']?.toString() ?? '',
      accountStatus: json['account_status']?.toString() ?? 'unverified',
      emailVerified: json['email_verified'] == true,
      phoneVerified: json['phone_verified'] == true,
      verificationStatus:
          json['verification_status']?.toString() ?? 'unverified',
      isApprovedVendor: json['is_approved_vendor'] == true,
      bookingsCount: (json['bookings_count'] as num?)?.toInt() ?? 0,
      inquiriesCount: (json['inquiries_count'] as num?)?.toInt() ?? 0,
      latestVerificationId: json['latest_verification_id']?.toString(),
      verificationHistory: verHist
          .whereType<Map<String, dynamic>>()
          .map(ReviewDecisionHistoryItem.fromJson)
          .toList(),
      restrictions: restr
          .whereType<Map<String, dynamic>>()
          .map(AccountRestrictionItem.fromJson)
          .toList(),
      createdAt: DateTime.tryParse(json['created_at']?.toString() ?? ''),
    );
  }
}

class ServiceModerationHistoryItem {
  const ServiceModerationHistoryItem({
    required this.id,
    required this.reviewerAdminId,
    required this.previousStatus,
    required this.newStatus,
    this.reason,
    this.reviewedAt,
  });

  final String id;
  final String reviewerAdminId;
  final String previousStatus;
  final String newStatus;
  final String? reason;
  final DateTime? reviewedAt;

  factory ServiceModerationHistoryItem.fromJson(Map<String, dynamic> json) {
    return ServiceModerationHistoryItem(
      id: json['id']?.toString() ?? '',
      reviewerAdminId: json['reviewer_admin_id']?.toString() ?? '',
      previousStatus: json['previous_status']?.toString() ?? '',
      newStatus: json['new_status']?.toString() ?? '',
      reason: json['reason']?.toString(),
      reviewedAt: DateTime.tryParse(json['reviewed_at']?.toString() ?? ''),
    );
  }
}

class AdminServiceQueueItem {
  const AdminServiceQueueItem({
    required this.serviceId,
    required this.vendorId,
    required this.vendorBusinessName,
    required this.categoryName,
    required this.name,
    required this.specialty,
    required this.startingPrice,
    required this.pricingMethod,
    required this.status,
    this.moderationNotes,
    this.reviewedAt,
    this.createdAt,
  });

  final String serviceId;
  final String vendorId;
  final String vendorBusinessName;
  final String categoryName;
  final String name;
  final String specialty;
  final double startingPrice;
  final String pricingMethod;
  final String status;
  final String? moderationNotes;
  final DateTime? reviewedAt;
  final DateTime? createdAt;

  factory AdminServiceQueueItem.fromJson(Map<String, dynamic> json) {
    return AdminServiceQueueItem(
      serviceId: json['service_id']?.toString() ?? '',
      vendorId: json['vendor_id']?.toString() ?? '',
      vendorBusinessName: json['vendor_business_name']?.toString() ?? '',
      categoryName: json['category_name']?.toString() ?? '',
      name: json['name']?.toString() ?? '',
      specialty: json['specialty']?.toString() ?? '',
      startingPrice: double.tryParse(json['starting_price']?.toString() ?? '0') ?? 0,
      pricingMethod: json['pricing_method']?.toString() ?? 'fixed',
      status: json['status']?.toString() ?? 'pending_review',
      moderationNotes: json['moderation_notes']?.toString(),
      reviewedAt: DateTime.tryParse(json['reviewed_at']?.toString() ?? ''),
      createdAt: DateTime.tryParse(json['created_at']?.toString() ?? ''),
    );
  }
}

class AdminServiceDetail {
  const AdminServiceDetail({
    required this.serviceId,
    required this.vendorId,
    required this.vendorBusinessName,
    required this.categoryName,
    required this.name,
    required this.description,
    required this.specialty,
    required this.startingPrice,
    required this.pricingMethod,
    required this.status,
    required this.serviceCoverage,
    this.additionalRequirements,
    this.moderationNotes,
    this.reviewedByAdminId,
    this.reviewedAt,
    required this.packages,
    required this.images,
    required this.moderationHistory,
  });

  final String serviceId;
  final String vendorId;
  final String vendorBusinessName;
  final String categoryName;
  final String name;
  final String description;
  final String specialty;
  final double startingPrice;
  final String pricingMethod;
  final String status;
  final String serviceCoverage;
  final String? additionalRequirements;
  final String? moderationNotes;
  final String? reviewedByAdminId;
  final DateTime? reviewedAt;
  final List<Map<String, dynamic>> packages;
  final List<Map<String, dynamic>> images;
  final List<ServiceModerationHistoryItem> moderationHistory;

  factory AdminServiceDetail.fromJson(Map<String, dynamic> json) {
    return AdminServiceDetail(
      serviceId: json['service_id']?.toString() ?? '',
      vendorId: json['vendor_id']?.toString() ?? '',
      vendorBusinessName: json['vendor_business_name']?.toString() ?? '',
      categoryName: json['category_name']?.toString() ?? '',
      name: json['name']?.toString() ?? '',
      description: json['description']?.toString() ?? '',
      specialty: json['specialty']?.toString() ?? '',
      startingPrice: double.tryParse(json['starting_price']?.toString() ?? '0') ?? 0,
      pricingMethod: json['pricing_method']?.toString() ?? 'fixed',
      status: json['status']?.toString() ?? 'pending_review',
      serviceCoverage: json['service_coverage']?.toString() ?? '',
      additionalRequirements: json['additional_requirements']?.toString(),
      moderationNotes: json['moderation_notes']?.toString(),
      reviewedByAdminId: json['reviewed_by_admin_id']?.toString(),
      reviewedAt: DateTime.tryParse(json['reviewed_at']?.toString() ?? ''),
      packages: ((json['packages'] as List<dynamic>?) ?? const [])
          .whereType<Map<String, dynamic>>()
          .toList(),
      images: ((json['images'] as List<dynamic>?) ?? const [])
          .whereType<Map<String, dynamic>>()
          .toList(),
      moderationHistory:
          ((json['moderation_history'] as List<dynamic>?) ?? const [])
              .whereType<Map<String, dynamic>>()
              .map(ServiceModerationHistoryItem.fromJson)
              .toList(),
    );
  }
}

class AdminSupportTicketItem {
  const AdminSupportTicketItem({
    required this.id,
    required this.ticketReference,
    required this.userId,
    required this.userName,
    required this.userEmail,
    this.assignedAdminId,
    required this.subject,
    required this.description,
    required this.priority,
    required this.status,
    this.resolutionNotes,
    this.resolvedAt,
    this.createdAt,
  });

  final String id;
  final String ticketReference;
  final String userId;
  final String userName;
  final String userEmail;
  final String? assignedAdminId;
  final String subject;
  final String description;
  final String priority;
  final String status;
  final String? resolutionNotes;
  final DateTime? resolvedAt;
  final DateTime? createdAt;

  factory AdminSupportTicketItem.fromJson(Map<String, dynamic> json) {
    return AdminSupportTicketItem(
      id: json['id']?.toString() ?? '',
      ticketReference: json['ticket_reference']?.toString() ?? '',
      userId: json['user_id']?.toString() ?? '',
      userName: json['user_name']?.toString() ?? '',
      userEmail: json['user_email']?.toString() ?? '',
      assignedAdminId: json['assigned_admin_id']?.toString(),
      subject: json['subject']?.toString() ?? '',
      description: json['description']?.toString() ?? '',
      priority: json['priority']?.toString() ?? 'medium',
      status: json['status']?.toString() ?? 'open',
      resolutionNotes: json['resolution_notes']?.toString(),
      resolvedAt: DateTime.tryParse(json['resolved_at']?.toString() ?? ''),
      createdAt: DateTime.tryParse(json['created_at']?.toString() ?? ''),
    );
  }
}

class AdminComplaintItem {
  const AdminComplaintItem({
    required this.id,
    this.bookingId,
    this.bookingReference,
    required this.complainantId,
    required this.complainantName,
    this.againstUserId,
    this.againstUserName,
    this.assignedAdminId,
    required this.subject,
    required this.description,
    required this.status,
    this.resolutionNotes,
    required this.escalatedForRefund,
    this.resolvedAt,
    this.createdAt,
  });

  final String id;
  final String? bookingId;
  final String? bookingReference;
  final String complainantId;
  final String complainantName;
  final String? againstUserId;
  final String? againstUserName;
  final String? assignedAdminId;
  final String subject;
  final String description;
  final String status;
  final String? resolutionNotes;
  final bool escalatedForRefund;
  final DateTime? resolvedAt;
  final DateTime? createdAt;

  factory AdminComplaintItem.fromJson(Map<String, dynamic> json) {
    return AdminComplaintItem(
      id: json['id']?.toString() ?? '',
      bookingId: json['booking_id']?.toString(),
      bookingReference: json['booking_reference']?.toString(),
      complainantId: json['complainant_id']?.toString() ?? '',
      complainantName: json['complainant_name']?.toString() ?? '',
      againstUserId: json['against_user_id']?.toString(),
      againstUserName: json['against_user_name']?.toString(),
      assignedAdminId: json['assigned_admin_id']?.toString(),
      subject: json['subject']?.toString() ?? '',
      description: json['description']?.toString() ?? '',
      status: json['status']?.toString() ?? 'submitted',
      resolutionNotes: json['resolution_notes']?.toString(),
      escalatedForRefund: json['escalated_for_refund'] == true,
      resolvedAt: DateTime.tryParse(json['resolved_at']?.toString() ?? ''),
      createdAt: DateTime.tryParse(json['created_at']?.toString() ?? ''),
    );
  }
}

class AdminReviewItem {
  const AdminReviewItem({
    required this.id,
    required this.bookingId,
    required this.bookingReference,
    required this.customerId,
    required this.customerName,
    required this.vendorId,
    required this.vendorBusinessName,
    required this.ratingScore,
    this.title,
    this.comment,
    required this.isPublished,
    this.moderatedByAdminId,
    this.moderationReason,
    this.moderatedAt,
    this.createdAt,
  });

  final String id;
  final String bookingId;
  final String bookingReference;
  final String customerId;
  final String customerName;
  final String vendorId;
  final String vendorBusinessName;
  final int ratingScore;
  final String? title;
  final String? comment;
  final bool isPublished;
  final String? moderatedByAdminId;
  final String? moderationReason;
  final DateTime? moderatedAt;
  final DateTime? createdAt;

  factory AdminReviewItem.fromJson(Map<String, dynamic> json) {
    return AdminReviewItem(
      id: json['id']?.toString() ?? '',
      bookingId: json['booking_id']?.toString() ?? '',
      bookingReference: json['booking_reference']?.toString() ?? '',
      customerId: json['customer_id']?.toString() ?? '',
      customerName: json['customer_name']?.toString() ?? '',
      vendorId: json['vendor_id']?.toString() ?? '',
      vendorBusinessName: json['vendor_business_name']?.toString() ?? '',
      ratingScore: (json['rating_score'] as num?)?.toInt() ?? 0,
      title: json['title']?.toString(),
      comment: json['comment']?.toString(),
      isPublished: json['is_published'] != false,
      moderatedByAdminId: json['moderated_by_admin_id']?.toString(),
      moderationReason: json['moderation_reason']?.toString(),
      moderatedAt: DateTime.tryParse(json['moderated_at']?.toString() ?? ''),
      createdAt: DateTime.tryParse(json['created_at']?.toString() ?? ''),
    );
  }
}

class AdminSupportRequestItem {
  const AdminSupportRequestItem({
    required this.id,
    required this.requestReference,
    required this.submittedByAdminId,
    this.assignedSuperAdminId,
    this.assignedSuperAdminName,
    required this.category,
    required this.subject,
    required this.description,
    required this.priority,
    required this.status,
    this.responseNotes,
    this.resolvedAt,
    this.createdAt,
    this.updatedAt,
  });

  final String id;
  final String requestReference;
  final String submittedByAdminId;
  final String? assignedSuperAdminId;
  final String? assignedSuperAdminName;
  final String category;
  final String subject;
  final String description;
  final String priority;
  final String status;
  final String? responseNotes;
  final DateTime? resolvedAt;
  final DateTime? createdAt;
  final DateTime? updatedAt;

  factory AdminSupportRequestItem.fromJson(Map<String, dynamic> json) {
    return AdminSupportRequestItem(
      id: json['id']?.toString() ?? '',
      requestReference: json['request_reference']?.toString() ?? '',
      submittedByAdminId: json['submitted_by_admin_id']?.toString() ?? '',
      assignedSuperAdminId: json['assigned_super_admin_id']?.toString(),
      assignedSuperAdminName: json['assigned_super_admin_name']?.toString(),
      category: json['category']?.toString() ?? 'operational',
      subject: json['subject']?.toString() ?? '',
      description: json['description']?.toString() ?? '',
      priority: json['priority']?.toString() ?? 'medium',
      status: json['status']?.toString() ?? 'open',
      responseNotes: json['response_notes']?.toString(),
      resolvedAt: DateTime.tryParse(json['resolved_at']?.toString() ?? ''),
      createdAt: DateTime.tryParse(json['created_at']?.toString() ?? ''),
      updatedAt: DateTime.tryParse(json['updated_at']?.toString() ?? ''),
    );
  }
}
