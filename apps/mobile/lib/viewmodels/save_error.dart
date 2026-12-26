import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:flutter/foundation.dart';

/// Pesan untuk pengguna saat isian gagal disimpan.
String saveErrorMessage(Exception error) {
  debugPrint('Gagal menyimpan: $error');
  return error is CaseNotFoundException
      ? 'Kasus ini sudah tidak ada di server. Kembali ke halaman awal, lalu '
            'pilih Keluhan baru.'
      : 'Belum tersimpan. Periksa koneksi, lalu coba lagi.';
}
