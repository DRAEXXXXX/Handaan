import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:frontend/core/services/handaan_api_client.dart';
import 'package:frontend/features/dashboard/widgets/dashboard_app_bar.dart';
import 'package:frontend/features/notifications/models/notification_models.dart';
import 'package:frontend/features/notifications/screens/notifications_screen.dart';
import 'package:frontend/features/notifications/services/notification_repository.dart';
import 'package:frontend/features/reviews_support/models/reviews_support_models.dart';
import 'package:frontend/features/reviews_support/screens/customer_reviews_screen.dart';
import 'package:frontend/features/reviews_support/services/reviews_support_repository.dart';

class _FakeNotificationRepository implements NotificationRepository {
  _FakeNotificationRepository({
    this.items = const [],
    this.shouldFail = false,
  });

  List<NotificationModel> items;
  bool shouldFail;
  int markAllReadCalls = 0;

  @override
  Future<NotificationPreferenceModel> getPreferences() async {
    return const NotificationPreferenceModel(
      pushEnabled: true,
      bookingUpdatesEnabled: true,
      messagesEnabled: true,
      reviewsEnabled: true,
    );
  }

  @override
  Future<int> getUnreadCount() async {
    return items.where((i) => !i.isRead).length;
  }

  @override
  Future<NotificationPageModel> listNotifications({
    int page = 1,
    int pageSize = 20,
    bool unreadOnly = false,
  }) async {
    if (shouldFail) throw const HandaanApiException('Notifications failed');
    final filtered = unreadOnly
        ? items.where((i) => !i.isRead).toList()
        : items;
    return NotificationPageModel(
      items: filtered,
      page: page,
      pageSize: pageSize,
      total: filtered.length,
      unreadCount: items.where((i) => !i.isRead).length,
      hasMore: false,
    );
  }

  @override
  Future<int> markAllRead() async {
    markAllReadCalls += 1;
    items = [
      for (final i in items)
        NotificationModel(
          id: i.id,
          notificationType: i.notificationType,
          title: i.title,
          body: i.body,
          referenceEntity: i.referenceEntity,
          referenceId: i.referenceId,
          isRead: true,
          createdAt: i.createdAt,
        ),
    ];
    return items.length;
  }

  @override
  Future<NotificationModel> markRead(String notificationId) async {
    final idx = items.indexWhere((i) => i.id == notificationId);
    final old = items[idx];
    final updated = NotificationModel(
      id: old.id,
      notificationType: old.notificationType,
      title: old.title,
      body: old.body,
      referenceEntity: old.referenceEntity,
      referenceId: old.referenceId,
      isRead: true,
      createdAt: old.createdAt,
    );
    items = [
      for (var i = 0; i < items.length; i++)
        if (i == idx) updated else items[i],
    ];
    return updated;
  }

  @override
  Future<NotificationPreferenceModel> updatePreferences({
    bool? pushEnabled,
    bool? bookingUpdatesEnabled,
    bool? messagesEnabled,
    bool? reviewsEnabled,
  }) async {
    return NotificationPreferenceModel(
      pushEnabled: pushEnabled ?? true,
      bookingUpdatesEnabled: bookingUpdatesEnabled ?? true,
      messagesEnabled: messagesEnabled ?? true,
      reviewsEnabled: reviewsEnabled ?? true,
    );
  }
}

class _FakeCustomerReviewsRepo implements ReviewsSupportRepository {
  _FakeCustomerReviewsRepo({this.shouldFail = false});

  List<ReviewModel> myReviews = const [];
  bool shouldFail;

  @override
  Future<List<ReviewModel>> listMyReviews({
    int page = 1,
    int pageSize = 20,
  }) async {
    if (shouldFail) throw const HandaanApiException('Reviews unavailable');
    return myReviews;
  }

  @override
  Future<ComplaintPageModel> listMyComplaints({int page = 1, int pageSize = 20}) {
    throw UnimplementedError();
  }

  @override
  Future<SupportTicketPageModel> listMySupportTickets({int page = 1, int pageSize = 20}) {
    throw UnimplementedError();
  }

  @override
  Future<PublicVendorReviewsPageModel> listPublicVendorReviews(String vendorId, {String? serviceId, int page = 1, int pageSize = 20}) {
    throw UnimplementedError();
  }

  @override
  Future<PublicVendorReviewsPageModel> listVendorPortalReviews({int page = 1, int pageSize = 20}) {
    throw UnimplementedError();
  }

  @override
  Future<ReviewModel> submitBookingReview(String bookingId, {required int ratingScore, String? title, required String comment}) {
    throw UnimplementedError();
  }

  @override
  Future<ComplaintModel> submitComplaint({String? bookingId, required String subject, required String description}) {
    throw UnimplementedError();
  }

  @override
  Future<SupportTicketModel> submitSupportTicket({required String subject, required String description, String priority = 'medium'}) {
    throw UnimplementedError();
  }

  @override
  Future<ReviewModel> submitVendorResponse(String reviewId, String response) {
    throw UnimplementedError();
  }
}

void main() {
  test('LiveNotificationRepository calls expected REST endpoints', () async {
    final requests = <String>[];
    final mockClient = MockClient((request) async {
      requests.add('${request.method} ${request.url.path}');
      if (request.method == 'GET' && request.url.path == '/api/notifications') {
        return http.Response(
          jsonEncode({
            'items': [
              {
                'id': 'n-1',
                'notification_type': 'new_message',
                'title': 'New message',
                'body': 'Hello!',
                'reference_entity': 'message',
                'reference_id': 'm-1',
                'is_read': false,
                'created_at': '2026-12-13T12:00:00Z',
              },
            ],
            'page': 1,
            'page_size': 20,
            'total': 1,
            'unread_count': 1,
            'has_more': false,
          }),
          200,
        );
      }
      if (request.method == 'GET' &&
          request.url.path == '/api/notifications/unread-count') {
        return http.Response(jsonEncode({'unread_count': 1}), 200);
      }
      if (request.method == 'PUT' &&
          request.url.path == '/api/notifications/preferences') {
        return http.Response(
          jsonEncode({
            'push_enabled': false,
            'booking_updates_enabled': true,
            'messages_enabled': true,
            'reviews_enabled': true,
          }),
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
    final repo = LiveNotificationRepository(apiClient: apiClient);

    final page = await repo.listNotifications();
    expect(page.unreadCount, 1);
    expect(page.items.first.notificationType, 'new_message');
    expect(await repo.getUnreadCount(), 1);
    final updatedPrefs = await repo.updatePreferences(pushEnabled: false);
    expect(updatedPrefs.pushEnabled, isFalse);
    expect(requests, [
      'GET /api/notifications',
      'GET /api/notifications/unread-count',
      'PUT /api/notifications/preferences',
    ]);
  });

  testWidgets('DashboardAppBar shows NotificationBellButton only when authenticated', (
    tester,
  ) async {
    final repo = _FakeNotificationRepository(
      items: [
        NotificationModel(
          id: 'n-1',
          notificationType: 'new_message',
          title: 'New message',
          body: 'Hi',
          isRead: false,
          createdAt: DateTime.utc(2026, 12, 13, 12, 0),
        ),
      ],
    );

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          appBar: DashboardAppBar(
            isAuthenticated: false,
            notificationRepository: repo,
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byIcon(Icons.notifications_outlined), findsNothing);

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          appBar: DashboardAppBar(
            isAuthenticated: true,
            notificationRepository: repo,
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byIcon(Icons.notifications_outlined), findsOneWidget);
    expect(find.text('1'), findsOneWidget);
  });

  testWidgets(
    'NotificationsScreen filters unread, marks all read, retries error, and handles unauthenticated tap safely',
    (tester) async {
      final repo = _FakeNotificationRepository(shouldFail: true);

      await tester.pumpWidget(
        MaterialApp(
          home: NotificationsScreen(
            repository: repo,
            isAuthenticatedOverride: false,
          ),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Unable to load notifications'), findsOneWidget);

      repo.shouldFail = false;
      repo.items = [
        NotificationModel(
          id: 'n-1',
          notificationType: 'new_message',
          title: 'New message from Vendor',
          body: 'Setup at 2 PM',
          referenceEntity: 'message',
          referenceId: 'm-1',
          isRead: false,
          createdAt: DateTime.utc(2026, 12, 13, 12, 0),
        ),
      ];
      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();
      expect(find.text('New message from Vendor'), findsOneWidget);

      // Unauthenticated tap shows safe SnackBar instead of navigating
      await tester.tap(find.text('New message from Vendor'));
      await tester.pumpAndSettle();
      expect(find.text('Please sign in to view this item.'), findsOneWidget);

      // Mark all read
      await tester.tap(find.text('Mark all read'));
      await tester.pumpAndSettle();
      expect(repo.markAllReadCalls, 1);
    },
  );

  testWidgets('CustomerReviewsScreen loads review history, vendor response, and error retry', (
    tester,
  ) async {
    final repo = _FakeCustomerReviewsRepo(shouldFail: true);
    await tester.pumpWidget(
      MaterialApp(home: CustomerReviewsScreen(repository: repo)),
    );
    await tester.pumpAndSettle();
    expect(find.text('Unable to load your reviews'), findsOneWidget);

    repo.shouldFail = false;
    repo.myReviews = [
      ReviewModel(
        id: 'rev-1',
        bookingId: 'bk-1',
        bookingReference: 'HB-001',
        customerId: 'cust-1',
        customerName: 'Alice Reyes',
        vendorId: 'vendor-1',
        vendorName: 'Davao Gourmet Catering',
        ratingScore: 5,
        comment: 'Delicious food!',
        isPublished: true,
        vendorResponse: 'Thank you!',
        createdAt: DateTime.utc(2026, 12, 13, 12, 0),
      ),
    ];
    await tester.tap(find.text('Retry'));
    await tester.pumpAndSettle();

    expect(find.text('Davao Gourmet Catering'), findsOneWidget);
    expect(find.text('Delicious food!'), findsOneWidget);
    expect(find.text('Thank you!'), findsOneWidget);
  });
}
