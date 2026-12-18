import 'package:flutter/material.dart';

import '../../../core/preview/marketplace_catalog_repository.dart';
import '../../../core/preview/preview_marketplace_repository.dart';
import '../../../core/services/handaan_api_client.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_navigation_drawer.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../../../shared/widgets/app_state_views.dart';
import '../../../shared/widgets/liquid_glass.dart';
import '../models/ai_discovery_models.dart';
import '../models/marketplace_models.dart';
import '../services/ai_discovery_repository.dart';
import '../widgets/marketplace_access_guard.dart';
import '../widgets/marketplace_service_card.dart';
import 'service_detail_screen.dart';

/// Standalone route wrapper around [AiServiceDiscoveryView] for drawer navigation.
class AiServiceDiscoveryScreen extends StatelessWidget {
  const AiServiceDiscoveryScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('AI Service Finder'),
        actions: const [AppDrawerMenuButton()],
      ),
      endDrawer: buildRoleNavigationDrawer(context, activeItemId: 'ai_finder'),
      body: const GlassBackdrop(
        child: SafeArea(child: AiServiceDiscoveryView()),
      ),
    );
  }
}

/// Natural-language event discovery view connected to Handaan's live FastAPI
/// SQL-grounded AI discovery endpoints, with explicit preview compatibility
/// when a local [AiDiscoveryPreviewEngine] or [MarketplaceCatalogRepository]
/// override is injected for offline widget tests.
class AiServiceDiscoveryView extends StatefulWidget {
  const AiServiceDiscoveryView({
    super.key,
    this.catalogRepository,
    this.discoveryRepository,
    this.aiEngine,
    this.discoveryApiRepository,
    this.sessionOverride,
    this.bottomPadding = 24,
  });

  final MarketplaceCatalogRepository? catalogRepository;
  final PreviewDiscoveryStore? discoveryRepository;
  final AiDiscoveryPreviewEngine? aiEngine;
  final AiDiscoveryRepository? discoveryApiRepository;
  final AppSession? sessionOverride;
  final double bottomPadding;

  @override
  State<AiServiceDiscoveryView> createState() => _AiServiceDiscoveryViewState();
}

class _AiServiceDiscoveryViewState extends State<AiServiceDiscoveryView> {
  static const _davaoBirthdayExample =
      "I'm organizing a birthday party for around 80 people in Davao. I need catering, decorations, and a photographer. My budget is around ₱35,000.";
  static const _davaoWeddingExample =
      'Planning a garden wedding in Davao City for 150 guests next December with a venue, catering, floral styling, and live music around ₱180,000.';

  late final MarketplaceCatalogRepository _catalog =
      widget.catalogRepository ?? PreviewMarketplaceCatalogRepository.instance;
  late final PreviewDiscoveryStore _discovery =
      widget.discoveryRepository ?? PreviewDiscoveryStore.instance;
  late final AiDiscoveryPreviewEngine _engine =
      widget.aiEngine ?? const RuleBasedAiDiscoveryPreview();
  late final AiDiscoveryRepository _apiRepository =
      widget.discoveryApiRepository ??
      LiveAiDiscoveryRepository(session: widget.sessionOverride);

  bool get _isLegacyPreviewMode =>
      widget.aiEngine != null ||
      (widget.catalogRepository != null && widget.discoveryApiRepository == null);

  final _promptController = TextEditingController();

  // Legacy preview state (retained solely for explicit M2 preview overrides)
  ({AiEventBrief brief, List<AiServiceMatch> matches})? _previewAnalysis;

  // Live FastAPI discovery state
  AiDiscoverResponseModel? _liveResponse;
  bool _isLoading = false;
  String? _validationError;
  String? _apiError;
  VoidCallback? _lastRetryAction;

  @override
  void dispose() {
    _promptController.dispose();
    super.dispose();
  }

  Future<void> _submitDiscovery([String? preset]) async {
    if (preset != null) {
      _promptController.text = preset;
    }
    final text = _promptController.text.trim();
    if (text.isEmpty) {
      setState(() {
        _validationError =
            'Describe your event type, location, guest count, or needed services first.';
        _apiError = null;
        if (_isLegacyPreviewMode) {
          _previewAnalysis = null;
        }
      });
      return;
    }

    if (_isLegacyPreviewMode) {
      setState(() {
        _validationError = null;
        _apiError = null;
        _previewAnalysis = _engine.analyzeEventBrief(text, _catalog);
      });
      return;
    }

    if (text.length < 5) {
      setState(() {
        _validationError =
            'Please enter at least 5 characters so we can extract your event details.';
        _apiError = null;
      });
      return;
    }
    if (text.length > 1000) {
      setState(() {
        _validationError =
            'Event description must not exceed 1,000 characters.';
        _apiError = null;
      });
      return;
    }

    await _runLiveRequest(() => _apiRepository.discover(text));
  }

  Future<void> _submitRefinement(AiCriteriaRefinePayload payload) async {
    await _runLiveRequest(() => _apiRepository.refine(payload));
  }

  Future<void> _runLiveRequest(
    Future<AiDiscoverResponseModel> Function() requestFn,
  ) async {
    setState(() {
      _validationError = null;
      _apiError = null;
      _isLoading = true;
      _lastRetryAction = () => _runLiveRequest(requestFn);
    });

    try {
      final result = await requestFn();
      if (!mounted) return;
      setState(() {
        _liveResponse = result;
        _isLoading = false;
      });
    } on HandaanApiException catch (exc) {
      if (!mounted) return;
      setState(() {
        _apiError = exc.message;
        _isLoading = false;
      });
    } catch (error) {
      if (!mounted) return;
      setState(() {
        _apiError = 'Unable to complete discovery request. ($error)';
        _isLoading = false;
      });
    }
  }

  Future<void> _openRefineDialog() async {
    final current = _liveResponse;
    if (current == null || _isLoading) return;

    final updatedPayload = await showDialog<AiCriteriaRefinePayload>(
      context: context,
      builder: (context) => _RefineCriteriaDialog(brief: current.brief),
    );
    if (updatedPayload != null) {
      await _submitRefinement(updatedPayload);
    }
  }

  void _openService(MarketplaceService service) {
    _discovery.recordServiceExplored(service.id);
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => ServiceDetailScreen(
          service: service,
          catalogRepository: _catalog,
          discoveryRepository: _discovery,
          sessionOverride: widget.sessionOverride,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final previewAnalysis = _previewAnalysis;
    final liveResponse = _liveResponse;

    return SingleChildScrollView(
      padding: EdgeInsets.fromLTRB(16, 16, 16, widget.bottomPadding),
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 860),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (_isLegacyPreviewMode)
                const AppPreviewBanner(
                  title: 'AI-Assisted Discovery — Frontend Preview',
                  message:
                      'Uses a local rule-based requirement parser over sample catalog items. No live AI backend endpoint is called; ready for future open-source LLM integration.',
                )
              else
                _LiveDiscoveryInfoBanner(
                  advisoryNote:
                      liveResponse?.advisoryNote ??
                      'AI suggestions assist service discovery only; availability and pricing must be verified before inquiry or booking.',
                  extractionMode: liveResponse?.extractionMode,
                  providerName: liveResponse?.providerName,
                ),
              const SizedBox(height: 16),
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Describe Your Event',
                        style: TextStyle(
                          fontSize: 16.5,
                          fontWeight: FontWeight.w700,
                          color: AppColors.textPrimary,
                        ),
                      ),
                      const SizedBox(height: 4),
                      const Text(
                        'Include event type, approximate guest count, city/region, target date, needed services, and estimated budget.',
                        style: TextStyle(
                          fontSize: 12.5,
                          color: AppColors.textSecondary,
                        ),
                      ),
                      const SizedBox(height: 12),
                      TextField(
                        controller: _promptController,
                        maxLines: 4,
                        enabled: !_isLoading,
                        decoration: InputDecoration(
                          hintText: _davaoBirthdayExample,
                          errorText: _validationError,
                        ),
                      ),
                      const SizedBox(height: 10),
                      Wrap(
                        spacing: 8,
                        runSpacing: 6,
                        children: [
                          ActionChip(
                            label: const Text('Try: Davao Birthday (₱35k)'),
                            onPressed: _isLoading
                                ? null
                                : () => _submitDiscovery(_davaoBirthdayExample),
                          ),
                          ActionChip(
                            label: const Text('Try: Davao Wedding (₱180k)'),
                            onPressed: _isLoading
                                ? null
                                : () => _submitDiscovery(_davaoWeddingExample),
                          ),
                        ],
                      ),
                      const SizedBox(height: 14),
                      SizedBox(
                        width: double.infinity,
                        child: ElevatedButton.icon(
                          onPressed: _isLoading ? null : _submitDiscovery,
                          icon: _isLoading
                              ? const SizedBox(
                                  width: 18,
                                  height: 18,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                    color: Colors.white,
                                  ),
                                )
                              : const Icon(Icons.auto_awesome_outlined),
                          label: Text(
                            _isLoading
                                ? 'Finding Matching Services...'
                                : (_isLegacyPreviewMode
                                      ? 'Analyze Requirements (Preview)'
                                      : 'Find Matching Services'),
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              if (_isLoading) ...[
                const SizedBox(height: 16),
                const LinearProgressIndicator(),
              ],
              if (_apiError != null) ...[
                const SizedBox(height: 16),
                AppErrorBanner(
                  message: _apiError!,
                  onRetry: _lastRetryAction,
                ),
              ],
              if (!_isLegacyPreviewMode && liveResponse != null) ...[
                const SizedBox(height: 18),
                _LiveExtractedBriefCard(
                  brief: liveResponse.brief,
                  onEditCriteria: _isLoading ? null : _openRefineDialog,
                ),
                if (liveResponse.brief.clarificationPrompts.isNotEmpty ||
                    liveResponse.brief.missingFields.isNotEmpty ||
                    liveResponse.brief.ambiguousFields.isNotEmpty) ...[
                  const SizedBox(height: 14),
                  _MissingInfoCard(
                    missingItems:
                        liveResponse.brief.clarificationPrompts.isNotEmpty
                        ? liveResponse.brief.clarificationPrompts
                        : [
                            ...liveResponse.brief.missingFields.map(
                              (f) => 'Missing: $f',
                            ),
                            ...liveResponse.brief.ambiguousFields.map(
                              (f) => 'Ambiguous: $f',
                            ),
                          ],
                  ),
                ],
                const SizedBox(height: 18),
                AppSectionHeader(
                  title:
                      'Grounded Marketplace Matches (${liveResponse.matches.length})',
                  subtitle:
                      'Active approved services matched against SQL pricing, location, and availability',
                ),
                const SizedBox(height: 10),
                if (liveResponse.matches.isEmpty)
                  AppEmptyState(
                    icon: Icons.manage_search_rounded,
                    title: 'No Matching Active Services',
                    subtitle:
                        'Try broadening your budget, changing the city, or adjusting the event date.',
                    action: OutlinedButton.icon(
                      onPressed: _openRefineDialog,
                      icon: const Icon(Icons.tune_rounded, size: 16),
                      label: const Text('Edit Criteria'),
                    ),
                  )
                else
                  ListenableBuilder(
                    listenable: _discovery,
                    builder: (context, _) {
                      return Column(
                        children: [
                          for (final match in liveResponse.matches) ...[
                            _LiveAiMatchResultCard(
                              match: match,
                              guestCount: liveResponse.brief.guestCount,
                              isShortlisted: _discovery.isServiceShortlisted(
                                match.serviceId,
                              ),
                              onTap: () => _openService(
                                match.toMarketplaceService(
                                  eventDate: liveResponse.brief.eventDate,
                                ),
                              ),
                              onToggleShortlist: () {
                                if (!MarketplaceAccessGuard.ensureCanShortlist(
                                  context,
                                  sessionOverride: widget.sessionOverride,
                                )) {
                                  return;
                                }
                                _discovery.toggleShortlistService(
                                  match.serviceId,
                                );
                              },
                            ),
                            const SizedBox(height: 12),
                          ],
                        ],
                      );
                    },
                  ),
              ],
              if (_isLegacyPreviewMode && previewAnalysis != null) ...[
                const SizedBox(height: 18),
                _ExtractedBriefCard(
                  brief: previewAnalysis.brief,
                  catalog: _catalog,
                ),
                if (previewAnalysis.brief.missingInformation.isNotEmpty) ...[
                  const SizedBox(height: 14),
                  _MissingInfoCard(
                    missingItems: previewAnalysis.brief.missingInformation,
                  ),
                ],
                const SizedBox(height: 18),
                AppSectionHeader(
                  title:
                      'Sample Marketplace Matches (${previewAnalysis.matches.length})',
                  subtitle:
                      'Ranked against extracted requirements with transparent reasons',
                ),
                const SizedBox(height: 10),
                if (previewAnalysis.matches.isEmpty)
                  const AppEmptyState(
                    icon: Icons.manage_search_rounded,
                    title: 'No Matching Sample Services',
                    subtitle:
                        'Add a recognizable location (e.g. Davao, Tagaytay, Metro Manila) or service category (catering, decor, photo, venue).',
                  )
                else
                  ListenableBuilder(
                    listenable: _discovery,
                    builder: (context, _) {
                      return Column(
                        children: [
                          for (final match in previewAnalysis.matches) ...[
                            _AiMatchResultCard(
                              match: match,
                              guestCount: previewAnalysis.brief.guestCount,
                              isShortlisted: _discovery.isServiceShortlisted(
                                match.service.id,
                              ),
                              onTap: () => _openService(match.service),
                              onToggleShortlist: () {
                                if (!MarketplaceAccessGuard.ensureCanShortlist(
                                  context,
                                  sessionOverride: widget.sessionOverride,
                                )) {
                                  return;
                                }
                                _discovery.toggleShortlistService(
                                  match.service.id,
                                );
                              },
                            ),
                            const SizedBox(height: 12),
                          ],
                        ],
                      );
                    },
                  ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}

class _LiveDiscoveryInfoBanner extends StatelessWidget {
  const _LiveDiscoveryInfoBanner({
    required this.advisoryNote,
    this.extractionMode,
    this.providerName,
  });

  final String advisoryNote;
  final String? extractionMode;
  final String? providerName;

  @override
  Widget build(BuildContext context) {
    final modeBadge = extractionMode == null
        ? 'SQL-Grounded Search'
        : 'Mode: $extractionMode (${providerName ?? 'server'})';

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppColors.primaryLight,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.primary.withValues(alpha: 0.25)),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Icon(
            Icons.auto_awesome_rounded,
            size: 18,
            color: AppColors.primary,
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'AI-Assisted Service Discovery • $modeBadge',
                  style: const TextStyle(
                    fontSize: 12.5,
                    fontWeight: FontWeight.w700,
                    color: AppColors.primary,
                  ),
                ),
                const SizedBox(height: 2),
                Text(
                  advisoryNote,
                  style: const TextStyle(
                    fontSize: 12,
                    color: AppColors.textSecondary,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _LiveExtractedBriefCard extends StatelessWidget {
  const _LiveExtractedBriefCard({
    required this.brief,
    required this.onEditCriteria,
  });

  final AiExtractedBriefModel brief;
  final VoidCallback? onEditCriteria;

  String _formatBudget() {
    if (brief.budgetMinPhp != null && brief.budgetMaxPhp != null) {
      return '${formatPhp(brief.budgetMinPhp!)} – ${formatPhp(brief.budgetMaxPhp!)}';
    }
    if (brief.budgetMaxPhp != null) {
      return 'Up to ${formatPhp(brief.budgetMaxPhp!)}';
    }
    if (brief.budgetMinPhp != null) {
      return 'From ${formatPhp(brief.budgetMinPhp!)}';
    }
    return 'Not specified';
  }

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const Expanded(
                  child: Text(
                    'Extracted Structured Criteria',
                    style: TextStyle(
                      fontSize: 15,
                      fontWeight: FontWeight.w700,
                      color: AppColors.textPrimary,
                    ),
                  ),
                ),
                OutlinedButton.icon(
                  onPressed: onEditCriteria,
                  icon: const Icon(Icons.tune_rounded, size: 16),
                  label: const Text('Edit Criteria'),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _BriefChip(
                  label: 'Event Type',
                  value: brief.eventType ?? 'Not specified',
                ),
                _BriefChip(
                  label: 'Guests',
                  value: brief.guestCount != null
                      ? '${brief.guestCount} people'
                      : 'Not specified',
                ),
                _BriefChip(
                  label: 'Location',
                  value: brief.city ?? brief.location ?? 'Not specified',
                ),
                _BriefChip(label: 'Budget', value: _formatBudget()),
                _BriefChip(
                  label: 'Event Date',
                  value: brief.eventDate != null
                      ? formatIsoDate(brief.eventDate!)
                      : 'Not specified',
                ),
              ],
            ),
            if (brief.requiredCategories.isNotEmpty) ...[
              const SizedBox(height: 10),
              const Text(
                'Requested Service Categories:',
                style: TextStyle(fontSize: 12, color: AppColors.textMuted),
              ),
              const SizedBox(height: 6),
              Wrap(
                spacing: 6,
                runSpacing: 6,
                children: brief.requiredCategories
                    .map(
                      (slug) => Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 10,
                          vertical: 4,
                        ),
                        decoration: BoxDecoration(
                          color: AppColors.primaryLight,
                          borderRadius: BorderRadius.circular(16),
                        ),
                        child: Text(
                          slug,
                          style: const TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: AppColors.primary,
                          ),
                        ),
                      ),
                    )
                    .toList(),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _RefineCriteriaDialog extends StatefulWidget {
  const _RefineCriteriaDialog({required this.brief});

  final AiExtractedBriefModel brief;

  @override
  State<_RefineCriteriaDialog> createState() => _RefineCriteriaDialogState();
}

class _RefineCriteriaDialogState extends State<_RefineCriteriaDialog> {
  late final TextEditingController _eventTypeCtrl;
  late final TextEditingController _cityCtrl;
  late final TextEditingController _guestsCtrl;
  late final TextEditingController _budgetMaxCtrl;
  late final TextEditingController _categoriesCtrl;
  DateTime? _selectedDate;
  String? _formError;

  @override
  void initState() {
    super.initState();
    _eventTypeCtrl = TextEditingController(text: widget.brief.eventType ?? '');
    _cityCtrl = TextEditingController(
      text: widget.brief.city ?? widget.brief.location ?? '',
    );
    _guestsCtrl = TextEditingController(
      text: widget.brief.guestCount?.toString() ?? '',
    );
    _budgetMaxCtrl = TextEditingController(
      text: widget.brief.budgetMaxPhp != null
          ? widget.brief.budgetMaxPhp!.toStringAsFixed(0)
          : '',
    );
    _categoriesCtrl = TextEditingController(
      text: widget.brief.requiredCategories.join(', '),
    );
    _selectedDate = widget.brief.eventDate;
  }

  @override
  void dispose() {
    _eventTypeCtrl.dispose();
    _cityCtrl.dispose();
    _guestsCtrl.dispose();
    _budgetMaxCtrl.dispose();
    _categoriesCtrl.dispose();
    super.dispose();
  }

  Future<void> _pickDate() async {
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: _selectedDate ?? now.add(const Duration(days: 30)),
      firstDate: now,
      lastDate: now.add(const Duration(days: 730)),
    );
    if (picked != null) {
      setState(() => _selectedDate = picked);
    }
  }

  void _apply() {
    int? guestCount;
    final guestsRaw = _guestsCtrl.text.trim();
    if (guestsRaw.isNotEmpty) {
      guestCount = int.tryParse(guestsRaw);
      if (guestCount == null || guestCount < 1) {
        setState(() => _formError = 'Guest count must be a positive integer.');
        return;
      }
    }

    double? budgetMax;
    final budgetRaw = _budgetMaxCtrl.text.trim().replaceAll(',', '');
    if (budgetRaw.isNotEmpty) {
      budgetMax = double.tryParse(budgetRaw);
      if (budgetMax == null || budgetMax < 0) {
        setState(() => _formError = 'Budget must be a valid PHP amount.');
        return;
      }
    }

    final categories = _categoriesCtrl.text
        .split(',')
        .map((e) => e.trim())
        .where((e) => e.isNotEmpty)
        .toList();

    final cityText = _cityCtrl.text.trim();
    final eventTypeText = _eventTypeCtrl.text.trim();

    Navigator.of(context).pop(
      AiCriteriaRefinePayload(
        eventType: eventTypeText.isEmpty ? null : eventTypeText,
        requiredCategories: categories,
        location: cityText.isEmpty ? null : cityText,
        city: cityText.isEmpty ? null : cityText,
        budgetMaxPhp: budgetMax,
        guestCount: guestCount,
        eventDate: _selectedDate,
        previousBrief: widget.brief,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: const Text('Refine Discovery Criteria'),
      content: SingleChildScrollView(
        child: SizedBox(
          width: 420,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (_formError != null) ...[
                Text(
                  _formError!,
                  style: const TextStyle(color: AppColors.error, fontSize: 12),
                ),
                const SizedBox(height: 8),
              ],
              TextField(
                controller: _eventTypeCtrl,
                decoration: const InputDecoration(labelText: 'Event Type'),
              ),
              const SizedBox(height: 10),
              TextField(
                controller: _cityCtrl,
                decoration: const InputDecoration(labelText: 'City / Location'),
              ),
              const SizedBox(height: 10),
              TextField(
                controller: _categoriesCtrl,
                decoration: const InputDecoration(
                  labelText: 'Categories (comma-separated)',
                  hintText: 'catering, venues, photo-video',
                ),
              ),
              const SizedBox(height: 10),
              TextField(
                controller: _guestsCtrl,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(labelText: 'Guest Count'),
              ),
              const SizedBox(height: 10),
              TextField(
                controller: _budgetMaxCtrl,
                keyboardType: TextInputType.number,
                decoration: const InputDecoration(
                  labelText: 'Maximum Budget (PHP)',
                ),
              ),
              const SizedBox(height: 10),
              Row(
                children: [
                  Expanded(
                    child: Text(
                      _selectedDate != null
                          ? 'Date: ${formatIsoDate(_selectedDate!)}'
                          : 'Event Date: Not specified',
                      style: const TextStyle(fontSize: 13),
                    ),
                  ),
                  TextButton.icon(
                    onPressed: _pickDate,
                    icon: const Icon(Icons.calendar_today_rounded, size: 16),
                    label: const Text('Select Date'),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _apply,
          child: const Text('Apply Refinement'),
        ),
      ],
    );
  }
}

class _LiveAiMatchResultCard extends StatelessWidget {
  const _LiveAiMatchResultCard({
    required this.match,
    required this.guestCount,
    required this.isShortlisted,
    required this.onTap,
    required this.onToggleShortlist,
  });

  final AiMatchedServiceModel match;
  final int? guestCount;
  final bool isShortlisted;
  final VoidCallback onTap;
  final VoidCallback onToggleShortlist;

  @override
  Widget build(BuildContext context) {
    final mappedService = match.toMarketplaceService();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        MarketplaceServiceCard(
          service: mappedService,
          isShortlisted: isShortlisted,
          onTap: onTap,
          onToggleShortlist: onToggleShortlist,
        ),
        Padding(
          padding: const EdgeInsets.only(top: 6, left: 4, right: 4),
          child: Wrap(
            spacing: 6,
            runSpacing: 6,
            children: [
              Container(
                padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                decoration: BoxDecoration(
                  color: AppColors.primaryLight,
                  borderRadius: BorderRadius.circular(8),
                ),
                child: Text(
                  '${(match.matchScore * 100).round()}% match',
                  style: const TextStyle(
                    fontSize: 11.5,
                    fontWeight: FontWeight.w700,
                    color: AppColors.primary,
                  ),
                ),
              ),
              if (match.isAvailableOnDate == true)
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 4,
                  ),
                  decoration: BoxDecoration(
                    color: AppColors.accentLight,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: const Text(
                    'Available on target date',
                    style: TextStyle(
                      fontSize: 11.5,
                      fontWeight: FontWeight.w700,
                      color: AppColors.success,
                    ),
                  ),
                ),
              if (guestCount != null &&
                  match.pricingMethod == MarketplacePricingMethod.perPerson)
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 4,
                  ),
                  decoration: BoxDecoration(
                    color: AppColors.primaryLight,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text(
                    'Est. ${formatPhp(match.estimatedCostPhp(guestCount))} ($guestCount pax)',
                    style: const TextStyle(
                      fontSize: 11.5,
                      fontWeight: FontWeight.w700,
                      color: AppColors.primary,
                    ),
                  ),
                ),
              for (final reason in match.matchReasons)
                Container(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 8,
                    vertical: 4,
                  ),
                  decoration: BoxDecoration(
                    color: AppColors.accentLight,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Text(
                    reason,
                    style: const TextStyle(
                      fontSize: 11.5,
                      fontWeight: FontWeight.w600,
                      color: AppColors.success,
                    ),
                  ),
                ),
            ],
          ),
        ),
      ],
    );
  }
}

class _ExtractedBriefCard extends StatelessWidget {
  const _ExtractedBriefCard({required this.brief, required this.catalog});

  final AiEventBrief brief;
  final MarketplaceCatalogRepository catalog;

  @override
  Widget build(BuildContext context) {
    final categories = catalog.getCategories();
    final categoryLabels = brief.requestedCategorySlugs.map((slug) {
      for (final c in categories) {
        if (c.slug == slug) return c.name;
      }
      return slug;
    }).toList();

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Extracted Structured Criteria',
              style: TextStyle(
                fontSize: 15,
                fontWeight: FontWeight.w700,
                color: AppColors.textPrimary,
              ),
            ),
            const SizedBox(height: 10),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                _BriefChip(
                  label: 'Event Type',
                  value: brief.eventType ?? 'Not specified',
                ),
                _BriefChip(
                  label: 'Guests',
                  value: brief.guestCount != null
                      ? '${brief.guestCount} people'
                      : 'Not specified',
                ),
                _BriefChip(
                  label: 'Location',
                  value: brief.location ?? 'Not specified',
                ),
                _BriefChip(
                  label: 'Budget',
                  value: brief.budgetPhp != null
                      ? formatPhp(brief.budgetPhp!)
                      : 'Not specified',
                ),
              ],
            ),
            if (categoryLabels.isNotEmpty) ...[
              const SizedBox(height: 10),
              const Text(
                'Requested Service Categories:',
                style: TextStyle(fontSize: 12, color: AppColors.textMuted),
              ),
              const SizedBox(height: 6),
              Wrap(
                spacing: 6,
                runSpacing: 6,
                children: categoryLabels
                    .map(
                      (name) => Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 10,
                          vertical: 4,
                        ),
                        decoration: BoxDecoration(
                          color: AppColors.primaryLight,
                          borderRadius: BorderRadius.circular(16),
                        ),
                        child: Text(
                          name,
                          style: const TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w600,
                            color: AppColors.primary,
                          ),
                        ),
                      ),
                    )
                    .toList(),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _BriefChip extends StatelessWidget {
  const _BriefChip({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: AppColors.background,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: AppColors.border),
      ),
      child: RichText(
        text: TextSpan(
          style: const TextStyle(fontSize: 12.5, color: AppColors.textPrimary),
          children: [
            TextSpan(
              text: '$label: ',
              style: const TextStyle(color: AppColors.textMuted),
            ),
            TextSpan(
              text: value,
              style: const TextStyle(fontWeight: FontWeight.w700),
            ),
          ],
        ),
      ),
    );
  }
}

class _MissingInfoCard extends StatelessWidget {
  const _MissingInfoCard({required this.missingItems});

  final List<String> missingItems;

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: AppColors.warningLight,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.warning.withValues(alpha: 0.35)),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          const Row(
            children: [
              Icon(
                Icons.help_outline_rounded,
                size: 18,
                color: AppColors.warning,
              ),
              SizedBox(width: 8),
              Text(
                'Missing or Ambiguous Details',
                style: TextStyle(
                  fontSize: 13,
                  fontWeight: FontWeight.w700,
                  color: AppColors.warning,
                ),
              ),
            ],
          ),
          const SizedBox(height: 6),
          for (final item in missingItems)
            Padding(
              padding: const EdgeInsets.only(bottom: 3),
              child: Text(
                '• $item',
                style: const TextStyle(
                  fontSize: 12.5,
                  color: AppColors.textPrimary,
                ),
              ),
            ),
        ],
      ),
    );
  }
}

class _AiMatchResultCard extends StatelessWidget {
  const _AiMatchResultCard({
    required this.match,
    required this.guestCount,
    required this.isShortlisted,
    required this.onTap,
    required this.onToggleShortlist,
  });

  final AiServiceMatch match;
  final int? guestCount;
  final bool isShortlisted;
  final VoidCallback onTap;
  final VoidCallback onToggleShortlist;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        MarketplaceServiceCard(
          service: match.service,
          isShortlisted: isShortlisted,
          onTap: onTap,
          onToggleShortlist: onToggleShortlist,
        ),
        if (match.matchReasons.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 6, left: 4, right: 4),
            child: Wrap(
              spacing: 6,
              runSpacing: 6,
              children: [
                if (guestCount != null &&
                    match.service.pricingMethod ==
                        MarketplacePricingMethod.perPerson)
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 8,
                      vertical: 4,
                    ),
                    decoration: BoxDecoration(
                      color: AppColors.primaryLight,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      'Est. ${formatPhp(match.estimatedCostPhp)} ($guestCount pax)',
                      style: const TextStyle(
                        fontSize: 11.5,
                        fontWeight: FontWeight.w700,
                        color: AppColors.primary,
                      ),
                    ),
                  ),
                for (final reason in match.matchReasons)
                  Container(
                    padding: const EdgeInsets.symmetric(
                      horizontal: 8,
                      vertical: 4,
                    ),
                    decoration: BoxDecoration(
                      color: AppColors.accentLight,
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      reason,
                      style: const TextStyle(
                        fontSize: 11.5,
                        fontWeight: FontWeight.w600,
                        color: AppColors.success,
                      ),
                    ),
                  ),
              ],
            ),
          ),
      ],
    );
  }
}
