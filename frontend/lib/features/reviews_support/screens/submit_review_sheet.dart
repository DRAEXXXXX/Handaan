import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../models/reviews_support_models.dart';
import '../services/reviews_support_repository.dart';

Future<ReviewModel?> showSubmitReviewDialog(
  BuildContext context, {
  required String bookingId,
  required String bookingReference,
  ReviewsSupportRepository? repository,
}) {
  return showDialog<ReviewModel>(
    context: context,
    barrierDismissible: false,
    builder: (_) => _SubmitReviewDialog(
      bookingId: bookingId,
      bookingReference: bookingReference,
      repository: repository ?? LiveReviewsSupportRepository(),
    ),
  );
}

class _SubmitReviewDialog extends StatefulWidget {
  const _SubmitReviewDialog({
    required this.bookingId,
    required this.bookingReference,
    required this.repository,
  });

  final String bookingId;
  final String bookingReference;
  final ReviewsSupportRepository repository;

  @override
  State<_SubmitReviewDialog> createState() => _SubmitReviewDialogState();
}

class _SubmitReviewDialogState extends State<_SubmitReviewDialog> {
  final _titleController = TextEditingController();
  final _commentController = TextEditingController();
  int _ratingScore = 5;
  bool _isSubmitting = false;
  String? _error;

  @override
  void dispose() {
    _titleController.dispose();
    _commentController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_isSubmitting) return;
    final comment = _commentController.text.trim();
    if (comment.isEmpty) {
      setState(() {
        _error = 'Please write a short review comment.';
      });
      return;
    }

    setState(() {
      _isSubmitting = true;
      _error = null;
    });

    try {
      final created = await widget.repository.submitBookingReview(
        widget.bookingId,
        ratingScore: _ratingScore,
        title: _titleController.text.trim(),
        comment: comment,
      );
      if (!mounted) return;
      Navigator.of(context).pop(created);
    } catch (err) {
      if (!mounted) return;
      setState(() {
        _isSubmitting = false;
        _error = err.toString();
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return AlertDialog(
      title: Text('Review ${widget.bookingReference}'),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Rating',
              style: TextStyle(fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: 6),
            Row(
              mainAxisSize: MainAxisSize.min,
              children: List.generate(5, (index) {
                final star = index + 1;
                final filled = star <= _ratingScore;
                return IconButton(
                  tooltip: '$star stars',
                  icon: Icon(
                    filled ? Icons.star : Icons.star_border,
                    color: filled ? Colors.amber : AppColors.textMuted,
                  ),
                  onPressed: _isSubmitting
                      ? null
                      : () => setState(() => _ratingScore = star),
                );
              }),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: _titleController,
              maxLength: 200,
              decoration: const InputDecoration(
                labelText: 'Title (optional)',
                counterText: '',
              ),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: _commentController,
              minLines: 3,
              maxLines: 5,
              maxLength: 2000,
              decoration: const InputDecoration(
                labelText: 'Your experience',
                hintText: 'Share how the service went...',
                counterText: '',
              ),
            ),
            if (_error != null) ...[
              const SizedBox(height: 10),
              Text(
                _error!,
                style: const TextStyle(color: AppColors.error, fontSize: 12),
              ),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: _isSubmitting ? null : () => Navigator.of(context).pop(),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          onPressed: _isSubmitting ? null : _submit,
          child: Text(_isSubmitting ? 'Submitting...' : 'Submit Review'),
        ),
      ],
    );
  }
}
