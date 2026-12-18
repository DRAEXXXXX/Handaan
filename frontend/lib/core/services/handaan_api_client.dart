import 'dart:async';
import 'dart:convert';

import 'package:firebase_auth/firebase_auth.dart';
import 'package:http/http.dart' as http;

import '../config/api_config.dart';

/// Raised when the Handaan FastAPI backend rejects or fails a request.
class HandaanApiException implements Exception {
  const HandaanApiException(this.message, {this.statusCode = 0});

  final String message;
  final int statusCode;

  bool get isUnauthorized => statusCode == 401 || statusCode == 403;

  @override
  String toString() => message;
}

/// Shared HTTP client for public and Firebase-authenticated FastAPI endpoints.
class HandaanApiClient {
  HandaanApiClient({
    http.Client? httpClient,
    FirebaseAuth? auth,
    String? baseUrl,
    Future<String?> Function()? tokenProvider,
  }) : _http = httpClient ?? http.Client(),
       // ignore: prefer_initializing_formals
       _auth = auth,
       // ignore: prefer_initializing_formals
       _tokenProvider = tokenProvider,
       _baseUrl = _resolveBaseUrl(baseUrl);

  final http.Client _http;
  final FirebaseAuth? _auth;
  final Future<String?> Function()? _tokenProvider;
  final String _baseUrl;

  String get baseUrl => _baseUrl;

  FirebaseAuth? get _resolvedAuth {
    if (_auth != null) return _auth;
    try {
      return FirebaseAuth.instance;
    } catch (_) {
      return null;
    }
  }

  static String _resolveBaseUrl(String? override) {
    return ApiConfig.resolveBaseUrl(override);
  }

  Future<Map<String, dynamic>> get(
    String path, {
    Map<String, String>? query,
    bool requireAuth = true,
  }) async {
    final decoded = await _send(
      'GET',
      path,
      query: query,
      requireAuth: requireAuth,
    );
    return decoded is Map<String, dynamic>
        ? decoded
        : <String, dynamic>{'data': decoded};
  }

  Future<List<dynamic>> getList(
    String path, {
    Map<String, String>? query,
    bool requireAuth = true,
  }) async {
    final decoded = await _send(
      'GET',
      path,
      query: query,
      requireAuth: requireAuth,
    );
    return decoded is List ? decoded : const [];
  }

  Future<Map<String, dynamic>> post(
    String path, {
    Map<String, dynamic>? body,
    bool requireAuth = true,
    Duration? requestTimeout,
  }) async {
    final decoded = await _send(
      'POST',
      path,
      body: body,
      requireAuth: requireAuth,
      requestTimeout: requestTimeout,
    );
    return decoded is Map<String, dynamic>
        ? decoded
        : <String, dynamic>{'data': decoded};
  }

  Future<Map<String, dynamic>> patch(
    String path, {
    Map<String, dynamic>? body,
    bool requireAuth = true,
  }) async {
    final decoded = await _send(
      'PATCH',
      path,
      body: body,
      requireAuth: requireAuth,
    );
    return decoded is Map<String, dynamic>
        ? decoded
        : <String, dynamic>{'data': decoded};
  }

  Future<Map<String, dynamic>> put(
    String path, {
    Map<String, dynamic>? body,
    bool requireAuth = true,
  }) async {
    final decoded = await _send(
      'PUT',
      path,
      body: body,
      requireAuth: requireAuth,
    );
    return decoded is Map<String, dynamic>
        ? decoded
        : <String, dynamic>{'data': decoded};
  }

  Future<dynamic> _send(
    String method,
    String path, {
    Map<String, String>? query,
    Map<String, dynamic>? body,
    required bool requireAuth,
    Duration? requestTimeout,
  }) async {
    final headers = <String, String>{
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    };

    if (requireAuth) {
      final String? token;
      if (_tokenProvider != null) {
        token = await _tokenProvider();
      } else {
        final user = _resolvedAuth?.currentUser;
        if (user == null) {
          throw const HandaanApiException(
            'Please sign in to access this feature.',
            statusCode: 401,
          );
        }
        token = await user.getIdToken();
      }
      if (token == null || token.isEmpty) {
        throw const HandaanApiException(
          'Your authentication session could not be verified. Please sign in again.',
          statusCode: 401,
        );
      }
      headers['Authorization'] = 'Bearer $token';
    }

    final uri = Uri.parse(
      '$_baseUrl$path',
    ).replace(queryParameters: (query == null || query.isEmpty) ? null : query);

    try {
      late http.Response response;
      switch (method) {
        case 'GET':
          response = await _http
              .get(uri, headers: headers)
              .timeout(const Duration(seconds: 8));
        case 'POST':
          response = await _http
              .post(
                uri,
                headers: headers,
                body: body == null ? null : jsonEncode(body),
              )
              .timeout(requestTimeout ?? const Duration(seconds: 12));
        case 'PATCH':
          response = await _http
              .patch(
                uri,
                headers: headers,
                body: body == null ? null : jsonEncode(body),
              )
              .timeout(const Duration(seconds: 12));
        case 'PUT':
          response = await _http
              .put(
                uri,
                headers: headers,
                body: body == null ? null : jsonEncode(body),
              )
              .timeout(const Duration(seconds: 12));
        default:
          throw HandaanApiException('Unsupported HTTP method $method.');
      }

      final decoded = _decodeBody(response);
      if (response.statusCode >= 200 && response.statusCode < 300) {
        return decoded;
      }

      String message = 'The request failed (HTTP ${response.statusCode}).';
      if (decoded is Map<String, dynamic>) {
        final detail = decoded['detail'];
        if (detail is String && detail.isNotEmpty) {
          message = detail;
        } else if (detail is List && detail.isNotEmpty) {
          final first = detail.first;
          message = first is Map && first['msg'] != null
              ? first['msg'].toString()
              : first.toString();
        }
      }
      throw HandaanApiException(message, statusCode: response.statusCode);
    } on HandaanApiException {
      rethrow;
    } on TimeoutException catch (error) {
      throw HandaanApiException(
        'The request to the Handaan backend timed out. Please check your connection and try again. ($error)',
      );
    } catch (error) {
      throw HandaanApiException(
        'Unable to reach the Handaan backend API. ($error)',
      );
    }
  }

  dynamic _decodeBody(http.Response response) {
    if (response.bodyBytes.isEmpty) return const <String, dynamic>{};
    try {
      return jsonDecode(utf8.decode(response.bodyBytes));
    } catch (_) {
      final trimmed = response.body.trimLeft();
      if (trimmed.startsWith('<!DOCTYPE') ||
          trimmed.startsWith('<html') ||
          trimmed.startsWith('<HTML')) {
        return <String, dynamic>{
          'detail':
              'The Handaan backend is temporarily unavailable (HTTP ${response.statusCode}). Please try again.',
        };
      }
      return <String, dynamic>{
        'detail': response.body.isEmpty
            ? 'Server returned an unreadable response.'
            : response.body,
      };
    }
  }
}
