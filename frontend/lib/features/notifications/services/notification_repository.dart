import '../../../core/services/handaan_api_client.dart';
import '../models/notification_models.dart';

abstract class NotificationRepository {
  Future<NotificationPageModel> listNotifications({
    int page = 1,
    int pageSize = 20,
    bool unreadOnly = false,
  });

  Future<int> getUnreadCount();

  Future<NotificationModel> markRead(String notificationId);

  Future<int> markAllRead();

  Future<NotificationPreferenceModel> getPreferences();

  Future<NotificationPreferenceModel> updatePreferences({
    bool? pushEnabled,
    bool? bookingUpdatesEnabled,
    bool? messagesEnabled,
    bool? reviewsEnabled,
  });
}

class LiveNotificationRepository implements NotificationRepository {
  LiveNotificationRepository({HandaanApiClient? apiClient})
    : _apiClient = apiClient ?? HandaanApiClient();

  final HandaanApiClient _apiClient;

  @override
  Future<NotificationPageModel> listNotifications({
    int page = 1,
    int pageSize = 20,
    bool unreadOnly = false,
  }) async {
    final payload = await _apiClient.get(
      '/api/notifications',
      query: {
        'page': '$page',
        'page_size': '$pageSize',
        'unread_only': '$unreadOnly',
      },
    );
    return NotificationPageModel.fromJson(payload);
  }

  @override
  Future<int> getUnreadCount() async {
    final payload = await _apiClient.get('/api/notifications/unread-count');
    return (payload['unread_count'] as num?)?.toInt() ?? 0;
  }

  @override
  Future<NotificationModel> markRead(String notificationId) async {
    final payload = await _apiClient.patch(
      '/api/notifications/$notificationId/read',
    );
    return NotificationModel.fromJson(payload);
  }

  @override
  Future<int> markAllRead() async {
    final payload = await _apiClient.post('/api/notifications/read-all');
    return (payload['updated_count'] as num?)?.toInt() ?? 0;
  }

  @override
  Future<NotificationPreferenceModel> getPreferences() async {
    final payload = await _apiClient.get('/api/notifications/preferences');
    return NotificationPreferenceModel.fromJson(payload);
  }

  @override
  Future<NotificationPreferenceModel> updatePreferences({
    bool? pushEnabled,
    bool? bookingUpdatesEnabled,
    bool? messagesEnabled,
    bool? reviewsEnabled,
  }) async {
    final payload = await _apiClient.put(
      '/api/notifications/preferences',
      body: {
        'push_enabled': ?pushEnabled,
        'booking_updates_enabled': ?bookingUpdatesEnabled,
        'messages_enabled': ?messagesEnabled,
        'reviews_enabled': ?reviewsEnabled,
      },
    );
    return NotificationPreferenceModel.fromJson(payload);
  }
}
