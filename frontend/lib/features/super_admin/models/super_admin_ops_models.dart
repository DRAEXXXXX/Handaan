class SuperAdminOverview {
  const SuperAdminOverview({
    required this.totalCustomers,
    required this.verifiedCustomers,
    required this.unverifiedCustomers,
    required this.pendingVerificationCustomers,
    required this.suspendedOrRestrictedCustomers,
    required this.activeVendors,
    required this.pendingVendorApplications,
    required this.totalServices,
    required this.activeServices,
    required this.pendingReviewServices,
    required this.requiresRevisionServices,
    required this.rejectedOrSuspendedServices,
    required this.totalInquiries,
    required this.totalBookings,
    required this.confirmedOrCompletedBookings,
    required this.totalTransactions,
    required this.settledTransactions,
    required this.grossTransactionVolume,
    required this.totalPlatformCommission,
    required this.pendingPayoutCount,
    required this.pendingPayoutAmount,
    required this.paidPayoutAmount,
    required this.openSupportTickets,
    required this.openComplaints,
    required this.openAdminSupportRequests,
    this.generatedAt,
  });

  final int totalCustomers;
  final int verifiedCustomers;
  final int unverifiedCustomers;
  final int pendingVerificationCustomers;
  final int suspendedOrRestrictedCustomers;
  final int activeVendors;
  final int pendingVendorApplications;
  final int totalServices;
  final int activeServices;
  final int pendingReviewServices;
  final int requiresRevisionServices;
  final int rejectedOrSuspendedServices;
  final int totalInquiries;
  final int totalBookings;
  final int confirmedOrCompletedBookings;
  final int totalTransactions;
  final int settledTransactions;
  final double grossTransactionVolume;
  final double totalPlatformCommission;
  final int pendingPayoutCount;
  final double pendingPayoutAmount;
  final double paidPayoutAmount;
  final int openSupportTickets;
  final int openComplaints;
  final int openAdminSupportRequests;
  final DateTime? generatedAt;

  static int _asInt(dynamic v) => (v as num?)?.toInt() ?? 0;
  static double _asDouble(dynamic v) =>
      double.tryParse(v?.toString() ?? '0') ?? 0.0;

  factory SuperAdminOverview.fromJson(Map<String, dynamic> json) {
    return SuperAdminOverview(
      totalCustomers: _asInt(json['totalCustomers']),
      verifiedCustomers: _asInt(json['verifiedCustomers']),
      unverifiedCustomers: _asInt(json['unverifiedCustomers']),
      pendingVerificationCustomers:
          _asInt(json['pendingVerificationCustomers']),
      suspendedOrRestrictedCustomers:
          _asInt(json['suspendedOrRestrictedCustomers']),
      activeVendors: _asInt(json['activeVendors']),
      pendingVendorApplications: _asInt(json['pendingVendorApplications']),
      totalServices: _asInt(json['totalServices']),
      activeServices: _asInt(json['activeServices']),
      pendingReviewServices: _asInt(json['pendingReviewServices']),
      requiresRevisionServices: _asInt(json['requiresRevisionServices']),
      rejectedOrSuspendedServices: _asInt(json['rejectedOrSuspendedServices']),
      totalInquiries: _asInt(json['totalInquiries']),
      totalBookings: _asInt(json['totalBookings']),
      confirmedOrCompletedBookings:
          _asInt(json['confirmedOrCompletedBookings']),
      totalTransactions: _asInt(json['totalTransactions']),
      settledTransactions: _asInt(json['settledTransactions']),
      grossTransactionVolume: _asDouble(json['grossTransactionVolume']),
      totalPlatformCommission: _asDouble(json['totalPlatformCommission']),
      pendingPayoutCount: _asInt(json['pendingPayoutCount']),
      pendingPayoutAmount: _asDouble(json['pendingPayoutAmount']),
      paidPayoutAmount: _asDouble(json['paidPayoutAmount']),
      openSupportTickets: _asInt(json['openSupportTickets']),
      openComplaints: _asInt(json['openComplaints']),
      openAdminSupportRequests: _asInt(json['openAdminSupportRequests']),
      generatedAt: DateTime.tryParse(json['generatedAt']?.toString() ?? ''),
    );
  }
}

class SuperAdminTransactionItem {
  const SuperAdminTransactionItem({
    required this.id,
    required this.transactionReference,
    required this.bookingId,
    required this.bookingReference,
    required this.bookingType,
    this.serviceTitle,
    required this.vendorId,
    required this.vendorBusinessName,
    required this.customerDisplayName,
    required this.transactionType,
    required this.grossAmount,
    required this.platformFeeAmount,
    required this.commissionRatePercent,
    required this.gatewayFeeAmount,
    required this.vendorPayableAmount,
    required this.currency,
    required this.paymentStatus,
    this.paymentMethod,
    this.gatewayName,
    this.createdAt,
  });

  final String id;
  final String transactionReference;
  final String bookingId;
  final String bookingReference;
  final String bookingType;
  final String? serviceTitle;
  final String vendorId;
  final String vendorBusinessName;
  final String customerDisplayName;
  final String transactionType;
  final double grossAmount;
  final double platformFeeAmount;
  final double commissionRatePercent;
  final double gatewayFeeAmount;
  final double vendorPayableAmount;
  final String currency;
  final String paymentStatus;
  final String? paymentMethod;
  final String? gatewayName;
  final DateTime? createdAt;

  factory SuperAdminTransactionItem.fromJson(Map<String, dynamic> json) {
    return SuperAdminTransactionItem(
      id: json['id']?.toString() ?? '',
      transactionReference: json['transactionReference']?.toString() ?? '',
      bookingId: json['bookingId']?.toString() ?? '',
      bookingReference: json['bookingReference']?.toString() ?? '',
      bookingType: json['bookingType']?.toString() ?? 'direct',
      serviceTitle: json['serviceTitle']?.toString(),
      vendorId: json['vendorId']?.toString() ?? '',
      vendorBusinessName: json['vendorBusinessName']?.toString() ?? '',
      customerDisplayName: json['customerDisplayName']?.toString() ?? '',
      transactionType:
          json['transactionType']?.toString() ?? 'booking_payment',
      grossAmount:
          double.tryParse(json['grossAmount']?.toString() ?? '0') ?? 0.0,
      platformFeeAmount:
          double.tryParse(json['platformFeeAmount']?.toString() ?? '0') ?? 0.0,
      commissionRatePercent:
          double.tryParse(json['commissionRatePercent']?.toString() ?? '10') ??
          10.0,
      gatewayFeeAmount:
          double.tryParse(json['gatewayFeeAmount']?.toString() ?? '0') ?? 0.0,
      vendorPayableAmount:
          double.tryParse(json['vendorPayableAmount']?.toString() ?? '0') ??
          0.0,
      currency: json['currency']?.toString() ?? 'PHP',
      paymentStatus: json['paymentStatus']?.toString() ?? 'pending',
      paymentMethod: json['paymentMethod']?.toString(),
      gatewayName: json['gatewayName']?.toString(),
      createdAt: DateTime.tryParse(json['createdAt']?.toString() ?? ''),
    );
  }
}

class SuperAdminTransactionPage {
  const SuperAdminTransactionPage({
    required this.items,
    required this.total,
    required this.page,
    required this.pageSize,
    required this.totalSettledGross,
    required this.totalPlatformCommission,
  });

  final List<SuperAdminTransactionItem> items;
  final int total;
  final int page;
  final int pageSize;
  final double totalSettledGross;
  final double totalPlatformCommission;

  factory SuperAdminTransactionPage.fromJson(Map<String, dynamic> json) {
    final items = ((json['items'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(SuperAdminTransactionItem.fromJson)
        .toList();
    return SuperAdminTransactionPage(
      items: items,
      total: (json['total'] as num?)?.toInt() ?? items.length,
      page: (json['page'] as num?)?.toInt() ?? 1,
      pageSize: (json['pageSize'] as num?)?.toInt() ?? 20,
      totalSettledGross:
          double.tryParse(json['totalSettledGross']?.toString() ?? '0') ?? 0.0,
      totalPlatformCommission:
          double.tryParse(json['totalPlatformCommission']?.toString() ?? '0') ??
          0.0,
    );
  }
}

class SuperAdminPayoutItem {
  const SuperAdminPayoutItem({
    required this.id,
    required this.payoutReference,
    required this.transactionId,
    required this.transactionReference,
    required this.bookingReference,
    required this.vendorId,
    required this.vendorBusinessName,
    required this.payoutMethodLabel,
    this.grossAmount = 0.0,
    this.platformFeeAmount = 0.0,
    required this.amount,
    required this.currency,
    required this.status,
    this.gatewayPayoutReference,
    this.adminNotes,
    this.disbursedByAdminId,
    this.disbursedAt,
    this.createdAt,
  });

  final String id;
  final String payoutReference;
  final String transactionId;
  final String transactionReference;
  final String bookingReference;
  final String vendorId;
  final String vendorBusinessName;
  final String payoutMethodLabel;
  final double grossAmount;
  final double platformFeeAmount;
  final double amount;
  final String currency;
  final String status;
  final String? gatewayPayoutReference;
  final String? adminNotes;
  final String? disbursedByAdminId;
  final DateTime? disbursedAt;
  final DateTime? createdAt;

  factory SuperAdminPayoutItem.fromJson(Map<String, dynamic> json) {
    return SuperAdminPayoutItem(
      id: json['id']?.toString() ?? '',
      payoutReference: json['payoutReference']?.toString() ?? '',
      transactionId: json['transactionId']?.toString() ?? '',
      transactionReference: json['transactionReference']?.toString() ?? '',
      bookingReference: json['bookingReference']?.toString() ?? '',
      vendorId: json['vendorId']?.toString() ?? '',
      vendorBusinessName: json['vendorBusinessName']?.toString() ?? '',
      payoutMethodLabel: json['payoutMethodLabel']?.toString() ?? '',
      grossAmount: double.tryParse(json['grossAmount']?.toString() ?? '0') ?? 0.0,
      platformFeeAmount:
          double.tryParse(json['platformFeeAmount']?.toString() ?? '0') ?? 0.0,
      amount: double.tryParse(json['amount']?.toString() ?? '0') ?? 0.0,
      currency: json['currency']?.toString() ?? 'PHP',
      status: json['status']?.toString() ?? 'pending',
      gatewayPayoutReference: json['gatewayPayoutReference']?.toString(),
      adminNotes: json['adminNotes']?.toString(),
      disbursedByAdminId: json['disbursedByAdminId']?.toString(),
      disbursedAt: DateTime.tryParse(json['disbursedAt']?.toString() ?? ''),
      createdAt: DateTime.tryParse(json['createdAt']?.toString() ?? ''),
    );
  }
}

class SuperAdminPayoutPage {
  const SuperAdminPayoutPage({
    required this.items,
    required this.total,
    required this.page,
    required this.pageSize,
    required this.totalPendingAmount,
    this.totalScheduledAmount = 0.0,
    required this.totalPaidAmount,
    this.totalCancelledAmount = 0.0,
  });

  final List<SuperAdminPayoutItem> items;
  final int total;
  final int page;
  final int pageSize;
  final double totalPendingAmount;
  final double totalScheduledAmount;
  final double totalPaidAmount;
  final double totalCancelledAmount;

  factory SuperAdminPayoutPage.fromJson(Map<String, dynamic> json) {
    final items = ((json['items'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(SuperAdminPayoutItem.fromJson)
        .toList();
    return SuperAdminPayoutPage(
      items: items,
      total: (json['total'] as num?)?.toInt() ?? items.length,
      page: (json['page'] as num?)?.toInt() ?? 1,
      pageSize: (json['pageSize'] as num?)?.toInt() ?? 20,
      totalPendingAmount:
          double.tryParse(json['totalPendingAmount']?.toString() ?? '0') ?? 0.0,
      totalScheduledAmount:
          double.tryParse(json['totalScheduledAmount']?.toString() ?? '0') ??
          0.0,
      totalPaidAmount:
          double.tryParse(json['totalPaidAmount']?.toString() ?? '0') ?? 0.0,
      totalCancelledAmount:
          double.tryParse(json['totalCancelledAmount']?.toString() ?? '0') ??
          0.0,
    );
  }
}

class SuperAdminSupportRequestItem {
  const SuperAdminSupportRequestItem({
    required this.id,
    required this.requestReference,
    required this.submittedByAdminId,
    required this.submittedByName,
    required this.submittedByEmail,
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
  final String submittedByName;
  final String submittedByEmail;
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

  factory SuperAdminSupportRequestItem.fromJson(Map<String, dynamic> json) {
    return SuperAdminSupportRequestItem(
      id: json['id']?.toString() ?? '',
      requestReference: json['requestReference']?.toString() ?? '',
      submittedByAdminId: json['submittedByAdminId']?.toString() ?? '',
      submittedByName: json['submittedByName']?.toString() ?? '',
      submittedByEmail: json['submittedByEmail']?.toString() ?? '',
      assignedSuperAdminId: json['assignedSuperAdminId']?.toString(),
      assignedSuperAdminName: json['assignedSuperAdminName']?.toString(),
      category: json['category']?.toString() ?? 'operational',
      subject: json['subject']?.toString() ?? '',
      description: json['description']?.toString() ?? '',
      priority: json['priority']?.toString() ?? 'medium',
      status: json['status']?.toString() ?? 'open',
      responseNotes: json['responseNotes']?.toString(),
      resolvedAt: DateTime.tryParse(json['resolvedAt']?.toString() ?? ''),
      createdAt: DateTime.tryParse(json['createdAt']?.toString() ?? ''),
      updatedAt: DateTime.tryParse(json['updatedAt']?.toString() ?? ''),
    );
  }
}

class SuperAdminSupportRequestPage {
  const SuperAdminSupportRequestPage({
    required this.items,
    required this.total,
    required this.page,
    required this.pageSize,
  });

  final List<SuperAdminSupportRequestItem> items;
  final int total;
  final int page;
  final int pageSize;

  factory SuperAdminSupportRequestPage.fromJson(Map<String, dynamic> json) {
    final items = ((json['items'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(SuperAdminSupportRequestItem.fromJson)
        .toList();
    return SuperAdminSupportRequestPage(
      items: items,
      total: (json['total'] as num?)?.toInt() ?? items.length,
      page: (json['page'] as num?)?.toInt() ?? 1,
      pageSize: (json['pageSize'] as num?)?.toInt() ?? 20,
    );
  }
}

class SuperAdminRefundItem {
  const SuperAdminRefundItem({
    required this.id,
    required this.refundReference,
    required this.bookingId,
    required this.bookingReference,
    this.serviceTitle,
    required this.customerId,
    required this.customerDisplayName,
    required this.vendorId,
    required this.vendorBusinessName,
    required this.paymentId,
    required this.paymentReference,
    this.paymentMethod,
    required this.gatewayName,
    this.gatewayTransactionReference,
    required this.transactionId,
    required this.amount,
    required this.currency,
    required this.reason,
    required this.status,
    this.gatewayRefundReference,
    this.decisionReason,
    this.failureReason,
    this.payoutStatus,
    this.processedAt,
    this.createdAt,
  });

  final String id;
  final String refundReference;
  final String bookingId;
  final String bookingReference;
  final String? serviceTitle;
  final String customerId;
  final String customerDisplayName;
  final String vendorId;
  final String vendorBusinessName;
  final String paymentId;
  final String paymentReference;
  final String? paymentMethod;
  final String gatewayName;
  final String? gatewayTransactionReference;
  final String transactionId;
  final double amount;
  final String currency;
  final String reason;
  final String status;
  final String? gatewayRefundReference;
  final String? decisionReason;
  final String? failureReason;
  final String? payoutStatus;
  final DateTime? processedAt;
  final DateTime? createdAt;

  factory SuperAdminRefundItem.fromJson(Map<String, dynamic> json) {
    return SuperAdminRefundItem(
      id: json['id']?.toString() ?? '',
      refundReference: json['refundReference']?.toString() ?? '',
      bookingId: json['bookingId']?.toString() ?? '',
      bookingReference: json['bookingReference']?.toString() ?? '',
      serviceTitle: json['serviceTitle']?.toString(),
      customerId: json['customerId']?.toString() ?? '',
      customerDisplayName: json['customerDisplayName']?.toString() ?? '',
      vendorId: json['vendorId']?.toString() ?? '',
      vendorBusinessName: json['vendorBusinessName']?.toString() ?? '',
      paymentId: json['paymentId']?.toString() ?? '',
      paymentReference: json['paymentReference']?.toString() ?? '',
      paymentMethod: json['paymentMethod']?.toString(),
      gatewayName: json['gatewayName']?.toString() ?? '',
      gatewayTransactionReference:
          json['gatewayTransactionReference']?.toString(),
      transactionId: json['transactionId']?.toString() ?? '',
      amount: double.tryParse(json['amount']?.toString() ?? '0') ?? 0.0,
      currency: json['currency']?.toString() ?? 'PHP',
      reason: json['reason']?.toString() ?? '',
      status: json['status']?.toString() ?? 'requested',
      gatewayRefundReference: json['gatewayRefundReference']?.toString(),
      decisionReason: json['decisionReason']?.toString(),
      failureReason: json['failureReason']?.toString(),
      payoutStatus: json['payoutStatus']?.toString(),
      processedAt: DateTime.tryParse(json['processedAt']?.toString() ?? ''),
      createdAt: DateTime.tryParse(json['createdAt']?.toString() ?? ''),
    );
  }
}

class SuperAdminRefundPage {
  const SuperAdminRefundPage({
    required this.items,
    required this.total,
    required this.page,
    required this.pageSize,
    required this.pendingCount,
  });

  final List<SuperAdminRefundItem> items;
  final int total;
  final int page;
  final int pageSize;
  final int pendingCount;

  factory SuperAdminRefundPage.fromJson(Map<String, dynamic> json) {
    final items = ((json['items'] as List<dynamic>?) ?? const [])
        .whereType<Map<String, dynamic>>()
        .map(SuperAdminRefundItem.fromJson)
        .toList();
    return SuperAdminRefundPage(
      items: items,
      total: (json['total'] as num?)?.toInt() ?? items.length,
      page: (json['page'] as num?)?.toInt() ?? 1,
      pageSize: (json['pageSize'] as num?)?.toInt() ?? 20,
      pendingCount: (json['pendingCount'] as num?)?.toInt() ?? 0,
    );
  }
}


class SuperAdminFinancialPeriodRow {
  const SuperAdminFinancialPeriodRow({
    required this.periodKey,
    required this.transactionCount,
    required this.grossPaymentVolume,
    required this.platformCommissionsEarned,
    required this.netVendorEarnings,
    required this.gatewayFeesRecorded,
    required this.refundedAmount,
    required this.completedPayoutAmount,
  });

  final String periodKey;
  final int transactionCount;
  final double grossPaymentVolume;
  final double platformCommissionsEarned;
  final double netVendorEarnings;
  final double gatewayFeesRecorded;
  final double refundedAmount;
  final double completedPayoutAmount;

  factory SuperAdminFinancialPeriodRow.fromJson(Map<String, dynamic> json) {
    return SuperAdminFinancialPeriodRow(
      periodKey: json['periodKey']?.toString() ?? '',
      transactionCount: (json['transactionCount'] as num?)?.toInt() ?? 0,
      grossPaymentVolume:
          double.tryParse(json['grossPaymentVolume']?.toString() ?? '0') ?? 0.0,
      platformCommissionsEarned:
          double.tryParse(
            json['platformCommissionsEarned']?.toString() ?? '0',
          ) ??
          0.0,
      netVendorEarnings:
          double.tryParse(json['netVendorEarnings']?.toString() ?? '0') ?? 0.0,
      gatewayFeesRecorded:
          double.tryParse(json['gatewayFeesRecorded']?.toString() ?? '0') ??
          0.0,
      refundedAmount:
          double.tryParse(json['refundedAmount']?.toString() ?? '0') ?? 0.0,
      completedPayoutAmount:
          double.tryParse(json['completedPayoutAmount']?.toString() ?? '0') ??
          0.0,
    );
  }
}

class SuperAdminFinancialOverview {
  const SuperAdminFinancialOverview({
    required this.currency,
    required this.totalGrossPaymentVolume,
    required this.totalPlatformCommissionsEarned,
    required this.totalNetVendorEarnings,
    required this.totalGatewayFeesRecorded,
    required this.totalSuccessfulPayments,
    required this.successfulPaymentCount,
    required this.totalPendingPayments,
    required this.pendingPaymentCount,
    required this.totalRefundedAmounts,
    required this.totalPendingRefunds,
    required this.pendingRefundCount,
    required this.totalCompletedRefunds,
    required this.completedRefundCount,
    required this.totalPendingPayouts,
    required this.pendingPayoutCount,
    required this.totalCompletedPayouts,
    required this.completedPayoutCount,
    required this.totalCancelledPayouts,
    required this.cancelledPayoutCount,
    required this.dailySummaries,
    required this.monthlySummaries,
  });

  final String currency;
  final double totalGrossPaymentVolume;
  final double totalPlatformCommissionsEarned;
  final double totalNetVendorEarnings;
  final double totalGatewayFeesRecorded;
  final double totalSuccessfulPayments;
  final int successfulPaymentCount;
  final double totalPendingPayments;
  final int pendingPaymentCount;
  final double totalRefundedAmounts;
  final double totalPendingRefunds;
  final int pendingRefundCount;
  final double totalCompletedRefunds;
  final int completedRefundCount;
  final double totalPendingPayouts;
  final int pendingPayoutCount;
  final double totalCompletedPayouts;
  final int completedPayoutCount;
  final double totalCancelledPayouts;
  final int cancelledPayoutCount;
  final List<SuperAdminFinancialPeriodRow> dailySummaries;
  final List<SuperAdminFinancialPeriodRow> monthlySummaries;

  factory SuperAdminFinancialOverview.fromJson(Map<String, dynamic> json) {
    return SuperAdminFinancialOverview(
      currency: json['currency']?.toString() ?? 'PHP',
      totalGrossPaymentVolume:
          double.tryParse(json['totalGrossPaymentVolume']?.toString() ?? '0') ??
          0.0,
      totalPlatformCommissionsEarned:
          double.tryParse(
            json['totalPlatformCommissionsEarned']?.toString() ?? '0',
          ) ??
          0.0,
      totalNetVendorEarnings:
          double.tryParse(json['totalNetVendorEarnings']?.toString() ?? '0') ??
          0.0,
      totalGatewayFeesRecorded:
          double.tryParse(json['totalGatewayFeesRecorded']?.toString() ?? '0') ??
          0.0,
      totalSuccessfulPayments:
          double.tryParse(json['totalSuccessfulPayments']?.toString() ?? '0') ??
          0.0,
      successfulPaymentCount:
          (json['successfulPaymentCount'] as num?)?.toInt() ?? 0,
      totalPendingPayments:
          double.tryParse(json['totalPendingPayments']?.toString() ?? '0') ??
          0.0,
      pendingPaymentCount: (json['pendingPaymentCount'] as num?)?.toInt() ?? 0,
      totalRefundedAmounts:
          double.tryParse(json['totalRefundedAmounts']?.toString() ?? '0') ??
          0.0,
      totalPendingRefunds:
          double.tryParse(json['totalPendingRefunds']?.toString() ?? '0') ?? 0.0,
      pendingRefundCount: (json['pendingRefundCount'] as num?)?.toInt() ?? 0,
      totalCompletedRefunds:
          double.tryParse(json['totalCompletedRefunds']?.toString() ?? '0') ??
          0.0,
      completedRefundCount:
          (json['completedRefundCount'] as num?)?.toInt() ?? 0,
      totalPendingPayouts:
          double.tryParse(json['totalPendingPayouts']?.toString() ?? '0') ?? 0.0,
      pendingPayoutCount: (json['pendingPayoutCount'] as num?)?.toInt() ?? 0,
      totalCompletedPayouts:
          double.tryParse(json['totalCompletedPayouts']?.toString() ?? '0') ??
          0.0,
      completedPayoutCount:
          (json['completedPayoutCount'] as num?)?.toInt() ?? 0,
      totalCancelledPayouts:
          double.tryParse(json['totalCancelledPayouts']?.toString() ?? '0') ??
          0.0,
      cancelledPayoutCount:
          (json['cancelledPayoutCount'] as num?)?.toInt() ?? 0,
      dailySummaries: ((json['dailySummaries'] as List<dynamic>?) ?? const [])
          .whereType<Map<String, dynamic>>()
          .map(SuperAdminFinancialPeriodRow.fromJson)
          .toList(),
      monthlySummaries:
          ((json['monthlySummaries'] as List<dynamic>?) ?? const [])
              .whereType<Map<String, dynamic>>()
              .map(SuperAdminFinancialPeriodRow.fromJson)
              .toList(),
    );
  }
}
