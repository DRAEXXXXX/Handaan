import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

import 'package:frontend/core/preview/preview_marketplace_repository.dart';
import 'package:frontend/core/services/handaan_api_client.dart';
import 'package:frontend/core/state/app_session.dart';
import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/features/marketplace/models/ai_discovery_models.dart';
import 'package:frontend/features/marketplace/models/marketplace_models.dart';
import 'package:frontend/features/marketplace/screens/ai_service_discovery_view.dart';
import 'package:frontend/features/marketplace/services/ai_discovery_repository.dart';

Map<String, dynamic> _sampleDiscoverJson({
  double budgetMax = 80000,
  List<Map<String, dynamic>>? matches,
}) {
  return <String, dynamic>{
    'query': 'Need catering in Davao City for 100 guests on 2027-01-15',
    'extraction_mode': 'slm',
    'provider_name': 'ollama',
    'brief': <String, dynamic>{
      'event_type': 'wedding',
      'required_categories': ['catering'],
      'location': 'Davao City',
      'city': 'Davao City',
      'budget_min_php': null,
      'budget_max_php': budgetMax.toStringAsFixed(2),
      'guest_count': 100,
      'event_date': '2027-01-15',
      'ambiguous_fields': <String>[],
      'missing_fields': <String>[],
      'clarification_prompts': ['Confirm preferred serving style (buffet or plated).'],
      'confidence_notes': ['Extracted from natural-language input.'],
    },
    'matches':
        matches ??
        <Map<String, dynamic>>[
          <String, dynamic>{
            'service_id': '11111111-1111-1111-1111-111111111111',
            'vendor_id': '22222222-2222-2222-2222-222222222222',
            'vendor_name': 'Davao Feast & Events',
            'category_id': '33333333-3333-3333-3333-333333333333',
            'category_name': 'Catering & Culinary',
            'category_slug': 'catering',
            'name': 'Davao Heritage Buffet',
            'specialty': 'Filipino & Mindanaoan Buffet',
            'starting_price': '500.00',
            'pricing_method': 'per_person',
            'service_coverage': 'Davao City, Samal Island',
            'is_available_on_date': true,
            'match_score': 0.9,
            'match_reasons': [
              'Category matches Catering & Culinary (catering)',
              'Serves Davao City, Davao del Sur',
              'Estimated PHP 50,000.00 for 100 guests within PHP 80,000.00 budget',
            ],
          },
        ],
    'fallback_reason': null,
    'advisory_note':
        'AI suggestions assist service discovery only; availability and pricing must be verified before inquiry or booking.',
  };
}

class _FakeAiDiscoveryRepository implements AiDiscoveryRepository {
  _FakeAiDiscoveryRepository({
    required this.onDiscover,
    required this.onRefine,
  });

  final Future<AiDiscoverResponseModel> Function(String query) onDiscover;
  final Future<AiDiscoverResponseModel> Function(AiCriteriaRefinePayload payload)
  onRefine;

  int discoverCalls = 0;
  int refineCalls = 0;
  AiCriteriaRefinePayload? lastRefinePayload;

  @override
  Future<AiDiscoverResponseModel> discover(
    String query, {
    DateTime? referenceDate,
  }) {
    discoverCalls += 1;
    return onDiscover(query);
  }

  @override
  Future<AiDiscoverResponseModel> refine(AiCriteriaRefinePayload payload) {
    refineCalls += 1;
    lastRefinePayload = payload;
    return onRefine(payload);
  }
}

void main() {
  group('Milestone 6 Phase 3 — Models & Serialization', () {
    test('deserializes AiDiscoverResponseModel and maps match to MarketplaceService', () {
      final model = AiDiscoverResponseModel.fromJson(_sampleDiscoverJson());
      expect(model.extractionMode, 'slm');
      expect(model.providerName, 'ollama');
      expect(model.brief.eventType, 'wedding');
      expect(model.brief.city, 'Davao City');
      expect(model.brief.budgetMaxPhp, 80000);
      expect(model.brief.guestCount, 100);
      expect(model.brief.eventDate, DateTime(2027, 1, 15));
      expect(model.matches, hasLength(1));

      final match = model.matches.first;
      expect(match.pricingMethod, MarketplacePricingMethod.perPerson);
      expect(match.estimatedCostPhp(100), 50000);
      expect(match.isAvailableOnDate, isTrue);

      final mapped = match.toMarketplaceService(
        eventDate: model.brief.eventDate,
      );
      expect(mapped.id, match.serviceId);
      expect(mapped.isSamplePreview, isFalse);
      expect(mapped.availableDates, ['2027-01-15']);
    });

    test('serializes AiCriteriaRefinePayload with previous_brief context', () {
      final prev = AiExtractedBriefModel(
        eventType: 'wedding',
        requiredCategories: const ['catering'],
        city: 'Davao City',
        budgetMaxPhp: 80000,
        guestCount: 100,
        eventDate: DateTime(2027, 1, 15),
      );
      final payload = AiCriteriaRefinePayload(
        eventType: 'wedding',
        requiredCategories: const ['catering'],
        city: 'Davao City',
        budgetMaxPhp: 120000,
        guestCount: 100,
        eventDate: DateTime(2027, 1, 15),
        previousBrief: prev,
      );

      final json = payload.toJson();
      expect(json['budget_max_php'], '120000.00');
      expect(json['event_date'], '2027-01-15');
      expect(json['previous_brief'], isA<Map<String, dynamic>>());
      expect(
        (json['previous_brief'] as Map<String, dynamic>)['budget_max_php'],
        '80000.00',
      );
    });
  });

  group('Milestone 6 Phase 3 — LiveAiDiscoveryRepository', () {
    test('guest discovery omits Authorization header and parses SQL-grounded results', () async {
      late http.Request capturedRequest;
      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(jsonEncode(_sampleDiscoverJson()), 200);
      });

      final apiClient = HandaanApiClient(
        httpClient: mockClient,
        baseUrl: 'http://127.0.0.1:8000',
      );
      final guestSession = AppSession.instance;
      final repo = LiveAiDiscoveryRepository(
        client: apiClient,
        session: guestSession,
      );

      final res = await repo.discover('Need wedding catering in Davao City');
      expect(capturedRequest.method, 'POST');
      expect(capturedRequest.url.path, '/api/marketplace/ai-discover');
      expect(capturedRequest.headers.containsKey('Authorization'), isFalse);
      expect(res.matches, hasLength(1));
    });

    test('authenticated discovery attaches Authorization Bearer header', () async {
      late http.Request capturedRequest;
      final mockClient = MockClient((request) async {
        capturedRequest = request;
        return http.Response(jsonEncode(_sampleDiscoverJson()), 200);
      });

      final apiClient = HandaanApiClient(
        httpClient: mockClient,
        baseUrl: 'http://127.0.0.1:8000',
        tokenProvider: () async => 'firebase-id-token-123',
      );
      final repo = LiveAiDiscoveryRepository(
        client: apiClient,
        forceRequireAuth: true,
      );

      final res = await repo.discover('Need wedding catering in Davao City');
      expect(capturedRequest.headers['Authorization'], 'Bearer firebase-id-token-123');
      expect(res.matches, hasLength(1));
    });

    test('surfaces HTTP 503 errors honestly without fabricating recommendations', () async {
      final mockClient = MockClient((request) async {
        return http.Response(
          jsonEncode({'detail': 'Local SLM provider unavailable.'}),
          503,
        );
      });

      final apiClient = HandaanApiClient(
        httpClient: mockClient,
        baseUrl: 'http://127.0.0.1:8000',
      );
      final repo = LiveAiDiscoveryRepository(
        client: apiClient,
        session: AppSession.instance,
      );

      await expectLater(
        repo.discover('Need catering in Davao City'),
        throwsA(
          isA<HandaanApiException>()
              .having((e) => e.statusCode, 'statusCode', 503)
              .having(
                (e) => e.message,
                'message',
                contains('Local SLM provider unavailable'),
              ),
        ),
      );
    });
  });

  group('Milestone 6 Phase 3 — AiServiceDiscoveryView Live Workflows', () {
    testWidgets('validates short input, shows loading, and renders SQL matches + refinement', (
      WidgetTester tester,
    ) async {
      final completer = Completer<AiDiscoverResponseModel>();
      final repo = _FakeAiDiscoveryRepository(
        onDiscover: (_) => completer.future,
        onRefine: (payload) async {
          return AiDiscoverResponseModel.fromJson(
            _sampleDiscoverJson(budgetMax: payload.budgetMaxPhp ?? 150000),
          );
        },
      );
      final store = PreviewDiscoveryStore.detached();
      final guestSession = AppSession.instance;

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Scaffold(
            body: AiServiceDiscoveryView(
              discoveryApiRepository: repo,
              discoveryRepository: store,
              sessionOverride: guestSession,
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      // 1. Short prompt (< 5 chars) triggers client validation without API call
      await tester.enterText(find.byType(TextField), 'hi');
      await tester.tap(find.text('Find Matching Services'));
      await tester.pumpAndSettle();
      expect(
        find.textContaining('at least 5 characters'),
        findsOneWidget,
      );
      expect(repo.discoverCalls, 0);

      // 2. Valid prompt enters loading state
      await tester.enterText(
        find.byType(TextField),
        'Need catering in Davao City for 100 guests on 2027-01-15',
      );
      await tester.tap(find.text('Find Matching Services'));
      await tester.pump();
      expect(find.byType(LinearProgressIndicator), findsOneWidget);
      expect(find.text('Finding Matching Services...'), findsOneWidget);

      // 3. Complete response and verify SQL-grounded UI
      completer.complete(
        AiDiscoverResponseModel.fromJson(_sampleDiscoverJson()),
      );
      await tester.pumpAndSettle();

      expect(find.text('Grounded Marketplace Matches (1)'), findsOneWidget);
      expect(find.text('Davao Heritage Buffet'), findsOneWidget);
      expect(find.text('90% match'), findsOneWidget);
      expect(find.text('Available on target date'), findsOneWidget);
      expect(find.text('Est. ₱50,000 (100 pax)'), findsOneWidget);
      expect(
        find.textContaining('Event Date: 2027-01-15', findRichText: true),
        findsOneWidget,
      );

      // 4. Guest shortlist restriction remains enforced
      final shortlistIcon = find.byIcon(Icons.bookmark_border_rounded).first;
      await tester.ensureVisible(shortlistIcon);
      await tester.pumpAndSettle();
      await tester.tap(shortlistIcon);
      await tester.pumpAndSettle();
      expect(find.text('Sign In Required'), findsOneWidget);
      await tester.tap(find.text('Browse as Guest'));
      await tester.pumpAndSettle();

      // 5. Refine workflow preserves previous_brief and sends updated budget
      final editBtn = find.text('Edit Criteria');
      await tester.ensureVisible(editBtn);
      await tester.pumpAndSettle();
      await tester.tap(editBtn);
      await tester.pumpAndSettle();
      expect(find.text('Refine Discovery Criteria'), findsOneWidget);

      final budgetField = find.widgetWithText(
        TextField,
        'Maximum Budget (PHP)',
      );
      await tester.enterText(budgetField, '150000');
      await tester.tap(find.text('Apply Refinement'));
      await tester.pumpAndSettle();

      expect(repo.refineCalls, 1);
      expect(repo.lastRefinePayload?.budgetMaxPhp, 150000);
      expect(repo.lastRefinePayload?.previousBrief?.city, 'Davao City');
      expect(
        find.textContaining('Up to ₱150,000', findRichText: true),
        findsOneWidget,
      );
    });

    testWidgets('renders empty state and error retry state without fabricating data', (
      WidgetTester tester,
    ) async {
      var shouldFail = true;
      final repo = _FakeAiDiscoveryRepository(
        onDiscover: (_) async {
          if (shouldFail) {
            throw const HandaanApiException(
              'Backend discovery service timed out.',
              statusCode: 503,
            );
          }
          return AiDiscoverResponseModel.fromJson(
            _sampleDiscoverJson(matches: const []),
          );
        },
        onRefine: (_) async =>
            AiDiscoverResponseModel.fromJson(_sampleDiscoverJson()),
      );

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Scaffold(
            body: AiServiceDiscoveryView(
              discoveryApiRepository: repo,
              discoveryRepository: PreviewDiscoveryStore.detached(),
              sessionOverride: AppSession.instance,
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.enterText(
        find.byType(TextField),
        'Looking for catering in Davao City',
      );
      await tester.tap(find.text('Find Matching Services'));
      await tester.pumpAndSettle();

      expect(
        find.text('Backend discovery service timed out.'),
        findsOneWidget,
      );
      expect(find.text('Grounded Marketplace Matches (1)'), findsNothing);

      // Retry succeeds with honest empty matches state
      shouldFail = false;
      await tester.tap(find.text('Retry'));
      await tester.pumpAndSettle();

      expect(find.text('No Matching Active Services'), findsOneWidget);
      expect(find.text('Edit Criteria'), findsAtLeastNWidgets(1));
    });

    test('HandaanApiClient honors requestTimeout override on POST', () async {
      final slowClient = MockClient((request) async {
        await Future<void>.delayed(const Duration(milliseconds: 120));
        return http.Response(jsonEncode({'ok': true}), 200);
      });
      final apiClient = HandaanApiClient(
        httpClient: slowClient,
        baseUrl: 'http://192.168.1.41:8000',
      );

      // Short override triggers timeout before 120ms response completes.
      await expectLater(
        apiClient.post(
          '/api/marketplace/ai-discover',
          body: {'query': 'Catering in Davao'},
          requireAuth: false,
          requestTimeout: const Duration(milliseconds: 20),
        ),
        throwsA(
          isA<HandaanApiException>().having(
            (e) => e.message,
            'message',
            contains('TimeoutException'),
          ),
        ),
      );

      // Longer override succeeds for the same slow response.
      final ok = await apiClient.post(
        '/api/marketplace/ai-discover',
        body: {'query': 'Catering in Davao'},
        requireAuth: false,
        requestTimeout: const Duration(milliseconds: 500),
      );
      expect(ok['ok'], isTrue);
    });

    test(
      'LiveAiDiscoveryRepository uses 60-second requestTimeout for discover and refine',
      () async {
        final recordedTimeouts = <Duration?>[];
        final spyClient = _TimeoutSpyApiClient(recordedTimeouts);
        final repo = LiveAiDiscoveryRepository(
          client: spyClient,
          forceRequireAuth: false,
        );

        await repo.discover('Need catering in Davao City for 80 guests');
        await repo.refine(
          const AiCriteriaRefinePayload(
            previousBrief: AiExtractedBriefModel(
              requiredCategories: ['catering'],
              ambiguousFields: [],
              missingFields: [],
              clarificationPrompts: [],
              confidenceNotes: [],
            ),
            guestCount: 100,
          ),
        );

        expect(LiveAiDiscoveryRepository.aiRequestTimeout, const Duration(seconds: 60));
        expect(recordedTimeouts, [
          const Duration(seconds: 60),
          const Duration(seconds: 60),
        ]);
      },
    );
  });
}

class _TimeoutSpyApiClient extends HandaanApiClient {
  _TimeoutSpyApiClient(this.recordedTimeouts)
    : super(baseUrl: 'http://192.168.1.41:8000');

  final List<Duration?> recordedTimeouts;

  @override
  Future<Map<String, dynamic>> post(
    String path, {
    Map<String, dynamic>? body,
    bool requireAuth = true,
    Duration? requestTimeout,
  }) async {
    recordedTimeouts.add(requestTimeout);
    return _sampleDiscoverJson();
  }
}
