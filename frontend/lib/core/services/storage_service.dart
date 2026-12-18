import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;

import '../models/vendor_application.dart';

/// Handles file uploads to Cloudinary (replaces Firebase Storage for Spark plan).
class StorageService {
  static const String _cloudName = 'dfqsud2z';
  static const String _uploadPreset = 'handaan_unsigned';

  Future<UploadedDocumentRef> uploadPrivateBytes({
    required String storagePath,
    required String fileName,
    required Uint8List bytes,
    String? contentType,
  }) async {
    final uri = Uri.parse(
      'https://api.cloudinary.com/v1_1/$_cloudName/auto/upload',
    );

    // Extract folder from storagePath (e.g., "users/123/id.jpg" -> "handaan/users/123")
    final lastSlash = storagePath.lastIndexOf('/');
    final subFolder = lastSlash > 0 ? storagePath.substring(0, lastSlash) : '';
    final folder = subFolder.isNotEmpty ? 'handaan/$subFolder' : 'handaan';

    final request = http.MultipartRequest('POST', uri)
      ..fields['upload_preset'] = _uploadPreset
      ..fields['folder'] = folder
      ..files.add(
        http.MultipartFile.fromBytes(
          'file',
          bytes,
          filename: fileName,
        ),
      );

    final response = await request.send();
    final responseBody = await response.stream.bytesToString();

    if (response.statusCode != 200) {
      throw Exception(
        'Cloudinary upload failed (${response.statusCode}): $responseBody',
      );
    }

    final data = jsonDecode(responseBody) as Map<String, dynamic>;
    final secureUrl = data['secure_url'] as String;

    return UploadedDocumentRef(
      fileName: fileName,
      storagePath: secureUrl, // Stores the Cloudinary URL directly
      sizeBytes: bytes.length,
    );
  }
}