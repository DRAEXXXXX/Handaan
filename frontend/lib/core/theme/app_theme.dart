import 'package:flutter/material.dart';

/// Handaan brand palette + Liquid Glass surface tokens.
class AppColors {
  AppColors._();

  // Neutral Foundation (Rice White)
  static const Color background = Color(0xFFF6F5F0);
  static const Color ambientTop = Color(0xFFEFF6F2);
  static const Color ambientBottom = Color(0xFFF8F3EA);
  static const Color surface = Color(0xFFFFFFFF);
  static const Color surfaceElevated = Color(0xFFFCFCFA);
  static const Color border = Color(0xFFE3DED5);
  static const Color textPrimary = Color(0xFF18201A);
  static const Color textSecondary = Color(0xFF4A554D);
  static const Color textMuted = Color(0xFF6B756D);

  // Liquid Glass Surfaces & Highlights
  static const Color glassSurface = Color(0xD9FFFFFF);
  static const Color glassSurfaceStrong = Color(0xF2FFFFFF);
  static const Color glassSurfaceSubtle = Color(0xB3FFFFFF);
  static const Color glassTintPrimary = Color(0x161E4D3B);
  static const Color glassTintAccent = Color(0x1640916C);
  static const Color glassHighlight = Color(0xCCFFFFFF);
  static const Color glassOutline = Color(0x1A1C241E);
  static const Color glassShadow = Color(0x181C241E);

  // Primary (Forest Green)
  static const Color primary = Color(0xFF1E4D3B);
  static const Color primaryLight = Color(0xFFE8F2ED);

  // Secondary (Wood Brown)
  static const Color secondary = Color(0xFF7C4D2B);
  static const Color secondaryLight = Color(0xFFF6EFE9);

  // Accent (Banana-Leaf Green)
  static const Color accent = Color(0xFF40916C);
  static const Color accentLight = Color(0xFFECF7F1);

  // Semantic
  static const Color error = Color(0xFFC62828);
  static const Color errorLight = Color(0xFFFDECEC);
  static const Color success = Color(0xFF2D6A4F);
  static const Color successLight = Color(0xFFEAF5EF);
  static const Color warning = Color(0xFFB45309);
  static const Color warningLight = Color(0xFFFEF3C7);
}

/// Standardized spacing, radii, shadows, typography, and responsive breakpoints.
class AppDesignTokens {
  AppDesignTokens._();

  // Typography (Plus Jakarta Sans = Primary Headings/Titles/Buttons/Nav; Inter = Body/Metadata)
  static const String primaryFont = 'Plus Jakarta Sans';
  static const String secondaryFont = 'Inter';
  static const List<String> fontFallback = <String>[
    'Plus Jakarta Sans',
    'Inter',
    'Segoe UI',
    'Roboto',
    'sans-serif',
  ];

  // Radii
  static const double radiusSm = 12;
  static const double radiusMd = 16;
  static const double radiusLg = 20;
  static const double radiusXl = 24;
  static const double radiusPill = 999;

  // Spacing
  static const double spaceXs = 4;
  static const double spaceSm = 8;
  static const double spaceMd = 12;
  static const double spaceLg = 16;
  static const double spaceXl = 24;

  // Control Dimensions
  static const double buttonHeight = 48;
  static const double inputHeight = 48;
  static const double iconSm = 16;
  static const double iconMd = 20;
  static const double iconLg = 24;
  static const double modalMaxWidth = 540;
  static const double sidebarWidth = 264;

  // Layered Shadow Tokens
  static const List<BoxShadow> cardShadows = [
    BoxShadow(
      color: Color(0x1218201A),
      blurRadius: 20,
      spreadRadius: -2,
      offset: Offset(0, 8),
    ),
    BoxShadow(
      color: Color(0x0A18201A),
      blurRadius: 6,
      offset: Offset(0, 2),
    ),
  ];

  static const List<BoxShadow> cardHoverShadows = [
    BoxShadow(
      color: Color(0x1A18201A),
      blurRadius: 26,
      spreadRadius: -2,
      offset: Offset(0, 12),
    ),
    BoxShadow(
      color: Color(0x0D18201A),
      blurRadius: 8,
      offset: Offset(0, 3),
    ),
  ];

  static const List<BoxShadow> floatingShadows = [
    BoxShadow(
      color: Color(0x1C18201A),
      blurRadius: 28,
      spreadRadius: -4,
      offset: Offset(0, 12),
    ),
    BoxShadow(
      color: Color(0x0D18201A),
      blurRadius: 8,
      offset: Offset(0, 3),
    ),
  ];

  static const List<BoxShadow> subtleShadows = [
    BoxShadow(
      color: Color(0x0F18201A),
      blurRadius: 12,
      offset: Offset(0, 4),
    ),
  ];

  static List<BoxShadow> buttonShadows(Color baseColor) => [
    BoxShadow(
      color: baseColor.withValues(alpha: 0.30),
      blurRadius: 14,
      spreadRadius: -2,
      offset: const Offset(0, 6),
    ),
    const BoxShadow(
      color: Color(0x1218201A),
      blurRadius: 4,
      offset: Offset(0, 2),
    ),
  ];

  static List<BoxShadow> buttonPressedShadows(Color baseColor) => [
    BoxShadow(
      color: baseColor.withValues(alpha: 0.22),
      blurRadius: 6,
      offset: const Offset(0, 2),
    ),
  ];

  // Responsive Breakpoints
  static const double mobileBreakpoint = 600;
  static const double tabletBreakpoint = 1024;

  static bool isMobile(BuildContext context) =>
      MediaQuery.sizeOf(context).width < mobileBreakpoint;

  static bool isTablet(BuildContext context) {
    final w = MediaQuery.sizeOf(context).width;
    return w >= mobileBreakpoint && w < tabletBreakpoint;
  }

  static bool isDesktop(BuildContext context) =>
      MediaQuery.sizeOf(context).width >= tabletBreakpoint;

  static int gridColumns(BuildContext context, {int maxDesktop = 3}) {
    final w = MediaQuery.sizeOf(context).width;
    if (w >= tabletBreakpoint) return maxDesktop;
    if (w >= mobileBreakpoint) return 2;
    return 1;
  }
}

/// Global Material 3 Tactile & Liquid Glass theme for Handaan.
class AppTheme {
  AppTheme._();

  static TextStyle headingStyle({
    double fontSize = 18,
    FontWeight fontWeight = FontWeight.w700,
    Color color = AppColors.textPrimary,
    double letterSpacing = -0.3,
  }) {
    return TextStyle(
      fontFamily: AppDesignTokens.primaryFont,
      fontFamilyFallback: AppDesignTokens.fontFallback,
      fontSize: fontSize,
      fontWeight: fontWeight,
      letterSpacing: letterSpacing,
      color: color,
    );
  }

  static ThemeData get lightTheme {
    const controlRadius = BorderRadius.all(
      Radius.circular(AppDesignTokens.radiusMd),
    );
    const cardRadius = BorderRadius.all(
      Radius.circular(AppDesignTokens.radiusLg),
    );
    const modalRadius = BorderRadius.all(
      Radius.circular(AppDesignTokens.radiusXl),
    );

    const textTheme = TextTheme(
      displaySmall: TextStyle(
        fontFamily: AppDesignTokens.primaryFont,
        fontFamilyFallback: AppDesignTokens.fontFallback,
        fontSize: 24,
        fontWeight: FontWeight.w700,
        letterSpacing: -0.5,
        height: 1.2,
        color: AppColors.textPrimary,
      ),
      headlineMedium: TextStyle(
        fontFamily: AppDesignTokens.primaryFont,
        fontFamilyFallback: AppDesignTokens.fontFallback,
        fontSize: 20,
        fontWeight: FontWeight.w700,
        letterSpacing: -0.35,
        height: 1.25,
        color: AppColors.textPrimary,
      ),
      titleLarge: TextStyle(
        fontFamily: AppDesignTokens.primaryFont,
        fontFamilyFallback: AppDesignTokens.fontFallback,
        fontSize: 17,
        fontWeight: FontWeight.w700,
        letterSpacing: -0.2,
        height: 1.3,
        color: AppColors.textPrimary,
      ),
      titleMedium: TextStyle(
        fontFamily: AppDesignTokens.primaryFont,
        fontFamilyFallback: AppDesignTokens.fontFallback,
        fontSize: 15,
        fontWeight: FontWeight.w600,
        letterSpacing: -0.1,
        height: 1.35,
        color: AppColors.textPrimary,
      ),
      titleSmall: TextStyle(
        fontFamily: AppDesignTokens.primaryFont,
        fontFamilyFallback: AppDesignTokens.fontFallback,
        fontSize: 13.5,
        fontWeight: FontWeight.w600,
        height: 1.35,
        color: AppColors.textPrimary,
      ),
      bodyLarge: TextStyle(
        fontFamily: AppDesignTokens.secondaryFont,
        fontFamilyFallback: AppDesignTokens.fontFallback,
        fontSize: 14.5,
        fontWeight: FontWeight.w400,
        height: 1.45,
        color: AppColors.textPrimary,
      ),
      bodyMedium: TextStyle(
        fontFamily: AppDesignTokens.secondaryFont,
        fontFamilyFallback: AppDesignTokens.fontFallback,
        fontSize: 13.5,
        fontWeight: FontWeight.w400,
        height: 1.45,
        color: AppColors.textSecondary,
      ),
      bodySmall: TextStyle(
        fontFamily: AppDesignTokens.secondaryFont,
        fontFamilyFallback: AppDesignTokens.fontFallback,
        fontSize: 12,
        fontWeight: FontWeight.w400,
        height: 1.35,
        color: AppColors.textMuted,
      ),
      labelLarge: TextStyle(
        fontFamily: AppDesignTokens.primaryFont,
        fontFamilyFallback: AppDesignTokens.fontFallback,
        fontSize: 14,
        fontWeight: FontWeight.w700,
        color: AppColors.textPrimary,
      ),
      labelMedium: TextStyle(
        fontFamily: AppDesignTokens.secondaryFont,
        fontFamilyFallback: AppDesignTokens.fontFallback,
        fontSize: 12,
        fontWeight: FontWeight.w600,
        color: AppColors.textSecondary,
      ),
    );

    final primaryButtonElevation = WidgetStateProperty.resolveWith<double>((states) {
      if (states.contains(WidgetState.disabled)) return 0;
      if (states.contains(WidgetState.pressed)) return 1;
      if (states.contains(WidgetState.hovered)) return 5;
      return 3;
    });

    final secondaryButtonElevation = WidgetStateProperty.resolveWith<double>((states) {
      if (states.contains(WidgetState.disabled)) return 0;
      if (states.contains(WidgetState.pressed)) return 0.5;
      if (states.contains(WidgetState.hovered)) return 3.5;
      return 2;
    });

    return ThemeData(
      useMaterial3: true,
      fontFamily: AppDesignTokens.secondaryFont,
      fontFamilyFallback: AppDesignTokens.fontFallback,
      textTheme: textTheme,
      scaffoldBackgroundColor: AppColors.background,
      colorScheme: const ColorScheme.light(
        primary: AppColors.primary,
        secondary: AppColors.secondary,
        tertiary: AppColors.accent,
        surface: AppColors.surface,
        error: AppColors.error,
        onPrimary: Colors.white,
        onSecondary: Colors.white,
        onSurface: AppColors.textPrimary,
        outline: AppColors.border,
      ),
      appBarTheme: const AppBarTheme(
        backgroundColor: AppColors.glassSurfaceStrong,
        foregroundColor: AppColors.textPrimary,
        elevation: 1,
        scrolledUnderElevation: 2,
        shadowColor: AppColors.glassShadow,
        centerTitle: false,
        surfaceTintColor: Colors.transparent,
        titleTextStyle: TextStyle(
          fontFamily: AppDesignTokens.primaryFont,
          fontFamilyFallback: AppDesignTokens.fontFallback,
          color: AppColors.textPrimary,
          fontSize: 17.5,
          fontWeight: FontWeight.w700,
          letterSpacing: -0.3,
        ),
      ),
      cardTheme: const CardThemeData(
        color: AppColors.glassSurfaceStrong,
        elevation: 3,
        shadowColor: AppColors.glassShadow,
        margin: EdgeInsets.zero,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(borderRadius: cardRadius),
      ),
      dialogTheme: const DialogThemeData(
        backgroundColor: AppColors.glassSurfaceStrong,
        surfaceTintColor: Colors.transparent,
        elevation: 10,
        shadowColor: AppColors.glassShadow,
        shape: RoundedRectangleBorder(borderRadius: modalRadius),
      ),
      bottomSheetTheme: const BottomSheetThemeData(
        backgroundColor: AppColors.glassSurfaceStrong,
        surfaceTintColor: Colors.transparent,
        elevation: 10,
        shadowColor: AppColors.glassShadow,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(
            top: Radius.circular(AppDesignTokens.radiusXl),
          ),
        ),
      ),
      popupMenuTheme: const PopupMenuThemeData(
        color: AppColors.glassSurfaceStrong,
        surfaceTintColor: Colors.transparent,
        elevation: 8,
        shadowColor: AppColors.glassShadow,
        shape: RoundedRectangleBorder(borderRadius: controlRadius),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: AppColors.surface,
        selectedColor: AppColors.primaryLight,
        side: BorderSide.none,
        elevation: 1.5,
        pressElevation: 0.5,
        shadowColor: AppColors.glassShadow,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppDesignTokens.radiusPill),
        ),
        labelStyle: const TextStyle(
          fontFamily: AppDesignTokens.secondaryFont,
          fontSize: 12.5,
          fontWeight: FontWeight.w600,
          color: AppColors.textPrimary,
        ),
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: AppColors.textPrimary.withValues(alpha: 0.94),
        elevation: 6,
        shape: RoundedRectangleBorder(borderRadius: controlRadius),
        contentTextStyle: const TextStyle(
          fontFamily: AppDesignTokens.secondaryFont,
          fontFamilyFallback: AppDesignTokens.fontFallback,
          fontSize: 13.5,
          color: Colors.white,
        ),
      ),
      inputDecorationTheme: const InputDecorationTheme(
        filled: true,
        fillColor: AppColors.surface,
        contentPadding: EdgeInsets.symmetric(horizontal: 14, vertical: 13),
        hintStyle: TextStyle(
          fontFamily: AppDesignTokens.secondaryFont,
          color: AppColors.textMuted,
          fontSize: 13.5,
        ),
        labelStyle: TextStyle(
          fontFamily: AppDesignTokens.secondaryFont,
          color: AppColors.textSecondary,
          fontSize: 13.5,
        ),
        border: OutlineInputBorder(
          borderRadius: controlRadius,
          borderSide: BorderSide.none,
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: controlRadius,
          borderSide: BorderSide.none,
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: controlRadius,
          borderSide: BorderSide(color: AppColors.primary, width: 1.5),
        ),
        errorBorder: OutlineInputBorder(
          borderRadius: controlRadius,
          borderSide: BorderSide(color: AppColors.error, width: 1.2),
        ),
        focusedErrorBorder: OutlineInputBorder(
          borderRadius: controlRadius,
          borderSide: BorderSide(color: AppColors.error, width: 1.6),
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ButtonStyle(
          backgroundColor: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.disabled)) {
              return AppColors.primary.withValues(alpha: 0.42);
            }
            return AppColors.primary;
          }),
          foregroundColor: WidgetStateProperty.all(Colors.white),
          shadowColor: WidgetStateProperty.all(
            AppColors.primary.withValues(alpha: 0.38),
          ),
          elevation: primaryButtonElevation,
          minimumSize: WidgetStateProperty.all(
            const Size(double.infinity, AppDesignTokens.buttonHeight),
          ),
          padding: WidgetStateProperty.all(
            const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
          ),
          shape: WidgetStateProperty.all(
            const RoundedRectangleBorder(borderRadius: controlRadius),
          ),
          textStyle: WidgetStateProperty.all(
            const TextStyle(
              fontFamily: AppDesignTokens.primaryFont,
              fontFamilyFallback: AppDesignTokens.fontFallback,
              fontSize: 14.5,
              fontWeight: FontWeight.w700,
              letterSpacing: -0.1,
            ),
          ),
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: ButtonStyle(
          backgroundColor: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.disabled)) {
              return AppColors.primary.withValues(alpha: 0.42);
            }
            return AppColors.primary;
          }),
          foregroundColor: WidgetStateProperty.all(Colors.white),
          shadowColor: WidgetStateProperty.all(
            AppColors.primary.withValues(alpha: 0.34),
          ),
          elevation: primaryButtonElevation,
          minimumSize: WidgetStateProperty.all(const Size(0, 44)),
          padding: WidgetStateProperty.all(
            const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
          ),
          shape: WidgetStateProperty.all(
            const RoundedRectangleBorder(borderRadius: controlRadius),
          ),
          textStyle: WidgetStateProperty.all(
            const TextStyle(
              fontFamily: AppDesignTokens.primaryFont,
              fontFamilyFallback: AppDesignTokens.fontFallback,
              fontSize: 13.5,
              fontWeight: FontWeight.w700,
            ),
          ),
        ),
      ),
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: ButtonStyle(
          backgroundColor: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.disabled)) {
              return AppColors.surface.withValues(alpha: 0.55);
            }
            return AppColors.surface;
          }),
          foregroundColor: WidgetStateProperty.resolveWith((states) {
            if (states.contains(WidgetState.disabled)) {
              return AppColors.textMuted;
            }
            return AppColors.primary;
          }),
          shadowColor: WidgetStateProperty.all(AppColors.glassShadow),
          elevation: secondaryButtonElevation,
          side: WidgetStateProperty.all(BorderSide.none),
          minimumSize: WidgetStateProperty.all(const Size(0, 44)),
          padding: WidgetStateProperty.all(
            const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
          ),
          shape: WidgetStateProperty.all(
            const RoundedRectangleBorder(borderRadius: controlRadius),
          ),
          textStyle: WidgetStateProperty.all(
            const TextStyle(
              fontFamily: AppDesignTokens.primaryFont,
              fontFamilyFallback: AppDesignTokens.fontFallback,
              fontSize: 13.5,
              fontWeight: FontWeight.w600,
            ),
          ),
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: AppColors.primary,
          backgroundColor: AppColors.primaryLight.withValues(alpha: 0.55),
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
          shape: const RoundedRectangleBorder(borderRadius: controlRadius),
          textStyle: const TextStyle(
            fontFamily: AppDesignTokens.primaryFont,
            fontFamilyFallback: AppDesignTokens.fontFallback,
            fontSize: 13.5,
            fontWeight: FontWeight.w700,
          ),
        ),
      ),
      floatingActionButtonTheme: const FloatingActionButtonThemeData(
        backgroundColor: AppColors.primary,
        foregroundColor: Colors.white,
        elevation: 4,
        highlightElevation: 2,
        shape: RoundedRectangleBorder(borderRadius: controlRadius),
      ),
      navigationBarTheme: NavigationBarThemeData(
        height: 64,
        backgroundColor: Colors.transparent,
        surfaceTintColor: Colors.transparent,
        indicatorColor: AppColors.primaryLight,
        labelTextStyle: WidgetStateProperty.resolveWith((states) {
          final selected = states.contains(WidgetState.selected);
          return TextStyle(
            fontFamily: AppDesignTokens.primaryFont,
            fontFamilyFallback: AppDesignTokens.fontFallback,
            fontSize: 11.5,
            fontWeight: selected ? FontWeight.w700 : FontWeight.w600,
            color: selected ? AppColors.primary : AppColors.textSecondary,
          );
        }),
      ),
      tabBarTheme: const TabBarThemeData(
        labelColor: AppColors.primary,
        unselectedLabelColor: AppColors.textSecondary,
        indicatorColor: AppColors.primary,
        labelStyle: TextStyle(
          fontFamily: AppDesignTokens.primaryFont,
          fontSize: 13.5,
          fontWeight: FontWeight.w700,
        ),
        unselectedLabelStyle: TextStyle(
          fontFamily: AppDesignTokens.primaryFont,
          fontSize: 13.5,
          fontWeight: FontWeight.w500,
        ),
      ),
      dividerTheme: DividerThemeData(
        color: AppColors.glassOutline.withValues(alpha: 0.5),
        thickness: 1,
        space: 1,
      ),
    );
  }
}
