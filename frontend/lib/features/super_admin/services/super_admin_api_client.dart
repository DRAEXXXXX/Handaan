import 'dart:async';
import 'dart:convert';

import 'package:firebase_auth/firebase_auth.dart';
import 'package:http/http.dart' as http;

import '../../../core/config/api_config.dart';

/// Raised when the Super Admin backend rejects a request.
class SuperAdminApiException implements Exception {
  const SuperAdminApiException(this.message, {this.statusCode = 0});

  final String message;
  final int statusCode;

  bool get isUnauthorized => statusCode == 401 || statusCode == 403;

  @override
  String toString() => message;
}

/// Thin authenticated HTTP client for the Python FastAPI backend.
///
/// Authorization is never inferred from Flutter state: every request carries the
/// current Firebase ID token and the backend re-validates the administrator.
class SuperAdminApiClient {
  SuperAdminApiClient({
    http.Client? httpClient,
    FirebaseAuth? auth,
    String? baseUrl,
  }) : _http = httpClient ?? http.Client(),
       _auth = auth ?? FirebaseAuth.instance,
       _baseUrl = _resolveBaseUrl(baseUrl);

  final http.Client _http;
  final FirebaseAuth _auth;
  final String _baseUrl;

  static String _resolveBaseUrl(String? override) {
    return ApiConfig.resolveBaseUrl(override);
  }

  Future<Map<String, dynamic>> get(String path, {Map<String, String>? query}) {
    return _send('GET', path, query: query);
  }

  Future<Map<String, dynamic>> post(String path, {Map<String, dynamic>? body}) {
    return _send('POST', path, body: body);
  }

  Future<Map<String, dynamic>> patch(
    String path, {
    Map<String, dynamic>? body,
  }) {
    return _send('PATCH', path, body: body);
  }

  Future<Map<String, dynamic>> _send(
    String method,
    String path, {
    Map<String, String>? query,
    Map<String, dynamic>? body,
  }) async {
    final user = _auth.currentUser;
    if (user == null) {
      throw const SuperAdminApiException(
        'You must be signed in to use Super Admin functions.',
        statusCode: 401,
      );
    }

    final token = await user.getIdToken();
    if (token == null || token.isEmpty) {
      throw const SuperAdminApiException(
        'Your session could not be verified. Please sign in again.',
        statusCode: 401,
      );
    }

    final uri = Uri.parse(
      '$_baseUrl$path',
    ).replace(queryParameters: (query == null || query.isEmpty) ? null : query);
    final headers = <String, String>{
      'Authorization': 'Bearer $token',
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    };

    try {
      late http.Response response;
      switch (method) {
        case 'GET':
          response = await _http
              .get(uri, headers: headers)
              .timeout(const Duration(seconds: 12));
        case 'POST':
          response = await _http
              .post(
                uri,
                headers: headers,
                body: body == null ? null : jsonEncode(body),
              )
              .timeout(const Duration(seconds: 12));
        case 'PATCH':
          response = await _http
              .patch(
                uri,
                headers: headers,
                body: body == null ? null : jsonEncode(body),
              )
              .timeout(const Duration(seconds: 12));
        default:
          throw SuperAdminApiException('Unsupported HTTP method $method.');
      }

      final decoded = _decode(response);
      if (response.statusCode >= 200 && response.statusCode < 300) {
        return decoded;
      }

      final detail = decoded['detail'];
      final message = detail is String
          ? detail
          : (detail is List && detail.isNotEmpty
                ? detail.first.toString()
                : 'The request failed (HTTP ${response.statusCode}).');
      throw SuperAdminApiException(message, statusCode: response.statusCode);
    } on SuperAdminApiException {
      rethrow;
    } on TimeoutException {
      throw const SuperAdminApiException(
        'The request to the Handaan backend timed out. Please check your connection and try again.',
      );
    } catch (error) {
      throw SuperAdminApiException(
        'Unable to reach the Handaan backend. Check the API address and your '
        'network connection. ($error)',
      );
    }
  }

  Map<String, dynamic> _decode(http.Response response) {
    if (response.bodyBytes.isEmpty) return const {};
    try {
      final decoded = jsonDecode(utf8.decode(response.bodyBytes));
      return decoded is Map<String, dynamic>
          ? decoded
          : <String, dynamic>{'data': decoded};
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
            ? 'The server returned an unreadable response.'
            : response.body,
      };
    }
  }
}
