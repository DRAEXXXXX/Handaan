import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../../core/services/handaan_api_client.dart';
import '../../../core/state/app_session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/app_role_drawer_builder.dart';
import '../models/admin_model.dart';
import '../services/verification_review_service.dart';
import 'admin_app_bar.dart';

/// Shared access-denied scaffold shown if a non-admin reaches an admin screen.
class AdminUnauthorizedScaffold extends StatelessWidget {
  const AdminUnauthorizedScaffold({
    super.key,
    required this.title,
    required this.activeItemId,
  });

  final String title;
  final String activeItemId;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AdminAppBar(title: title),
      endDrawer: buildRoleNavigationDrawer(
        context,
        activeItemId: activeItemId,
      ),
      body: const Center(
        child: Padding(
          padding: EdgeInsets.all(24),
          child: Text(
            'Administrator privileges are required to view this screen.',
            textAlign: TextAlign.center,
            style: TextStyle(fontSize: 14, color: AppColors.textSecondary),
          ),
        ),
      ),
    );
  }
}

/// Shows a confirmation dialog before an administrative decision without reason.
Future<bool> confirmAdminReviewAction(
  BuildContext context, {
  required String title,
  required String message,
  required String confirmLabel,
}) async {
  final result = await showDialog<bool>(
    context: context,
    builder: (context) => AlertDialog(
      backgroundColor: AppColors.surface,
      title: Text(title),
      content: Text(
        message,
        style: const TextStyle(fontSize: 13.5, color: AppColors.textSecondary),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(false),
          child: const Text('Cancel'),
        ),
        ElevatedButton(
          style: ElevatedButton.styleFrom(minimumSize: const Size(110, 42)),
          onPressed: () => Navigator.of(context).pop(true),
          child: Text(confirmLabel),
        ),
      ],
    ),
  );
  return result == true;
}

String formatAdminDateTime(DateTime dt) {
  final local = dt.toLocal();
  final m = local.month.toString().padLeft(2, '0');
  final d = local.day.toString().padLeft(2, '0');
  final h = local.hour.toString().padLeft(2, '0');
  final min = local.minute.toString().padLeft(2, '0');
  return '${local.year}-$m-$d $h:$min';
}

/// Interactive document preview card for authorized admin review URLs.
/// Supports image preview + pinch-to-zoom dialog, PDF fallback, and URL copy.
class AdminDocumentPreviewCard extends StatelessWidget {
  const AdminDocumentPreviewCard({
    super.key,
    required this.label,
    required this.document,
  });

  final String label;
  final AuthorizedDocumentAccess document;

  bool get _isLikelyPdf {
    final name = document.fileName.toLowerCase();
    final url = (document.accessUrl ?? '').toLowerCase();
    return name.endsWith('.pdf') || url.contains('.pdf') || url.contains('/raw/upload/');
  }

  String _formatBytes(int bytes) {
    if (bytes <= 0) return '';
    if (bytes < 1024) return '$bytes B';
    if (bytes < 1024 * 1024) {
      return '${(bytes / 1024).toStringAsFixed(1)} KB';
    }
    return '${(bytes / (1024 * 1024)).toStringAsFixed(1)} MB';
  }

  void _openFullscreenImage(BuildContext context, String url) {
    showDialog<void>(
      context: context,
      builder: (context) => Dialog(
        backgroundColor: Colors.black,
        insetPadding: const EdgeInsets.all(16),
        child: Stack(
          children: [
            InteractiveViewer(
              minScale: 0.8,
              maxScale: 4.0,
              child: Center(
                child: Image.network(
                  url,
                  fit: BoxFit.contain,
                  loadingBuilder: (context, child, progress) {
                    if (progress == null) return child;
                    return const Center(
                      child: CircularProgressIndicator(color: Colors.white),
                    );
                  },
                  errorBuilder: (_, _, _) => const Center(
                    child: Padding(
                      padding: EdgeInsets.all(24),
                      child: Text(
                        'Unable to render document image.',
                        style: TextStyle(color: Colors.white70),
                      ),
                    ),
                  ),
                ),
              ),
            ),
            Positioned(
              top: 8,
              right: 8,
              child: IconButton(
                style: IconButton.styleFrom(backgroundColor: Colors.black54),
                icon: const Icon(Icons.close, color: Colors.white),
                onPressed: () => Navigator.of(context).pop(),
              ),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final url = document.accessUrl;
    final sizeText = _formatBytes(document.sizeBytes);

    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(10),
        border: Border.all(color: AppColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(
                _isLikelyPdf
                    ? Icons.picture_as_pdf_outlined
                    : Icons.image_outlined,
                size: 18,
                color: AppColors.primary,
              ),
              const SizedBox(width: 8),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      label,
                      style: const TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w700,
                        color: AppColors.textPrimary,
                      ),
                    ),
                    Text(
                      sizeText.isEmpty
                          ? document.fileName
                          : '${document.fileName} ($sizeText)',
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                        fontSize: 11.5,
                        color: AppColors.textMuted,
                      ),
                    ),
                  ],
                ),
              ),
              if (url != null && url.isNotEmpty)
                IconButton(
                  tooltip: 'Copy document URL',
                  icon: const Icon(Icons.copy_rounded, size: 17),
                  onPressed: () async {
                    await Clipboard.setData(ClipboardData(text: url));
                    if (!context.mounted) return;
                    ScaffoldMessenger.of(context).showSnackBar(
                      const SnackBar(content: Text('Document URL copied.')),
                    );
                  },
                ),
            ],
          ),
          if (url != null && url.isNotEmpty && !_isLikelyPdf) ...[
            const SizedBox(height: 8),
            InkWell(
              onTap: () => _openFullscreenImage(context, url),
              borderRadius: BorderRadius.circular(8),
              child: ClipRRect(
                borderRadius: BorderRadius.circular(8),
                child: Stack(
                  children: [
                    SizedBox(
                      width: double.infinity,
                      height: 170,
                      child: Image.network(
                        url,
                        fit: BoxFit.cover,
                        loadingBuilder: (context, child, progress) {
                          if (progress == null) return child;
                          return const Center(
                            child: CircularProgressIndicator(
                              strokeWidth: 2,
                              color: AppColors.primary,
                            ),
                          );
                        },
                        errorBuilder: (_, _, _) => Container(
                          color: AppColors.background,
                          alignment: Alignment.center,
                          child: const Column(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Icon(
                                Icons.broken_image_outlined,
                                color: AppColors.textMuted,
                              ),
                              SizedBox(height: 4),
                              Text(
                                'Preview unavailable (tap copy icon for URL)',
                                style: TextStyle(
                                  fontSize: 11.5,
                                  color: AppColors.textMuted,
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ),
                    Positioned(
                      right: 8,
                      bottom: 8,
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 4,
                        ),
                        decoration: BoxDecoration(
                          color: Colors.black.withValues(alpha: 0.65),
                          borderRadius: BorderRadius.circular(6),
                        ),
                        child: const Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(
                              Icons.zoom_in_rounded,
                              size: 14,
                              color: Colors.white,
                            ),
                            SizedBox(width: 4),
                            Text(
                              'Tap to enlarge',
                              style: TextStyle(
                                color: Colors.white,
                                fontSize: 11,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ] else if (url == null || url.isEmpty) ...[
            const SizedBox(height: 6),
            const Text(
              'Document reference URL unavailable.',
              style: TextStyle(fontSize: 12, color: AppColors.textMuted),
            ),
          ] else ...[
            const SizedBox(height: 6),
            const Text(
              'PDF document ready. Use the copy icon above to open the authorized URL.',
              style: TextStyle(fontSize: 12, color: AppColors.textSecondary),
            ),
          ],
        ],
      ),
    );
  }
}

/// Checks whether a status is still open for review actions.
bool isReviewableStatus(String status) {
  final normalized = status.trim().toLowerCase();
  return normalized != 'approved' && normalized != 'rejected';
}

/// Friendly error formatting for FastAPI and Cloud Functions errors.
String formatAdminActionError(Object error) {
  if (error is HandaanApiException) {
    return error.message;
  }
  final raw = error.toString();
  if (raw.contains('permission-denied')) {
    return 'You do not have permission to perform this review action.';
  }
  if (raw.contains('unauthenticated')) {
    return 'Your administrative session expired. Please sign in again.';
  }
  return 'Unable to complete the administrative request. Please try again.';
}

/// Helper verifying admin override or current session admin access.
bool hasActiveAdminAccess(AdminAccount? admin, bool isSessionAdmin) {
  return (admin?.isActive ?? false) || isSessionAdmin;
}

/// Strict System Admin check excluding Super Admins (Decision 5).
bool hasActiveSystemAdminAccess(
  AdminAccount? admin,
  bool isSessionAdmin,
) {
  if (admin != null) {
    return admin.isActive && !admin.isSuperAdmin;
  }
  return isSessionAdmin && !AppSession.instance.isSuperAdmin;
}
