import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../models/reviews_support_models.dart';
import '../services/reviews_support_repository.dart';

class VendorReviewsScreen extends StatefulWidget {
  const VendorReviewsScreen({
    super.key,
    this.vendorId,
    this.vendorName,
    this.isVendorPortal = false,
    this.repository,
  });

  final String? vendorId;
  final String? vendorName;
  final bool isVendorPortal;
  final ReviewsSupportRepository? repository;

  @override
  State<VendorReviewsScreen> createState() => _VendorReviewsScreenState();
}

class _VendorReviewsScreenState extends State<VendorReviewsScreen> {
  late final ReviewsSupportRepository _repository =
      widget.repository ?? LiveReviewsSupportRepository();

  bool _isLoading = true;
  String? _error;
  RatingSummaryModel? _summary;
  List<ReviewModel> _reviews = const [];

  @override
  void initState() {
    super.initState();
    _loadReviews();
  }

  Future<void> _loadReviews() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final page = widget.isVendorPortal
          ? await _repository.listVendorPortalReviews()
          : await _repository.listPublicVendorReviews(widget.vendorId ?? '');
      if (!mounted) return;
      setState(() {
        _summary = page.ratingSummary;
        _reviews = page.items;
        _isLoading = false;
      });
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _error = err.toString();
        _isLoading = false;
      });
    }
  }

  Future<void> _openReplyDialog(ReviewModel review) async {
    final updated = await showDialog<ReviewModel>(
      context: context,
      barrierDismissible: false,
      builder: (_) => _VendorReplyDialog(
        review: review,
        repository: _repository,
      ),
    );

    if (updated != null && mounted) {
      await _loadReviews();
    }
  }

  @override
  Widget build(BuildContext context) {
    final title = widget.isVendorPortal
        ? 'Customer Reviews'
        : '${widget.vendorName ?? 'Vendor'} Reviews';

    return Scaffold(
      appBar: AppBar(
        title: Text(title),
        actions: [
          IconButton(
            tooltip: 'Refresh reviews',
            icon: const Icon(Icons.refresh),
            onPressed: _isLoading ? null : _loadReviews,
          ),
        ],
      ),
      body: _buildBody(),
    );
  }

  Widget _buildBody() {
    if (_isLoading) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_error != null) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Icon(Icons.star_outline, size: 48, color: AppColors.error),
              const SizedBox(height: 12),
              Text(
                'Unable to load reviews',
                style: Theme.of(context).textTheme.titleMedium,
              ),
              const SizedBox(height: 8),
              Text(_error!, textAlign: TextAlign.center),
              const SizedBox(height: 16),
              ElevatedButton(
                onPressed: _loadReviews,
                child: const Text('Retry'),
              ),
            ],
          ),
        ),
      );
    }

    final summary = _summary;
    return RefreshIndicator(
      onRefresh: _loadReviews,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (summary != null) _buildSummaryCard(summary),
          const SizedBox(height: 16),
          if (_reviews.isEmpty)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 48),
              child: Center(
                child: Text(
                  'No published reviews yet.',
                  style: TextStyle(color: AppColors.textSecondary),
                ),
              ),
            )
          else
            ..._reviews.map(_buildReviewCard),
        ],
      ),
    );
  }

  Widget _buildSummaryCard(RatingSummaryModel summary) {
    return Card(
      margin: EdgeInsets.zero,
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          children: [
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  summary.averageScore.toStringAsFixed(2),
                  style: const TextStyle(
                    fontSize: 32,
                    fontWeight: FontWeight.w800,
                    color: AppColors.primary,
                  ),
                ),
                Text(
                  '${summary.totalReviews} ${summary.totalReviews == 1 ? 'review' : 'reviews'}',
                  style: const TextStyle(color: AppColors.textSecondary),
                ),
              ],
            ),
            const SizedBox(width: 24),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('5★: ${summary.fiveStarCount}  •  4★: ${summary.fourStarCount}'),
                  Text('3★: ${summary.threeStarCount}  •  2★: ${summary.twoStarCount}  •  1★: ${summary.oneStarCount}'),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildReviewCard(ReviewModel review) {
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    review.customerName,
                    style: const TextStyle(fontWeight: FontWeight.w700),
                  ),
                ),
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: List.generate(
                    5,
                    (i) => Icon(
                      i < review.ratingScore ? Icons.star : Icons.star_border,
                      size: 16,
                      color: i < review.ratingScore
                          ? Colors.amber
                          : AppColors.textMuted,
                    ),
                  ),
                ),
              ],
            ),
            if (review.title != null && review.title!.isNotEmpty) ...[
              const SizedBox(height: 6),
              Text(
                review.title!,
                style: const TextStyle(fontWeight: FontWeight.w600),
              ),
            ],
            if (review.comment != null && review.comment!.isNotEmpty) ...[
              const SizedBox(height: 4),
              Text(review.comment!),
            ],
            if (review.vendorResponse != null &&
                review.vendorResponse!.isNotEmpty) ...[
              const SizedBox(height: 10),
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(12),
                decoration: BoxDecoration(
                  color: AppColors.primaryLight,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text(
                      'Vendor Response',
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w700,
                        color: AppColors.primary,
                      ),
                    ),
                    const SizedBox(height: 4),
                    Text(review.vendorResponse!),
                  ],
                ),
              ),
            ] else if (widget.isVendorPortal) ...[
              const SizedBox(height: 8),
              Align(
                alignment: Alignment.centerRight,
                child: OutlinedButton.icon(
                  onPressed: () => _openReplyDialog(review),
                  icon: const Icon(Icons.reply, size: 16),
                  label: const Text('Reply'),
                ),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class _VendorReplyDialog extends StatefulWidget {
  const _VendorReplyDialog({
    required this.review,
    required this.repository,
  });

  final ReviewModel review;
  final ReviewsSupportRepository repository;

  @override
  State<_VendorReplyDialog> createState() => _VendorReplyDialogState();
}

class _VendorReplyDialogState extends State<_VendorReplyDialog> {
  final _controller = TextEditingController();
  bool _submitting = false;
  String? _error;

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_submitting) return;
    final text = _controller.text.trim();
    if (text.isEmpty) {
      setState(() => _error = 'Please enter a response.');
      return;
    }
    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final result = await widget.repository.submitVendorResponse(
        widget.review.id,
        text,
      );
      if (!mounted) return;
      Navigator.of(context).pop(result);
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _submitting = false;
        _error = err.toString();
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text('Reply to ${widget.review.customerName}'),
      content: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          TextField(
            controller: _controller,
            minLines: 3,
            maxLines: 5,
            maxLength: 2000,
            decoration: const InputDecoration(
              labelText: 'Your response',
              hintText: 'Write a polite public reply...',
              counterText: '',
            ),
          ),
          if (_error != null) ...[
            const SizedBox(height: 8),
            Text(
              _error!,
              style: const TextStyle(color: AppColors.error, fontSize: 12),
            ),
          ],
        ],
      ),
      actions: [
        TextButton(
          onPressed: _submitting ? null : () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _submitting ? null : _submit,
          child: Text(_submitting ? 'Sending...' : 'Send Reply'),
        ),
      ],
    );
  }
}
