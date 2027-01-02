import 'package:dxclinic_mobile/models/analysis_result.dart';
import 'package:dxclinic_mobile/models/case_intake.dart';
import 'package:dxclinic_mobile/models/finding.dart';
import 'package:dxclinic_mobile/models/grounded_report.dart';
import 'package:dxclinic_mobile/models/question.dart';

typedef BriefSection = ({String title, List<String> lines});

/// Ringkasan untuk dokter. Layar dan PDF memakai isi yang sama.
class SecondOpinionBrief {
  const SecondOpinionBrief({
    required this.intake,
    required this.findings,
    required this.answers,
    required this.result,
    required this.modelVersion,
    this.report,
  });

  factory SecondOpinionBrief.fromJson(Map<String, dynamic> json) {
    final analysis = json['analysis'] as Map<String, dynamic>;
    final provenance = analysis['provenance'] as Map<String, dynamic>;
    return SecondOpinionBrief(
      intake: CaseIntake.fromJson(json['intake'] as Map<String, dynamic>),
      findings: [
        for (final item in json['findings'] as List<dynamic>)
          Finding.fromJson(item as Map<String, dynamic>),
      ],
      answers: [
        for (final item
            in (json['answers'] as List<dynamic>).cast<Map<String, dynamic>>())
          (
            question: item['text'] as String,
            answer: Answer.values.byName(item['answer'] as String),
          ),
      ],
      result: AnalysisResult.fromJson({...analysis, 'status': json['status']}),
      modelVersion: provenance['model_version'] as String,
      report: switch (json['grounded_report']) {
        final Map<String, dynamic> report => GroundedReport.fromJson(report),
        _ => null,
      },
    );
  }

  final CaseIntake intake;
  final List<Finding> findings;
  final List<({String question, Answer answer})> answers;
  final AnalysisResult result;
  final String modelVersion;

  /// Kosong bila kumpulan sumber belum dipasang di backend.
  final GroundedReport? report;

  String get patient => '${intake.sex.label}, ${intake.age} tahun';

  String get footer =>
      'Dibuat dengan DxClinic dari jawaban pasien. Ini bukan diagnosis dan '
      'perlu dinilai dokter. Model: $modelVersion.';

  List<BriefSection> get sections => [
    (title: 'Keluhan', lines: _complaint),
    if (answers.isNotEmpty)
      (
        title: 'Jawaban lanjutan',
        lines: [
          for (final item in answers) '${item.question} ${item.answer.label}.',
        ],
      ),
    if (intake.medicalHistory case final text?)
      (title: 'Riwayat penyakit', lines: [text]),
    if (intake.medications case final text?)
      (title: 'Obat yang sedang diminum', lines: [text]),
    if (intake.examResults case final text?)
      (title: 'Hasil pemeriksaan', lines: [text]),
    (
      title: 'Diagnosis awal',
      lines: [
        [
          intake.initialDiagnosis ?? 'Belum ada',
          ?intake.initialDiagnosisWhen,
        ].join(', '),
      ],
    ),
    (title: 'Hasil telaah, bukan diagnosis', lines: _analysis),
    (
      title: 'Yang ingin saya tanyakan',
      lines: [
        result.isAbstained
            ? 'Pemeriksaan apa yang saya perlukan?'
            : 'Apakah ${result.differentials.first.disease} perlu diperiksa?',
        'Kapan saya harus kembali lebih cepat?',
      ],
    ),
  ];

  List<String> get _complaint {
    final present = [
      for (final item in findings)
        if (item.isPresent) [item.label, ?item.duration].join(' '),
    ].join(', ').toLowerCase();
    final absent = [
      for (final item in findings)
        if (!item.isPresent) item.label,
    ].join(', ').toLowerCase();
    return [
      if (present.isNotEmpty)
        '${present[0].toUpperCase()}${present.substring(1)}.',
      if (absent.isNotEmpty) 'Tidak ada: $absent.',
    ];
  }

  List<String> get _analysis => result.isAbstained
      ? ['Data belum cukup untuk mengurutkan kemungkinan.']
      : [
          '${result.differentials.map((item) => item.disease).join(', ')}.',
          if (result.reflection?.isChanged ?? false)
            'Urutannya berubah karena diagnosis awal.',
        ];
}
