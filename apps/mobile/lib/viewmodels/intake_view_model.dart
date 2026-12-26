import 'package:dxclinic_mobile/models/case_intake.dart';
import 'package:dxclinic_mobile/models/clinic_case.dart';
import 'package:dxclinic_mobile/models/finding.dart';
import 'package:dxclinic_mobile/services/case_service.dart';
import 'package:dxclinic_mobile/viewmodels/request_error.dart';
import 'package:flutter/foundation.dart';

/// Menyimpan isian dari keluhan sampai tanda bahaya, lalu mengirimnya sekali.
class IntakeViewModel extends ChangeNotifier {
  IntakeViewModel(this.service, this.clinicCase);

  final CaseService service;
  final ClinicCase clinicCase;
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

  /// Mengembalikan gejala yang perlu diperiksa, atau null bila gagal disimpan.
  Future<List<Finding>?> submit() async {
    final age = int.tryParse(this.age);
    final sex = this.sex;
    if (isLoading || age == null || sex == null) return null;
    isLoading = true;
    errorMessage = null;
    notifyListeners();
    try {
      return await service.saveIntake(
        clinicCase.id,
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
    } on Exception catch (error) {
      errorMessage = requestErrorMessage(error);
      return null;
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
