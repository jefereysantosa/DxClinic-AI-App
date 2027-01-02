import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:flutter/foundation.dart';

/// Pesan untuk pengguna saat permintaan ke server gagal.
String requestErrorMessage(
  Exception error, {
  String fallback = 'Belum tersimpan. Periksa koneksi, lalu coba lagi.',
}) {
  debugPrint('Permintaan gagal: $error');
  return switch (error) {
    CaseNotFoundException() =>
      'Kasus ini sudah tidak ada di server. Kembali ke halaman awal, lalu '
          'pilih Keluhan baru.',
    AiUnavailableException() =>
      'Layanan AI di server belum siap. Koneksi Anda tidak bermasalah. '
          'Tunggu sebentar, lalu coba lagi.',
    _ => fallback,
  };
}
