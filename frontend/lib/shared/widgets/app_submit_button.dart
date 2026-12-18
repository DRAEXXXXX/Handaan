import 'dart:async';

import 'package:flutter/material.dart';

import '../../core/theme/app_theme.dart';

/// Tactile full-width submit button with raised surface, subtle top highlight,
/// press compression, hover elevation, and layout-stable async loading state.
class AppSubmitButton extends StatefulWidget {
  const AppSubmitButton({
    super.key,
    required this.label,
    required this.onPressed,
    this.backgroundColor = AppColors.primary,
    this.isLoading = false,
    this.enabled = true,
  });

  final String label;
  final FutureOr<void> Function()? onPressed;
  final Color backgroundColor;
  final bool isLoading;
  final bool enabled;

  @override
  State<AppSubmitButton> createState() => _AppSubmitButtonState();
}

class _AppSubmitButtonState extends State<AppSubmitButton> {
  bool _internalLoading = false;
  bool _hovered = false;
  bool _pressed = false;

  Future<void> _handleTap() async {
    if (_internalLoading || widget.isLoading || !widget.enabled) return;
    final callback = widget.onPressed;
    if (callback == null) return;

    setState(() => _internalLoading = true);
    try {
      await callback();
    } finally {
      if (mounted) {
        setState(() => _internalLoading = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final busy = widget.isLoading || _internalLoading;
    final canTap = widget.enabled && widget.onPressed != null && !busy;
    final bg = canTap
        ? widget.backgroundColor
        : widget.backgroundColor.withValues(alpha: 0.45);
    final lighterTop = Color.lerp(bg, Colors.white, 0.14) ?? bg;
    final radius = BorderRadius.circular(AppDesignTokens.radiusMd);

    final shadows = !canTap
        ? const <BoxShadow>[]
        : (_pressed
            ? AppDesignTokens.buttonPressedShadows(widget.backgroundColor)
            : AppDesignTokens.buttonShadows(widget.backgroundColor));

    return MouseRegion(
      onEnter: (_) => setState(() => _hovered = true),
      onExit: (_) => setState(() => _hovered = false),
      child: AnimatedScale(
        scale: _pressed && canTap ? 0.975 : (_hovered && canTap ? 1.005 : 1.0),
        duration: const Duration(milliseconds: 100),
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 130),
          height: AppDesignTokens.buttonHeight,
          width: double.infinity,
          decoration: BoxDecoration(
            borderRadius: radius,
            gradient: LinearGradient(
              begin: Alignment.topCenter,
              end: Alignment.bottomCenter,
              colors: [lighterTop, bg],
            ),
            boxShadow: shadows,
          ),
          child: Material(
            type: MaterialType.transparency,
            child: InkWell(
              borderRadius: radius,
              onTap: canTap ? _handleTap : null,
              onHighlightChanged: (v) {
                if (mounted) setState(() => _pressed = v);
              },
              child: Center(
                child: busy
                    ? const SizedBox(
                        height: 20,
                        width: 20,
                        child: CircularProgressIndicator(
                          strokeWidth: 2.2,
                          valueColor: AlwaysStoppedAnimation<Color>(
                            Colors.white,
                          ),
                        ),
                      )
                    : Text(
                        widget.label,
                        style: const TextStyle(
                          fontFamily: AppDesignTokens.primaryFont,
                          fontFamilyFallback: AppDesignTokens.fontFallback,
                          fontSize: 14.5,
                          fontWeight: FontWeight.w700,
                          color: Colors.white,
                          letterSpacing: -0.1,
                        ),
                      ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
