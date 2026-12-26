enum Sex {
  male('Laki-laki'),
  female('Perempuan');

  const Sex(this.label);

  final String label;
}

class CaseIntake {
  const CaseIntake({
    required this.age,
    required this.sex,
    required this.story,
    this.medicalHistory,
    this.medications,
    this.examResults,
    this.initialDiagnosis,
    this.initialDiagnosisWhen,
  });

  final int age;
  final Sex sex;
  final String story;
  final String? medicalHistory;
  final String? medications;
  final String? examResults;
  final String? initialDiagnosis;
  final String? initialDiagnosisWhen;

  Map<String, dynamic> toJson() => {
    'age': age,
    'sex': sex.name,
    'story': story,
    'medical_history': medicalHistory,
    'medications': medications,
    'exam_results': examResults,
    'initial_diagnosis': initialDiagnosis,
    'initial_diagnosis_when': initialDiagnosisWhen,
  };
}
