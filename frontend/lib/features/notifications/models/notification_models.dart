class NotificationModel {
  const NotificationModel({
    required this.id,
    required this.notificationType,
    required this.title,
    required this.body,
    this.referenceEntity,
    this.referenceId,
    required this.isRead,
    this.readAt,
    required this.createdAt,
  });

  final String id;
  final String notificationType;
  final String title;
  final String body;
  final String? referenceEntity;
  final String? referenceId;
  final bool isRead;
  final DateTime? readAt;
  final DateTime createdAt;

  factory NotificationModel.fromJson(Map<String, dynamic> json) {
    return NotificationModel(
      id: (json['id'] ?? '').toString(),
      notificationType: (json['notification_type'] ?? '').toString(),
      title: (json['title'] ?? '').toString(),
      body: (json['body'] ?? '').toString(),
      referenceEntity: json['reference_entity']?.toString(),
      referenceId: json['reference_id']?.toString(),
      isRead: json['is_read'] == true,
      readAt: json['read_at'] != null
          ? DateTime.tryParse(json['read_at'].toString())
          : null,
      createdAt:
          DateTime.tryParse((json['created_at'] ?? '').toString()) ??
          DateTime.now(),
    );
  }
}

class NotificationPageModel {
  const NotificationPageModel({
    required this.items,
    required this.page,
    required this.pageSize,
    required this.total,
    required this.unreadCount,
    required this.hasMore,
  });

  final List<NotificationModel> items;
  final int page;
  final int pageSize;
  final int total;
  final int unreadCount;
  final bool hasMore;

  factory NotificationPageModel.fromJson(Map<String, dynamic> json) {
    final rawItems = (json['items'] as List<dynamic>?) ?? const [];
    return NotificationPageModel(
      items: rawItems
          .whereType<Map<String, dynamic>>()
          .map(NotificationModel.fromJson)
          .toList(),
      page: (json['page'] as num?)?.toInt() ?? 1,
      pageSize: (json['page_size'] as num?)?.toInt() ?? 20,
      total: (json['total'] as num?)?.toInt() ?? 0,
      unreadCount: (json['unread_count'] as num?)?.toInt() ?? 0,
      hasMore: json['has_more'] == true,
    );
  }
}

class NotificationPreferenceModel {
  const NotificationPreferenceModel({
    required this.pushEnabled,
    required this.bookingUpdatesEnabled,
    required this.messagesEnabled,
    required this.reviewsEnabled,
  });

  final bool pushEnabled;
  final bool bookingUpdatesEnabled;
  final bool messagesEnabled;
  final bool reviewsEnabled;

  factory NotificationPreferenceModel.fromJson(Map<String, dynamic> json) {
    return NotificationPreferenceModel(
      pushEnabled: json['push_enabled'] != false,
      bookingUpdatesEnabled: json['booking_updates_enabled'] != false,
      messagesEnabled: json['messages_enabled'] != false,
      reviewsEnabled: json['reviews_enabled'] != false,
    );
  }
}
