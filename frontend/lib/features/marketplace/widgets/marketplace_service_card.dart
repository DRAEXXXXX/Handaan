import 'package:flutter/material.dart';

import '../../../core/theme/app_theme.dart';
import '../../../shared/widgets/liquid_glass.dart';
import '../models/marketplace_models.dart';

/// Reusable Handaan card displaying a sample marketplace service summary.
class MarketplaceServiceCard extends StatelessWidget {
  const MarketplaceServiceCard({
    super.key,
    required this.service,
    required this.onTap,
    this.isShortlisted = false,
    this.onToggleShortlist,
    this.compact = false,
  });

  final MarketplaceService service;
  final VoidCallback onTap;
  final bool isShortlisted;
  final VoidCallback? onToggleShortlist;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    return GlassCard(
      onTap: onTap,
      padding: EdgeInsets.all(compact ? 12 : 14),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          _ServiceImageSlot(
            imageUrl: service.imageUrl,
            categorySlug: service.categorySlug,
            categoryName: service.categoryName,
            aspectRatio: 16 / 9,
            fixedHeight: compact ? 88 : null,
            isShortlisted: isShortlisted,
            onToggleShortlist: onToggleShortlist,
          ),
          const SizedBox(height: 10),
          Row(
            children: [
              Expanded(
                child: Wrap(
                  spacing: 6,
                  runSpacing: 4,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    Container(
                      padding: const EdgeInsets.symmetric(
                        horizontal: 8,
                        vertical: 3,
                      ),
                      decoration: BoxDecoration(
                        color: AppColors.primaryLight,
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: Text(
                        service.categoryName,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(
                          fontSize: 11,
                          fontWeight: FontWeight.w700,
                          color: AppColors.primary,
                        ),
                      ),
                    ),
                    if (service.isSamplePreview)
                      Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 7,
                          vertical: 3,
                        ),
                        decoration: BoxDecoration(
                          color: AppColors.secondaryLight,
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: const Text(
                          'Sample',
                          style: TextStyle(
                            fontSize: 10.5,
                            fontWeight: FontWeight.w600,
                            color: AppColors.secondary,
                          ),
                        ),
                      ),
                  ],
                ),
              ),
              if (service.averageRating > 0) ...[
                const Icon(
                  Icons.star_rounded,
                  size: 14,
                  color: Color(0xFFD97706),
                ),
                const SizedBox(width: 2),
                Text(
                  service.averageRating.toStringAsFixed(1),
                  style: const TextStyle(
                    fontSize: 11.5,
                    fontWeight: FontWeight.w700,
                    color: AppColors.textPrimary,
                  ),
                ),
              ],
            ],
          ),
          const SizedBox(height: 8),
              Text(
                service.name,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: TextStyle(
                  fontSize: compact ? 15 : 16,
                  fontWeight: FontWeight.w700,
                  color: AppColors.textPrimary,
                ),
              ),
              const SizedBox(height: 3),
              Text(
                service.vendorName,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  fontSize: 12.5,
                  fontWeight: FontWeight.w600,
                  color: AppColors.textSecondary,
                ),
              ),
              if (!compact) ...[
                const SizedBox(height: 8),
                Text(
                  service.description,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  style: const TextStyle(
                    fontSize: 13,
                    height: 1.4,
                    color: AppColors.textSecondary,
                  ),
                ),
              ],
              const SizedBox(height: 10),
              Row(
                children: [
                  const Icon(
                    Icons.location_on_outlined,
                    size: 14,
                    color: AppColors.textMuted,
                  ),
                  const SizedBox(width: 4),
                  Expanded(
                    child: Text(
                      service.serviceCoverage,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: const TextStyle(
                        fontSize: 12,
                        color: AppColors.textMuted,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              const Divider(),
              const SizedBox(height: 8),
              Row(
                children: [
                  Expanded(
                    child: RichText(
                      text: TextSpan(
                        children: [
                          TextSpan(
                            text: formatPhp(service.startingPricePhp),
                            style: const TextStyle(
                              fontSize: 15,
                              fontWeight: FontWeight.w800,
                              color: AppColors.primary,
                            ),
                          ),
                          TextSpan(
                            text: ' / ${service.displayUnit}',
                            style: const TextStyle(
                              fontSize: 11.5,
                              color: AppColors.textMuted,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(
                        Icons.star_rounded,
                        size: 16,
                        color: AppColors.warning,
                      ),
                      const SizedBox(width: 3),
                      Text(
                        '${service.averageRating.toStringAsFixed(1)} (${service.reviewCount})',
                        style: const TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                          color: AppColors.textPrimary,
                        ),
                      ),
                    ],
                  ),
                ],
              ),
            ],
          ),
    );
  }
}

/// Reusable Handaan card for suggested SME vendor profiles.
class VendorProfilePreviewCard extends StatelessWidget {
  const VendorProfilePreviewCard({
    super.key,
    required this.vendor,
    required this.onTap,
  });

  final VendorPublicProfile vendor;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    return GlassCard(
      onTap: onTap,
      padding: const EdgeInsets.all(14),
      child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  Container(
                    padding: const EdgeInsets.all(9),
                    decoration: BoxDecoration(
                      color: AppColors.primaryLight,
                      borderRadius: BorderRadius.circular(10),
                    ),
                    child: const Icon(
                      Icons.storefront_outlined,
                      size: 20,
                      color: AppColors.primary,
                    ),
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          vendor.businessName,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            fontSize: 14.5,
                            fontWeight: FontWeight.w700,
                            color: AppColors.textPrimary,
                          ),
                        ),
                        Text(
                          '${vendor.yearsInOperation} yrs • ${vendor.businessEntityType}',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            fontSize: 12,
                            color: AppColors.textMuted,
                          ),
                        ),
                      ],
                    ),
                  ),
                  const Icon(
                    Icons.chevron_right_rounded,
                    color: AppColors.textMuted,
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Text(
                vendor.serviceCoverage,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  fontSize: 12,
                  color: AppColors.textSecondary,
                ),
              ),
              const SizedBox(height: 8),
              Wrap(
                spacing: 6,
                runSpacing: 6,
                children: vendor.categoryNames
                    .map(
                      (c) => Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 8,
                          vertical: 3,
                        ),
                        decoration: BoxDecoration(
                          color: AppColors.primaryLight.withValues(alpha: 0.65),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Text(
                          c,
                          style: const TextStyle(
                            fontSize: 11,
                            fontWeight: FontWeight.w600,
                            color: AppColors.textSecondary,
                          ),
                        ),
                      ),
                    )
                    .toList(),
              ),
            ],
          ),
    );
  }
}

class _ServiceImageSlot extends StatelessWidget {
  const _ServiceImageSlot({
    required this.imageUrl,
    required this.categorySlug,
    required this.categoryName,
    required this.aspectRatio,
    this.fixedHeight,
    required this.isShortlisted,
    this.onToggleShortlist,
  });

  final String? imageUrl;
  final String categorySlug;
  final String categoryName;
  final double aspectRatio;
  final double? fixedHeight;
  final bool isShortlisted;
  final VoidCallback? onToggleShortlist;

  IconData _categoryIcon() {
    final slug = categorySlug.toLowerCase();
    if (slug.contains('catering') || slug.contains('food')) {
      return Icons.restaurant_menu_rounded;
    }
    if (slug.contains('photo') || slug.contains('video')) {
      return Icons.photo_camera_outlined;
    }
    if (slug.contains('venue')) {
      return Icons.location_city_rounded;
    }
    if (slug.contains('music') || slug.contains('ent') || slug.contains('sound')) {
      return Icons.music_note_rounded;
    }
    if (slug.contains('decor') || slug.contains('flor')) {
      return Icons.local_florist_outlined;
    }
    return Icons.celebration_outlined;
  }

  Widget _buildPlaceholder() {
    return Container(
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [
            AppColors.primaryLight,
            AppColors.secondaryLight,
          ],
        ),
      ),
      child: Center(
        child: Icon(
          _categoryIcon(),
          size: 32,
          color: AppColors.primary.withValues(alpha: 0.48),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final hasImage = imageUrl != null && imageUrl!.trim().isNotEmpty;
    final stack = Stack(
          fit: StackFit.expand,
          children: [
            if (hasImage)
              Image.network(
                imageUrl!,
                fit: BoxFit.cover,
                loadingBuilder: (context, child, progress) {
                  if (progress == null) return child;
                  return _buildPlaceholder();
                },
                errorBuilder: (context, error, stackTrace) => _buildPlaceholder(),
              )
            else
              _buildPlaceholder(),
            if (onToggleShortlist != null)
              Positioned(
                top: 8,
                right: 8,
                child: Material(
                  color: AppColors.glassSurfaceStrong,
                  shape: const CircleBorder(),
                  child: InkWell(
                    customBorder: const CircleBorder(),
                    onTap: onToggleShortlist,
                    child: Tooltip(
                      message: isShortlisted
                          ? 'Remove from shortlist'
                          : 'Shortlist service',
                      child: Padding(
                        padding: const EdgeInsets.all(6),
                        child: Icon(
                          isShortlisted
                              ? Icons.bookmark_rounded
                              : Icons.bookmark_border_rounded,
                          size: 18,
                          color: isShortlisted
                              ? AppColors.primary
                              : AppColors.textSecondary,
                        ),
                      ),
                    ),
                  ),
                ),
              ),
          ],
        );
    return ClipRRect(
      borderRadius: BorderRadius.circular(AppDesignTokens.radiusMd),
      child: fixedHeight != null
          ? SizedBox(height: fixedHeight, width: double.infinity, child: stack)
          : AspectRatio(aspectRatio: aspectRatio, child: stack),
    );
  }
}
