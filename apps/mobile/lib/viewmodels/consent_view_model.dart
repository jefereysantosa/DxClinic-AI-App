import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:flutter/foundation.dart';

class ConsentViewModel extends ChangeNotifier {
  ConsentViewModel(this._service);

  final CaseService _service;
  bool _disposed = false;

  bool agreed = false;
  bool isLoading = false;
  String? errorMessage;

  bool get canContinue => agreed && !isLoading;

  void setAgreed(bool value) {
    agreed = value;
    notifyListeners();
  }

  /// Mengembalikan kasus baru, atau null bila gagal.
  Future<ClinicCase?> submit() async {
    if (!canContinue) return null;
    isLoading = true;
    errorMessage = null;
    notifyListeners();
    try {
      return await _service.createCase();
    } on Exception catch (error) {
      debugPrint('Gagal membuat kasus: $error');
      errorMessage =
          'Belum bisa terhubung ke server. Periksa koneksi, lalu coba lagi.';
      return null;
    } finally {
      isLoading = false;
      if (!_disposed) notifyListeners();
    }
  }

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }
}
