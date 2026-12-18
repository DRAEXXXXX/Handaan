import 'package:flutter/foundation.dart';

/// Centralized API base URL and environment configuration for Handaan.
///
/// Supports compile-time `--dart-define` overrides:
/// - `HANDAAN_ENV`: `development` (default in debug) or `production` (default in release)
/// - `HANDAAN_API_BASE_URL`: explicit URL override (e.g. `https://handaan.linkpc.net`)
class ApiConfig {
  ApiConfig._();

  static const String developmentBaseUrl =
      'https://oregon-paintball-depot-knit.trycloudflare.com';
  static const String productionBaseUrl = 'https://handaan.linkpc.net';

  static const String _configuredBaseUrl = String.fromEnvironment(
    'HANDAAN_API_BASE_URL',
    defaultValue: '',
  );

  static const String _configuredEnv = String.fromEnvironment(
    'HANDAAN_ENV',
    defaultValue: '',
  );

  static bool get isProduction {
    final env = _configuredEnv.trim().toLowerCase();
    if (env == 'production' || env == 'prod') return true;
    if (env == 'development' || env == 'dev') return false;
    return kReleaseMode;
  }

  static String resolveBaseUrl([String? override]) {
    if (override != null && override.trim().isNotEmpty) {
      return override.trim().replaceFirst(RegExp(r'/+$'), '');
    }
    final defined = _configuredBaseUrl.trim();
    if (defined.isNotEmpty) {
      return defined.replaceFirst(RegExp(r'/+$'), '');
    }
    if (isProduction) {
      return productionBaseUrl;
    }
    return developmentBaseUrl;
  }
}
