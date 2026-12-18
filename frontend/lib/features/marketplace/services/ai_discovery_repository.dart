import '../../../core/services/handaan_api_client.dart';
import '../../../core/state/app_session.dart';
import '../models/ai_discovery_models.dart';

/// Repository contract for live SQL-grounded AI-assisted service discovery.
abstract interface class AiDiscoveryRepository {
  Future<AiDiscoverResponseModel> discover(
    String query, {
    DateTime? referenceDate,
  });

  Future<AiDiscoverResponseModel> refine(AiCriteriaRefinePayload payload);
}

/// Live FastAPI implementation connecting to `/api/marketplace/ai-discover`
/// and `/api/marketplace/ai-discover/refine` with authentication-aware headers.
class LiveAiDiscoveryRepository implements AiDiscoveryRepository {
  LiveAiDiscoveryRepository({
    HandaanApiClient? client,
    AppSession? session,
    this.forceRequireAuth,
  }) : _client = client ?? HandaanApiClient(),
       sessionOverride = session;

  static final LiveAiDiscoveryRepository instance = LiveAiDiscoveryRepository();
  static const Duration aiRequestTimeout = Duration(seconds: 60);

  final HandaanApiClient _client;
  final AppSession? sessionOverride;
  final bool? forceRequireAuth;

  bool get _shouldAttachAuth {
    if (forceRequireAuth != null) return forceRequireAuth!;
    try {
      final resolved = sessionOverride ?? AppSession.instance;
      return resolved.isAuthenticated;
    } catch (_) {
      return false;
    }
  }

  @override
  Future<AiDiscoverResponseModel> discover(
    String query, {
    DateTime? referenceDate,
  }) async {
    final payload = <String, dynamic>{
      'query': query.trim(),
      if (referenceDate != null) 'reference_date': formatIsoDate(referenceDate),
    };
    final json = await _client.post(
      '/api/marketplace/ai-discover',
      body: payload,
      requireAuth: _shouldAttachAuth,
      requestTimeout: aiRequestTimeout,
    );
    return AiDiscoverResponseModel.fromJson(json);
  }

  @override
  Future<AiDiscoverResponseModel> refine(
    AiCriteriaRefinePayload payload,
  ) async {
    final json = await _client.post(
      '/api/marketplace/ai-discover/refine',
      body: payload.toJson(),
      requireAuth: _shouldAttachAuth,
      requestTimeout: aiRequestTimeout,
    );
    return AiDiscoverResponseModel.fromJson(json);
  }
}
