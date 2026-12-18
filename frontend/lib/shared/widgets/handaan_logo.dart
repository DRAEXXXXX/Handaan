import 'package:flutter/material.dart';

/// Official Handaan brand emblem widget using `assets/handaan_icon.png`.
///
/// Renders the emblem with `BoxFit.contain` to preserve proportions.
/// Set [onDarkSurface] to `true` when placing on dark forest-green headers
/// (such as navigation drawers or sidebars) to preserve emblem contrast.
class HandaanLogo extends StatelessWidget {
  const HandaanLogo({
    super.key,
    this.size = 32,
    this.onDarkSurface = false,
  });

  static const String assetPath = 'assets/handaan_icon.png';
  static const Color _ivorySurface = Color(0xFFF8F5ED);

  final double size;
  final bool onDarkSurface;

  @override
  Widget build(BuildContext context) {
    final image = Image.asset(
      assetPath,
      width: onDarkSurface ? null : size,
      height: onDarkSurface ? null : size,
      fit: BoxFit.contain,
      filterQuality: FilterQuality.medium,
      semanticLabel: 'Handaan logo',
    );

    if (!onDarkSurface) {
      return SizedBox(
        width: size,
        height: size,
        child: Center(child: image),
      );
    }

    return Container(
      width: size,
      height: size,
      padding: EdgeInsets.all(size * 0.1),
      decoration: BoxDecoration(
        color: _ivorySurface,
        borderRadius: BorderRadius.circular(size * 0.28),
      ),
      child: Center(child: image),
    );
  }
}
