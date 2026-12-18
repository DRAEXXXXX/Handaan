import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:frontend/core/services/handaan_api_client.dart';
import 'package:frontend/features/messaging/models/messaging_models.dart';
import 'package:frontend/features/messaging/screens/conversation_thread_screen.dart';
import 'package:frontend/features/messaging/screens/conversations_screen.dart';
import 'package:frontend/features/messaging/services/messaging_repository.dart';

class _FakeMessagingRepository implements MessagingRepository {
  _FakeMessagingRepository({
    this.conversations = const [],
    this.messages = const [],
    this.shouldFailLoad = false,
    this.failNextSend = false,
  });

  List<ConversationModel> conversations;
  List<MessageModel> messages;
  bool shouldFailLoad;
  bool failNextSend;
  int markReadCalls = 0;

  @override
  Future<ConversationModel> createOrGetConversation({
    String? bookingId,
    String? inquiryId,
    String? vendorId,
    String? subject,
  }) async {
    return conversations.first;
  }

  @override
  Future<ConversationModel> getConversation(String conversationId) async {
    return conversations.firstWhere((c) => c.id == conversationId);
  }

  @override
  Future<ConversationPageModel> listConversations({
    int page = 1,
    int pageSize = 20,
  }) async {
    if (shouldFailLoad) {
      throw const HandaanApiException('Network error', statusCode: 500);
    }
    return ConversationPageModel(
      items: conversations,
      page: page,
      pageSize: pageSize,
      total: conversations.length,
      hasMore: false,
    );
  }

  @override
  Future<MessagePageModel> listMessages(
    String conversationId, {
    int page = 1,
    int pageSize = 50,
  }) async {
    if (shouldFailLoad) {
      throw const HandaanApiException('Thread unavailable', statusCode: 500);
    }
    return MessagePageModel(
      items: messages,
      page: page,
      pageSize: pageSize,
      total: messages.length,
      hasMore: false,
    );
  }

  @override
  Future<int> markConversationRead(String conversationId) async {
    markReadCalls += 1;
    return 1;
  }

  @override
  Future<MessageModel> sendMessage(String conversationId, String body) async {
    if (failNextSend) {
      failNextSend = false;
      throw const HandaanApiException('Temporary send failure', statusCode: 503);
    }
    final created = MessageModel(
      id: 'msg-new-${messages.length + 1}',
      conversationId: conversationId,
      senderUserId: 'user-cust',
      senderName: 'Alice Reyes',
      senderRole: 'customer',
      body: body,
      isRead: false,
      sentAt: DateTime.utc(2026, 12, 13, 12, 5),
    );
    messages = [...messages, created];
    return created;
  }
}

ConversationModel _sampleConversation({int unreadCount = 2}) {
  return ConversationModel(
    id: 'conv-1',
    customerId: 'user-cust',
    customerName: 'Alice Reyes',
    vendorId: 'vendor-1',
    vendorName: 'Davao Gourmet Catering',
    bookingId: 'booking-1',
    subject: 'Booking HB-001',
    lastMessageAt: DateTime.utc(2026, 12, 13, 12, 0),
    lastMessagePreview: 'Setup starts at 2:00 PM',
    unreadCount: unreadCount,
    createdAt: DateTime.utc(2026, 12, 13, 11, 0),
  );
}

void main() {
  test('LiveMessagingRepository serializes and deserializes API payloads', () async {
    final requests = <String>[];
    final mockClient = MockClient((request) async {
      requests.add('${request.method} ${request.url.path}');
      if (request.method == 'GET' && request.url.path == '/api/conversations') {
        return http.Response(
          jsonEncode({
            'items': [
              {
                'id': 'conv-1',
                'customer_id': 'user-cust',
                'customer_name': 'Alice Reyes',
                'vendor_id': 'vendor-1',
                'vendor_name': 'Davao Gourmet Catering',
                'booking_id': 'booking-1',
                'inquiry_id': null,
                'subject': 'Booking HB-001',
                'last_message_at': '2026-12-13T12:00:00Z',
                'last_message_preview': 'Hello there',
                'unread_count': 1,
                'created_at': '2026-12-13T11:00:00Z',
              },
            ],
            'page': 1,
            'page_size': 20,
            'total': 1,
            'has_more': false,
          }),
          200,
        );
      }
      if (request.method == 'POST' &&
          request.url.path == '/api/conversations/conv-1/messages') {
        return http.Response(
          jsonEncode({
            'id': 'msg-1',
            'conversation_id': 'conv-1',
            'sender_user_id': 'user-cust',
            'sender_name': 'Alice Reyes',
            'sender_role': 'customer',
            'body': 'Hi!',
            'is_read': false,
            'sent_at': '2026-12-13T12:01:00Z',
          }),
          201,
        );
      }
      if (request.method == 'PATCH' &&
          request.url.path == '/api/conversations/conv-1/read') {
        return http.Response(
          jsonEncode({'conversation_id': 'conv-1', 'updated_count': 1}),
          200,
        );
      }
      return http.Response('Not found', 404);
    });

    final apiClient = HandaanApiClient(
      httpClient: mockClient,
      baseUrl: 'http://127.0.0.1:8000',
      tokenProvider: () async => 'fake-token',
    );
    final repo = LiveMessagingRepository(apiClient: apiClient);

    final convPage = await repo.listConversations();
    expect(convPage.total, 1);
    expect(convPage.items.first.vendorName, 'Davao Gourmet Catering');
    expect(convPage.items.first.unreadCount, 1);

    final sent = await repo.sendMessage('conv-1', 'Hi!');
    expect(sent.body, 'Hi!');
    expect(sent.senderRole, 'customer');

    final readCount = await repo.markConversationRead('conv-1');
    expect(readCount, 1);
    expect(requests, [
      'GET /api/conversations',
      'POST /api/conversations/conv-1/messages',
      'PATCH /api/conversations/conv-1/read',
    ]);
  });

  testWidgets('ConversationsScreen renders list, empty state, and error retry', (
    tester,
  ) async {
    final repo = _FakeMessagingRepository(
      conversations: [_sampleConversation(unreadCount: 3)],
    );

    await tester.pumpWidget(
      MaterialApp(home: ConversationsScreen(repository: repo)),
    );
    await tester.pumpAndSettle();

    expect(find.text('Davao Gourmet Catering'), findsOneWidget);
    expect(find.text('Setup starts at 2:00 PM'), findsOneWidget);
    expect(find.text('3'), findsOneWidget);

    // Empty state
    final emptyRepo = _FakeMessagingRepository(conversations: const []);
    await tester.pumpWidget(
      MaterialApp(
        home: ConversationsScreen(
          key: const ValueKey('empty'),
          repository: emptyRepo,
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('No conversations yet'), findsOneWidget);

    // Error + retry recovery
    final failRepo = _FakeMessagingRepository(shouldFailLoad: true);
    await tester.pumpWidget(
      MaterialApp(
        home: ConversationsScreen(
          key: const ValueKey('error'),
          repository: failRepo,
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Unable to load conversations'), findsOneWidget);

    failRepo.shouldFailLoad = false;
    failRepo.conversations = [_sampleConversation(unreadCount: 0)];
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();
    expect(find.text('Davao Gourmet Catering'), findsOneWidget);
  });

  testWidgets(
    'ConversationThreadScreen marks read, sends message, and retries failed send',
    (tester) async {
      final conv = _sampleConversation(unreadCount: 1);
      final repo = _FakeMessagingRepository(
        conversations: [conv],
        failNextSend: true,
        messages: [
          MessageModel(
            id: 'msg-1',
            conversationId: 'conv-1',
            senderUserId: 'vendor-user',
            senderName: 'Davao Gourmet Catering',
            senderRole: 'vendor',
            body: 'Setup starts at 2:00 PM',
            isRead: false,
            sentAt: DateTime.utc(2026, 12, 13, 12, 0),
          ),
        ],
      );

      await tester.pumpWidget(
        MaterialApp(
          home: ConversationThreadScreen(
            conversation: conv,
            repository: repo,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(repo.markReadCalls, 1);
      expect(find.text('Setup starts at 2:00 PM'), findsOneWidget);

      // First send fails and shows Retry banner
      await tester.enterText(find.byType(TextField), 'Thank you!');
      await tester.tap(find.byIcon(Icons.send));
      await tester.pumpAndSettle();
      expect(find.text('Retry'), findsOneWidget);

      // Retrying succeeds and appends the message
      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();
      expect(find.text('Thank you!'), findsOneWidget);
      expect(find.text('Retry'), findsNothing);
    },
  );
}
