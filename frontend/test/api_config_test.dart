import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/core/config/api_config.dart';
import 'package:frontend/core/services/handaan_api_client.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  group('ApiConfig & HandaanApiClient', () {
    test('uses Cloudflare Quick Tunnel URL as development base URL', () {
      expect(
        ApiConfig.developmentBaseUrl,
        'https://oregon-paintball-depot-knit.trycloudflare.com',
      );
      expect(
        ApiConfig.resolveBaseUrl(),
        'https://oregon-paintball-depot-knit.trycloudflare.com',
      );
      expect(
        ApiConfig.resolveBaseUrl('https://handaan.linkpc.net/'),
        'https://handaan.linkpc.net',
      );
    });

    test('HandaanApiClient resolves default baseUrl and attaches auth header', () async {
      Uri? capturedUri;
      Map<String, String>? capturedHeaders;

      final client = HandaanApiClient(
        httpClient: MockClient((request) async {
          capturedUri = request.url;
          capturedHeaders = request.headers;
          return http.Response('{"status":"ok"}', 200);
        }),
        tokenProvider: () async => 'test-token-123',
      );

      expect(
        client.baseUrl,
        'https://oregon-paintball-depot-knit.trycloudflare.com',
      );

      final result = await client.get('/api/marketplace/services');
      expect(result['status'], 'ok');
      expect(
        capturedUri.toString(),
        'https://oregon-paintball-depot-knit.trycloudflare.com/api/marketplace/services',
      );
      expect(capturedHeaders?['Authorization'], 'Bearer test-token-123');
    });

    test('HandaanApiClient omits auth header for guest requests', () async {
      Map<String, String>? capturedHeaders;

      final client = HandaanApiClient(
        httpClient: MockClient((request) async {
          capturedHeaders = request.headers;
          return http.Response('{"status":"ok"}', 200);
        }),
      );

      final result = await client.get('/health', requireAuth: false);
      expect(result['status'], 'ok');
      expect(capturedHeaders?.containsKey('Authorization'), isFalse);
    });

    test('HandaanApiClient sanitizes HTML tunnel errors and timeouts', () async {
      final htmlClient = HandaanApiClient(
        httpClient: MockClient(
          (_) async => http.Response('<!DOCTYPE html><html>502</html>', 502),
        ),
      );

      await expectLater(
        () => htmlClient.get('/health', requireAuth: false),
        throwsA(
          isA<HandaanApiException>().having(
            (e) => e.message,
            'message',
            contains('temporarily unavailable (HTTP 502)'),
          ),
        ),
      );

      final timeoutClient = HandaanApiClient(
        httpClient: MockClient((_) async => throw TimeoutException('timeout')),
      );

      await expectLater(
        () => timeoutClient.get('/health', requireAuth: false),
        throwsA(
          isA<HandaanApiException>().having(
            (e) => e.message,
            'message',
            contains('timed out'),
          ),
        ),
      );
    });
  });
}
