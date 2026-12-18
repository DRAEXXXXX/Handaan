class ConversationModel {
  const ConversationModel({
    required this.id,
    required this.customerId,
    required this.customerName,
    required this.vendorId,
    required this.vendorName,
    this.bookingId,
    this.inquiryId,
    this.subject,
    this.lastMessageAt,
    this.lastMessagePreview,
    this.unreadCount = 0,
    required this.createdAt,
  });

  final String id;
  final String customerId;
  final String customerName;
  final String vendorId;
  final String vendorName;
  final String? bookingId;
  final String? inquiryId;
  final String? subject;
  final DateTime? lastMessageAt;
  final String? lastMessagePreview;
  final int unreadCount;
  final DateTime createdAt;

  factory ConversationModel.fromJson(Map<String, dynamic> json) {
    return ConversationModel(
      id: (json['id'] ?? '').toString(),
      customerId: (json['customer_id'] ?? '').toString(),
      customerName: (json['customer_name'] ?? 'Customer').toString(),
      vendorId: (json['vendor_id'] ?? '').toString(),
      vendorName: (json['vendor_name'] ?? 'Vendor').toString(),
      bookingId: json['booking_id']?.toString(),
      inquiryId: json['inquiry_id']?.toString(),
      subject: json['subject']?.toString(),
      lastMessageAt: json['last_message_at'] != null
          ? DateTime.tryParse(json['last_message_at'].toString())
          : null,
      lastMessagePreview: json['last_message_preview']?.toString(),
      unreadCount: (json['unread_count'] as num?)?.toInt() ?? 0,
      createdAt:
          DateTime.tryParse((json['created_at'] ?? '').toString()) ??
          DateTime.now(),
    );
  }
}

class ConversationPageModel {
  const ConversationPageModel({
    required this.items,
    required this.page,
    required this.pageSize,
    required this.total,
    required this.hasMore,
  });

  final List<ConversationModel> items;
  final int page;
  final int pageSize;
  final int total;
  final bool hasMore;

  factory ConversationPageModel.fromJson(Map<String, dynamic> json) {
    final rawItems = (json['items'] as List<dynamic>?) ?? const [];
    return ConversationPageModel(
      items: rawItems
          .whereType<Map<String, dynamic>>()
          .map(ConversationModel.fromJson)
          .toList(),
      page: (json['page'] as num?)?.toInt() ?? 1,
      pageSize: (json['page_size'] as num?)?.toInt() ?? 20,
      total: (json['total'] as num?)?.toInt() ?? 0,
      hasMore: json['has_more'] == true,
    );
  }
}

class MessageModel {
  const MessageModel({
    required this.id,
    required this.conversationId,
    required this.senderUserId,
    required this.senderName,
    required this.senderRole,
    required this.body,
    required this.isRead,
    required this.sentAt,
  });

  final String id;
  final String conversationId;
  final String senderUserId;
  final String senderName;
  final String senderRole;
  final String body;
  final bool isRead;
  final DateTime sentAt;

  factory MessageModel.fromJson(Map<String, dynamic> json) {
    return MessageModel(
      id: (json['id'] ?? '').toString(),
      conversationId: (json['conversation_id'] ?? '').toString(),
      senderUserId: (json['sender_user_id'] ?? '').toString(),
      senderName: (json['sender_name'] ?? 'Participant').toString(),
      senderRole: (json['sender_role'] ?? 'customer').toString(),
      body: (json['body'] ?? '').toString(),
      isRead: json['is_read'] == true,
      sentAt:
          DateTime.tryParse((json['sent_at'] ?? '').toString()) ??
          DateTime.now(),
    );
  }
}

class MessagePageModel {
  const MessagePageModel({
    required this.items,
    required this.page,
    required this.pageSize,
    required this.total,
    required this.hasMore,
  });

  final List<MessageModel> items;
  final int page;
  final int pageSize;
  final int total;
  final bool hasMore;

  factory MessagePageModel.fromJson(Map<String, dynamic> json) {
    final rawItems = (json['items'] as List<dynamic>?) ?? const [];
    return MessagePageModel(
      items: rawItems
          .whereType<Map<String, dynamic>>()
          .map(MessageModel.fromJson)
          .toList(),
      page: (json['page'] as num?)?.toInt() ?? 1,
      pageSize: (json['page_size'] as num?)?.toInt() ?? 50,
      total: (json['total'] as num?)?.toInt() ?? 0,
      hasMore: json['has_more'] == true,
    );
  }
}
