import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';

import '../../core/theme/app_theme.dart';

/// Metadata and raw bytes for a locally picked file ready for Storage upload.
class PickedFileItem {
  const PickedFileItem({
    required this.name,
    required this.sizeBytes,
    required this.bytes,
  });

  final String name;
  final int sizeBytes;
  final Uint8List bytes;

  String get formattedSize {
    if (sizeBytes < 1024) return '$sizeBytes B';
    if (sizeBytes < 1024 * 1024) {
      return '${(sizeBytes / 1024).toStringAsFixed(1)} KB';
    }
    return '${(sizeBytes / (1024 * 1024)).toStringAsFixed(1)} MB';
  }
}

/// Dashed-border container using `file_picker` to select local files
/// and retain their bytes for Cloudinary upload.
class FileUploadBox extends StatelessWidget {
  const FileUploadBox({
    super.key,
    required this.label,
    required this.files,
    required this.onFilesChanged,
    this.allowMultiple = true,
    this.allowedExtensions,
    this.maxFileSizeBytes = 10 * 1024 * 1024,
    this.helperText = 'Tap to browse local files (PDF, JPG, PNG)',
    this.errorText,
  });

  final String label;
  final List<PickedFileItem> files;
  final ValueChanged<List<PickedFileItem>> onFilesChanged;
  final bool allowMultiple;
  final List<String>? allowedExtensions;
  final int maxFileSizeBytes;
  final String helperText;
  final String? errorText;

  String _formatLimit(int bytes) =>
      '${(bytes / (1024 * 1024)).toStringAsFixed(0)} MB';

  Future<void> _pickFiles(BuildContext context) async {
    try {
      if (allowMultiple) {
        final result = await FilePicker.pickFiles(
          type: allowedExtensions != null ? FileType.custom : FileType.any,
          allowedExtensions: allowedExtensions,
        );
        if (result.isEmpty) return;

        final picked = <PickedFileItem>[];
        for (final f in result) {
          final bytes = await f.xFile.readAsBytes();
          if (bytes.length > maxFileSizeBytes) {
            if (context.mounted) {
              ScaffoldMessenger.of(context).showSnackBar(
                SnackBar(
                  content: Text(
                    '${f.name} exceeds the ${_formatLimit(maxFileSizeBytes)} size limit.',
                  ),
                ),
              );
            }
            continue;
          }
          picked.add(
            PickedFileItem(
              name: f.name,
              sizeBytes: bytes.length,
              bytes: bytes,
            ),
          );
        }
        if (picked.isNotEmpty) {
          onFilesChanged([...files, ...picked]);
        }
      } else {
        final picked = await FilePicker.pickFile(
          type: allowedExtensions != null ? FileType.custom : FileType.any,
          allowedExtensions: allowedExtensions,
        );
        if (picked == null) return;

        final bytes = await picked.xFile.readAsBytes();
        if (bytes.length > maxFileSizeBytes) {
          if (context.mounted) {
            ScaffoldMessenger.of(context).showSnackBar(
              SnackBar(
                content: Text(
                  '${picked.name} exceeds the ${_formatLimit(maxFileSizeBytes)} size limit.',
                ),
              ),
            );
          }
          return;
        }
        onFilesChanged([
          PickedFileItem(
            name: picked.name,
            sizeBytes: bytes.length,
            bytes: bytes,
          ),
        ]);
      }
    } catch (e) {
      if (context.mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Unable to pick file: $e')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: const TextStyle(
            fontSize: 13,
            fontWeight: FontWeight.w600,
            color: AppColors.textPrimary,
          ),
        ),
        const SizedBox(height: 6),
        InkWell(
          onTap: () => _pickFiles(context),
          borderRadius: BorderRadius.circular(12),
          child: CustomPaint(
            painter: _DashedBorderPainter(
              color: errorText != null ? AppColors.error : AppColors.border,
              radius: 12,
            ),
            child: Container(
              width: double.infinity,
              padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 20),
              decoration: BoxDecoration(
                color: AppColors.surface,
                borderRadius: BorderRadius.circular(12),
              ),
              child: Column(
                children: [
                  Container(
                    padding: const EdgeInsets.all(10),
                    decoration: const BoxDecoration(
                      color: AppColors.primaryLight,
                      shape: BoxShape.circle,
                    ),
                    child: const Icon(
                      Icons.upload_file_outlined,
                      color: AppColors.primary,
                      size: 24,
                    ),
                  ),
                  const SizedBox(height: 10),
                  Text(
                    files.isEmpty
                        ? 'Select File${allowMultiple ? "s" : ""}'
                        : (allowMultiple ? 'Add More Files' : 'Replace File'),
                    style: const TextStyle(
                      fontSize: 14,
                      fontWeight: FontWeight.w600,
                      color: AppColors.primary,
                    ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    helperText,
                    textAlign: TextAlign.center,
                    style: const TextStyle(
                      fontSize: 12,
                      color: AppColors.textMuted,
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
        if (errorText != null)
          Padding(
            padding: const EdgeInsets.only(top: 6, left: 4),
            child: Text(
              errorText!,
              style: const TextStyle(fontSize: 12, color: AppColors.error),
            ),
          ),
        if (files.isNotEmpty) ...[
          const SizedBox(height: 10),
          ...files.asMap().entries.map((entry) {
            final idx = entry.key;
            final file = entry.value;
            return Container(
              margin: const EdgeInsets.only(bottom: 6),
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
              decoration: BoxDecoration(
                color: AppColors.surface,
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: AppColors.border),
              ),
              child: Row(
                children: [
                  const Icon(
                    Icons.insert_drive_file_outlined,
                    size: 18,
                    color: AppColors.primary,
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          file.name,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            fontSize: 13,
                            fontWeight: FontWeight.w600,
                            color: AppColors.textPrimary,
                          ),
                        ),
                        Text(
                          file.formattedSize,
                          style: const TextStyle(
                            fontSize: 11.5,
                            color: AppColors.textMuted,
                          ),
                        ),
                      ],
                    ),
                  ),
                  IconButton(
                    icon: const Icon(Icons.close, size: 18),
                    color: AppColors.textMuted,
                    tooltip: 'Remove file',
                    onPressed: () {
                      final updated = List<PickedFileItem>.from(files)
                        ..removeAt(idx);
                      onFilesChanged(updated);
                    },
                  ),
                ],
              ),
            );
          }),
        ],
      ],
    );
  }
}

class _DashedBorderPainter extends CustomPainter {
  _DashedBorderPainter({required this.color, required this.radius});

  final Color color;
  final double radius;

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..strokeWidth = 1.5
      ..style = PaintingStyle.stroke;

    final rrect = RRect.fromRectAndRadius(
      Offset.zero & size,
      Radius.circular(radius),
    );
    final path = Path()..addRRect(rrect);

    const dashWidth = 6.0;
    const dashSpace = 4.0;
    for (final metric in path.computeMetrics()) {
      double distance = 0.0;
      while (distance < metric.length) {
        final next = (distance + dashWidth).clamp(0.0, metric.length);
        canvas.drawPath(metric.extractPath(distance, next), paint);
        distance += dashWidth + dashSpace;
      }
    }
  }

  @override
  bool shouldRepaint(covariant _DashedBorderPainter oldDelegate) {
    return oldDelegate.color != color || oldDelegate.radius != radius;
  }
}
