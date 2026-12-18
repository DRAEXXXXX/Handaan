import '../../../core/services/handaan_api_client.dart';
import '../models/messaging_models.dart';

abstract class MessagingRepository {
  Future<ConversationPageModel> listConversations({
    int page = 1,
    int pageSize = 20,
  });

  Future<ConversationModel> createOrGetConversation({
    String? bookingId,
    String? inquiryId,
    String? vendorId,
    String? subject,
  });

  Future<ConversationModel> getConversation(String conversationId);

  Future<MessagePageModel> listMessages(
    String conversationId, {
    int page = 1,
    int pageSize = 50,
  });

  Future<MessageModel> sendMessage(String conversationId, String body);

  Future<int> markConversationRead(String conversationId);
}

class LiveMessagingRepository implements MessagingRepository {
  LiveMessagingRepository({HandaanApiClient? apiClient})
    : _apiClient = apiClient ?? HandaanApiClient();

  final HandaanApiClient _apiClient;

  @override
  Future<ConversationPageModel> listConversations({
    int page = 1,
    int pageSize = 20,
  }) async {
    final payload = await _apiClient.get(
      '/api/conversations',
      query: {
        'page': '$page',
        'page_size': '$pageSize',
      },
    );
    return ConversationPageModel.fromJson(payload);
  }

  @override
  Future<ConversationModel> createOrGetConversation({
    String? bookingId,
    String? inquiryId,
    String? vendorId,
    String? subject,
  }) async {
    final body = <String, dynamic>{
      if (bookingId != null && bookingId.isNotEmpty) 'booking_id': bookingId,
      if (inquiryId != null && inquiryId.isNotEmpty) 'inquiry_id': inquiryId,
      if (vendorId != null && vendorId.isNotEmpty) 'vendor_id': vendorId,
      if (subject != null && subject.trim().isNotEmpty)
        'subject': subject.trim(),
    };
    final payload = await _apiClient.post('/api/conversations', body: body);
    return ConversationModel.fromJson(payload);
  }

  @override
  Future<ConversationModel> getConversation(String conversationId) async {
    final payload = await _apiClient.get('/api/conversations/$conversationId');
    return ConversationModel.fromJson(payload);
  }

  @override
  Future<MessagePageModel> listMessages(
    String conversationId, {
    int page = 1,
    int pageSize = 50,
  }) async {
    final payload = await _apiClient.get(
      '/api/conversations/$conversationId/messages',
      query: {
        'page': '$page',
        'page_size': '$pageSize',
      },
    );
    return MessagePageModel.fromJson(payload);
  }

  @override
  Future<MessageModel> sendMessage(String conversationId, String body) async {
    final payload = await _apiClient.post(
      '/api/conversations/$conversationId/messages',
      body: {'body': body},
    );
    return MessageModel.fromJson(payload);
  }

  @override
  Future<int> markConversationRead(String conversationId) async {
    final payload = await _apiClient.patch(
      '/api/conversations/$conversationId/read',
    );
    return (payload['updated_count'] as num?)?.toInt() ?? 0;
  }
}
