import 'package:dxclinic_mobile/models/case_intake.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:flutter/foundation.dart';

/// Menyimpan isian dari keluhan sampai tanda bahaya, lalu mengirimnya sekali.
class IntakeViewModel extends ChangeNotifier {
  IntakeViewModel(this._service, this._clinicCase);

  final CaseService _service;
  final ClinicCase _clinicCase;
  bool _disposed = false;

  String story = '';
  String age = '';
  Sex? sex;
  String medicalHistory = '';
  String medications = '';
  String examResults = '';
  String diagnosis = '';
  String diagnosisWhen = '';

  final Set<RedFlag> redFlags = {};

  bool noDiagnosis = false;
  bool noRedFlags = false;
  bool isLoading = false;
  String? errorMessage;

  void setNoDiagnosis(bool value) {
    noDiagnosis = value;
    notifyListeners();
  }

  bool get isEmergency => redFlags.isNotEmpty;

  void setRedFlag(RedFlag flag, {required bool selected}) {
    selected ? redFlags.add(flag) : redFlags.remove(flag);
    if (selected) noRedFlags = false;
    notifyListeners();
  }

  void setNoRedFlags(bool value) {
    noRedFlags = value;
    if (value) redFlags.clear();
    notifyListeners();
  }

  String? validateStory(String? value) =>
      _isBlank(value) ? 'Ceritakan dulu apa yang Anda rasakan.' : null;

  String? validateAge(String? value) {
    final age = int.tryParse(value ?? '');
    return age == null || age > 120 ? 'Isi usia 0 sampai 120.' : null;
  }

  String? validateSex(Sex? value) =>
      value == null ? 'Pilih jenis kelamin.' : null;

  String? validateDiagnosis(String? value) => !noDiagnosis && _isBlank(value)
      ? 'Isi diagnosisnya, atau pilih "Belum ada diagnosis".'
      : null;

  String? validateRedFlags() => !noRedFlags && redFlags.isEmpty
      ? 'Pilih yang Anda alami, atau pilih "Tidak ada".'
      : null;

  /// Mengembalikan true bila isian sudah tersimpan di server.
  Future<bool> submit() async {
    final age = int.tryParse(this.age);
    final sex = this.sex;
    if (isLoading || age == null || sex == null) return false;
    isLoading = true;
    errorMessage = null;
    notifyListeners();
    try {
      await _service.saveIntake(
        _clinicCase.id,
        CaseIntake(
          age: age,
          sex: sex,
          story: story.trim(),
          redFlags: {...redFlags},
          medicalHistory: _textOrNull(medicalHistory),
          medications: _textOrNull(medications),
          examResults: _textOrNull(examResults),
          initialDiagnosis: noDiagnosis ? null : _textOrNull(diagnosis),
          initialDiagnosisWhen: noDiagnosis ? null : _textOrNull(diagnosisWhen),
        ),
      );
      return true;
    } on CaseNotFoundException {
      errorMessage =
          'Kasus ini sudah tidak ada di server. Kembali ke halaman awal, lalu '
          'pilih Keluhan baru.';
      return false;
    } on Exception catch (error) {
      debugPrint('Gagal menyimpan keluhan: $error');
      errorMessage = 'Belum tersimpan. Periksa koneksi, lalu coba lagi.';
      return false;
    } finally {
      isLoading = false;
      if (!_disposed) notifyListeners();
    }
  }

  static bool _isBlank(String? value) => value == null || value.trim().isEmpty;

  static String? _textOrNull(String value) =>
      _isBlank(value) ? null : value.trim();

  @override
  void dispose() {
    _disposed = true;
    super.dispose();
  }
}
