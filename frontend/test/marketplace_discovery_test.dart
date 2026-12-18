import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:frontend/core/preview/marketplace_catalog_repository.dart';
import 'package:frontend/core/preview/preview_marketplace_repository.dart';
import 'package:frontend/core/theme/app_theme.dart';
import 'package:frontend/features/dashboard/screens/dashboard_screen.dart';
import 'package:frontend/features/marketplace/models/ai_discovery_models.dart';
import 'package:frontend/features/marketplace/models/marketplace_models.dart';
import 'package:frontend/features/marketplace/screens/ai_service_discovery_view.dart';
import 'package:frontend/features/marketplace/screens/event_plan_preview_view.dart';
import 'package:frontend/features/marketplace/screens/marketplace_explore_view.dart';
import 'package:frontend/features/marketplace/services/ai_discovery_repository.dart';
import 'package:frontend/features/marketplace/screens/service_detail_screen.dart';
import 'package:frontend/features/marketplace/screens/vendor_public_profile_screen.dart';

void main() {
  group('PreviewMarketplaceCatalogRepository & Filtering (M2)', () {
    final catalog = PreviewMarketplaceCatalogRepository.instance;

    test('returns seeded preview categories, featured services, and vendors', () {
      expect(catalog.getCategories().length, 6);
      expect(catalog.getFeaturedServices(), isNotEmpty);
      expect(catalog.getPopularServices(), isNotEmpty);
      expect(catalog.getSuggestedVendors(), isNotEmpty);
    });

    test('filters services by query, category, location, pricing method, and max budget', () {
      final davaoResults = catalog.searchServices(
        const MarketplaceSearchFilter(location: 'Davao'),
      );
      expect(davaoResults.length, 3);

      final cateringDavao = catalog.searchServices(
        const MarketplaceSearchFilter(
          categorySlug: 'catering',
          location: 'Davao',
        ),
      );
      expect(cateringDavao.length, 1);
      expect(cateringDavao.first.id, 'srv-davao-birthday-buffet');

      final hourlyResults = catalog.searchServices(
        const MarketplaceSearchFilter(
          pricingMethod: MarketplacePricingMethod.hourly,
        ),
      );
      expect(hourlyResults.single.id, 'srv-tala-audio');

      final underTenK = catalog.searchServices(
        const MarketplaceSearchFilter(maxPricePhp: 10000),
      );
      expect(
        underTenK.every((s) => s.startingPricePhp <= 10000),
        isTrue,
      );
      expect(underTenK.length, 4);
    });
  });

  group('Recently Explored, Shortlist & Event Plan Store (M2)', () {
    final catalog = PreviewMarketplaceCatalogRepository.instance;

    test('recently explored starts empty and tracks real user exploration in order', () {
      final store = PreviewDiscoveryStore.detached();
      expect(store.getRecentlyExplored(catalog), isEmpty);

      store.recordServiceExplored('srv-davao-birthday-buffet');
      store.recordServiceExplored('srv-apo-party-decor');
      store.recordServiceExplored('srv-davao-birthday-buffet');

      final explored = store.getRecentlyExplored(catalog);
      expect(
        explored.map((e) => e.id).toList(),
        ['srv-davao-birthday-buffet', 'srv-apo-party-decor'],
      );

      store.reset();
      expect(store.getRecentlyExplored(catalog), isEmpty);
    });

    test('shortlist subtotal sums selected service base rates and updates plan draft', () {
      final store = PreviewDiscoveryStore.detached();
      store.toggleShortlistService('srv-apo-party-decor'); // ₱8,500
      store.toggleShortlistService('srv-kadayawan-photo'); // ₱7,500
      store.toggleShortlistVendor('vendor-apo-styling');

      expect(store.shortlistedServiceIds.length, 2);
      expect(store.shortlistedVendorIds.length, 1);
      expect(store.computeShortlistSubtotal(catalog), 16000);

      final date = DateTime(2027, 3, 15);
      store.updateEventPlan(
        title: 'Davao Milestone Party',
        location: 'Davao City',
        targetDate: date,
      );
      expect(store.eventPlan.title, 'Davao Milestone Party');
      expect(store.eventPlan.location, 'Davao City');
      expect(store.eventPlan.targetDate, date);

      store.reset();
      expect(store.shortlistedServiceIds, isEmpty);
      expect(store.eventPlan.title, isEmpty);
    });
  });

  group('RuleBasedAiDiscoveryPreview Engine (M2)', () {
    final catalog = PreviewMarketplaceCatalogRepository.instance;
    const engine = RuleBasedAiDiscoveryPreview();

    test('extracts Davao birthday requirements, matches services, and detects missing date', () {
      const prompt =
          "I'm organizing a birthday party for around 80 people in Davao. I need catering, decorations, and a photographer. My budget is around ₱35,000.";
      final result = engine.analyzeEventBrief(prompt, catalog);

      expect(result.brief.eventType, 'Birthday Celebration');
      expect(result.brief.guestCount, 80);
      expect(result.brief.location, 'Davao City');
      expect(result.brief.budgetPhp, 35000);
      expect(
        result.brief.requestedCategorySlugs,
        containsAll(['catering', 'event-styling', 'photo-video']),
      );
      expect(result.brief.missingInformation, contains('Preferred event date'));

      expect(result.matches.length, greaterThanOrEqualTo(3));
      final topIds = result.matches.take(3).map((m) => m.service.id).toList();
      expect(
        topIds,
        containsAll([
          'srv-davao-birthday-buffet',
          'srv-apo-party-decor',
          'srv-kadayawan-photo',
        ]),
      );
      expect(
        result.matches.first.matchReasons.any((r) => r.contains('Davao')),
        isTrue,
      );
    });

    test('reports missing fields when prompt is ambiguous', () {
      final result = engine.analyzeEventBrief('Need help with a party', catalog);
      expect(
        result.brief.missingInformation,
        containsAll([
          'Event type (e.g., birthday, wedding)',
          'Estimated guest count',
          'City or province location',
          'Target budget in PHP',
          'Specific service categories needed',
          'Preferred event date',
        ]),
      );
    });
  });

  group('Marketplace UI, Role Gating & Navigation (M2)', () {
    final catalog = PreviewMarketplaceCatalogRepository.instance;
    final sampleService = catalog.getServiceById('srv-davao-birthday-buffet')!;
    final sampleVendor = catalog.getVendorById('vendor-davao-harvest')!;

    testWidgets('MarketplaceExploreView hides Recently Explored until a service is opened, and filters cleanly', (
      WidgetTester tester,
    ) async {
      final store = PreviewDiscoveryStore.detached();
      tester.view.physicalSize = const Size(390, 844);
      tester.view.devicePixelRatio = 1.0;
      addTearDown(tester.view.resetPhysicalSize);
      addTearDown(tester.view.resetDevicePixelRatio);

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Scaffold(
            body: MarketplaceExploreView(
              catalogRepository: catalog,
              discoveryRepository: store,
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Sample Marketplace Preview'), findsOneWidget);
      expect(find.text('Recently Explored'), findsNothing);

      // Search filters matching services.
      await tester.enterText(
        find.byType(TextField),
        'Mindanao Fiesta',
      );
      await tester.pumpAndSettle();
      expect(find.text('Matching Services (1)'), findsOneWidget);

      // Open service records real exploration, then clearing search reveals Recently Explored.
      final cardFinder = find.text('Mindanao Fiesta Buffet Package').first;
      await tester.ensureVisible(cardFinder);
      await tester.pumpAndSettle();
      await tester.tap(cardFinder);
      await tester.pumpAndSettle();
      expect(find.text('Service Details'), findsOneWidget);

      await tester.pageBack();
      await tester.pumpAndSettle();

      await tester.tap(find.byTooltip('Clear search'));
      await tester.pumpAndSettle();
      expect(find.text('Recently Explored'), findsOneWidget);
    });

    testWidgets('Guest can view service details and vendor profile, and is prompted to sign in on transactions/shortlist', (
      WidgetTester tester,
    ) async {
      final store = PreviewDiscoveryStore.detached();

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: ServiceDetailScreen(
            service: sampleService,
            catalogRepository: catalog,
            discoveryRepository: store,
            isAuthenticatedOverride: false,
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Mindanao Fiesta Buffet Package'), findsOneWidget);
      expect(find.text('Sample Service Preview'), findsOneWidget);

      // Guest tapping Direct Book gets Sign In prompt.
      await tester.ensureVisible(find.text('Direct Book'));
      await tester.tap(find.text('Direct Book'));
      await tester.pumpAndSettle();
      expect(find.text('Sign In Required'), findsOneWidget);
      await tester.tap(find.text('Browse as Guest'));
      await tester.pumpAndSettle();

      // Guest tapping shortlist gets Sign In prompt.
      await tester.ensureVisible(find.text('Save to Event Plan Shortlist'));
      await tester.tap(find.text('Save to Event Plan Shortlist'));
      await tester.pumpAndSettle();
      expect(find.text('Sign In Required'), findsOneWidget);
      await tester.tap(find.text('Browse as Guest'));
      await tester.pumpAndSettle();

      // Navigating to public vendor profile exposes zero sensitive credentials.
      await tester.ensureVisible(find.text('Davao Harvest Kitchen & Catering'));
      await tester.tap(find.text('Davao Harvest Kitchen & Catering'));
      await tester.pumpAndSettle();
      expect(find.byType(VendorPublicProfileScreen), findsOneWidget);
      expect(find.text('Portfolio Highlights'), findsOneWidget);
    });

    testWidgets('Unverified Customer is prompted to verify account before booking', (
      WidgetTester tester,
    ) async {
      final store = PreviewDiscoveryStore.detached();

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: ServiceDetailScreen(
            service: sampleService,
            catalogRepository: catalog,
            discoveryRepository: store,
            isAuthenticatedOverride: true,
            isVerifiedOverride: false,
            isAdminOverride: false,
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('Custom Inquiry'));
      await tester.tap(find.text('Custom Inquiry'));
      await tester.pumpAndSettle();

      expect(find.text('Account Verification Required'), findsOneWidget);
      expect(find.text('Verify Account'), findsOneWidget);
    });

    testWidgets('Verified Customer can shortlist services and sees Milestone 3 placeholder on Direct Book', (
      WidgetTester tester,
    ) async {
      final store = PreviewDiscoveryStore.detached();

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: ServiceDetailScreen(
            service: sampleService,
            catalogRepository: catalog,
            discoveryRepository: store,
            isAuthenticatedOverride: true,
            isVerifiedOverride: true,
            isAdminOverride: false,
          ),
        ),
      );
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('Save to Event Plan Shortlist'));
      await tester.tap(find.text('Save to Event Plan Shortlist'));
      await tester.pumpAndSettle();
      expect(store.isServiceShortlisted(sampleService.id), isTrue);

      ScaffoldMessenger.of(
        tester.element(find.byType(ServiceDetailScreen)),
      ).clearSnackBars();
      await tester.pumpAndSettle();

      await tester.ensureVisible(find.text('Direct Book'));
      await tester.tap(find.text('Direct Book'));
      await tester.pumpAndSettle();
      expect(
        find.text('Request Direct Booking — Upcoming in Milestone 3'),
        findsOneWidget,
      );
    });

    testWidgets('AiServiceDiscoveryView runs prompt preview and explains matches cleanly', (
      WidgetTester tester,
    ) async {
      final store = PreviewDiscoveryStore.detached();

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Scaffold(
            body: AiServiceDiscoveryView(
              catalogRepository: catalog,
              discoveryRepository: store,
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('AI-Assisted Discovery — Frontend Preview'), findsOneWidget);
      await tester.tap(find.text('Try: Davao Birthday (₱35k)'));
      await tester.pumpAndSettle();

      expect(find.text('Extracted Structured Criteria'), findsOneWidget);
      expect(find.text('Missing or Ambiguous Details'), findsOneWidget);
      expect(find.text('Est. ₱17,600 (80 pax)'), findsOneWidget);
      expect(
        find.textContaining('Matches requested Catering'),
        findsAtLeastNWidgets(1),
      );
    });

    testWidgets('EventPlanPreviewView calculates shortlist subtotal and edits basic event plan', (
      WidgetTester tester,
    ) async {
      final store = PreviewDiscoveryStore.detached();
      store.toggleShortlistService('srv-apo-party-decor'); // ₱8,500
      store.toggleShortlistVendor(sampleVendor.id);

      await tester.pumpWidget(
        MaterialApp(
          theme: AppTheme.lightTheme,
          home: Scaffold(
            body: EventPlanPreviewView(
              catalogRepository: catalog,
              discoveryRepository: store,
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.text('Event Plan Preview (Shortlist Organizer)'), findsOneWidget);
      expect(find.text('₱8,500'), findsOneWidget);
      expect(find.text('Shortlisted Services (1)'), findsOneWidget);
      expect(find.text('Shortlisted Vendors (1)'), findsOneWidget);

      await tester.enterText(
        find.widgetWithText(TextField, 'Event Title'),
        'Davao Birthday Preview',
      );
      expect(store.eventPlan.title, 'Davao Birthday Preview');
    });

    testWidgets('DashboardScreen renders mobile and tablet bottom navigation across Explore and Event Plan with integrated AI search', (
      WidgetTester tester,
    ) async {
      for (final size in [const Size(360, 780), const Size(820, 900)]) {
        tester.view.physicalSize = size;
        tester.view.devicePixelRatio = 1.0;

        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: DashboardScreen(key: ValueKey(size)),
          ),
        );
        await tester.pumpAndSettle();

        expect(find.text('Explore'), findsOneWidget);
        expect(find.text('AI Finder'), findsNothing);
        expect(find.text('Event Plan'), findsOneWidget);

        // Tapping the Explore search bar expands the integrated Smart Event Search panel inline
        await tester.tap(find.byIcon(Icons.auto_awesome_rounded).first);
        await tester.pumpAndSettle();
        expect(find.text('Smart Event Search'), findsOneWidget);

        await tester.tap(find.text('Event Plan'));
        await tester.pumpAndSettle();
        expect(
          find.text('Event Plan Preview (Shortlist Organizer)'),
          findsOneWidget,
        );

        tester.view.resetPhysicalSize();
        tester.view.resetDevicePixelRatio();
      }
    });

    testWidgets(
      'MarketplaceExploreView integrated AI search supports expand, discover results, refine, empty, error retry, and collapse',
      (WidgetTester tester) async {
        final fakeRepo = _ExploreFakeAiRepo();
        await tester.pumpWidget(
          MaterialApp(
            theme: AppTheme.lightTheme,
            home: Scaffold(
              body: MarketplaceExploreView(
                discoveryApiRepository: fakeRepo,
              ),
            ),
          ),
        );
        await tester.pumpAndSettle();

        // Idle: panel collapsed
        expect(find.text('Smart Event Search'), findsNothing);

        // Tap search bar -> expands panel
        await tester.tap(find.byType(TextField).first);
        await tester.pumpAndSettle();
        expect(find.text('Smart Event Search'), findsOneWidget);

        // Enter prompt and tap Find Services -> shows results
        await tester.enterText(
          find.byType(TextField).first,
          'Birthday catering in Davao for 80 guests under 40000',
        );
        await tester.tap(find.text('Find Services'));
        await tester.pumpAndSettle();
        expect(find.text('1 matching service'), findsOneWidget);
        expect(find.text('Davao Fiesta Catering'), findsOneWidget);

        // Refine -> calls refine() and updates empty state
        fakeRepo.nextMatches = const [];
        await tester.tap(find.text('Refine'));
        await tester.pumpAndSettle();
        await tester.tap(find.text('Apply'));
        await tester.pumpAndSettle();
        expect(
          find.text('No matching services found for these requirements.'),
          findsOneWidget,
        );

        // Error + Retry
        fakeRepo.shouldThrow = true;
        await tester.tap(find.text('Find Services'));
        await tester.pumpAndSettle();
        expect(find.text('Retry'), findsOneWidget);

        // Collapse
        await tester.tap(find.byTooltip('Collapse search'));
        await tester.pumpAndSettle();
        expect(find.text('Smart Event Search'), findsNothing);
      },
    );
  });
}

class _ExploreFakeAiRepo implements AiDiscoveryRepository {
  bool shouldThrow = false;
  List<AiMatchedServiceModel> nextMatches = const [
    AiMatchedServiceModel(
      serviceId: 'svc-1',
      vendorId: 'ven-1',
      vendorName: 'Davao Feast Co.',
      categoryId: 'cat-1',
      categoryName: 'Catering',
      categorySlug: 'catering',
      name: 'Davao Fiesta Catering',
      specialty: 'Buffet Catering',
      startingPricePhp: 28000,
      pricingMethod: MarketplacePricingMethod.perEvent,
      serviceCoverage: 'Davao City',
      matchScore: 95,
      matchReasons: ['Matches Catering', 'Within budget'],
    ),
  ];

  @override
  Future<AiDiscoverResponseModel> discover(
    String query, {
    DateTime? referenceDate,
  }) async {
    if (shouldThrow) throw Exception('Network error');
    return AiDiscoverResponseModel(
      query: query,
      extractionMode: 'slm',
      providerName: 'ollama',
      brief: const AiExtractedBriefModel(
        eventType: 'birthday',
        location: 'Davao City',
        guestCount: 80,
        budgetMaxPhp: 40000,
      ),
      matches: nextMatches,
    );
  }

  @override
  Future<AiDiscoverResponseModel> refine(AiCriteriaRefinePayload payload) async {
    if (shouldThrow) throw Exception('Network error');
    return AiDiscoverResponseModel(
      query: 'refined',
      extractionMode: 'slm',
      providerName: 'ollama',
      brief: const AiExtractedBriefModel(
        eventType: 'birthday',
        location: 'Davao City',
      ),
      matches: nextMatches,
    );
  }
}
