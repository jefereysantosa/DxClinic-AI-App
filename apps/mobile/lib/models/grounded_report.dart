import 'package:dxclinic_mobile/models/second_opinion_brief.dart';

/// Penjelasan yang ditulis LLM beserta kutipan sumbernya.
class GroundedReport {
  const GroundedReport({
    required this.sections,
    required this.sources,
    required this.note,
  });

  factory GroundedReport.fromJson(Map<String, dynamic> json) {
    final provenance = json['provenance'] as Map<String, dynamic>;
    final sections = <BriefSection>[];
    final sources = <String, ReportSource>{};
    for (final section
        in (json['sections'] as List<dynamic>).cast<Map<String, dynamic>>()) {
      final marks = StringBuffer();
      for (final citation
          in (section['citations'] as List<dynamic>)
              .cast<Map<String, dynamic>>()) {
        // Potongan yang sama bisa dikutip beberapa bagian, nomornya tetap satu.
        final source = sources.putIfAbsent(
          '${citation['source_id']}/${citation['chunk_id']}',
          () => (
            number: sources.length + 1,
            id: citation['source_id'] as String,
            excerpt: citation['excerpt'] as String,
          ),
        );
        marks.write(' [${source.number}]');
      }
      sections.add((
        title: _title(section['kind'] as String),
        lines: ['${section['content']}$marks'],
      ));
    }
    return GroundedReport(
      sections: sections,
      sources: [...sources.values],
      note:
          '${json['disclaimer']} Model bahasa: ${provenance['model_version']}. '
          'Versi kumpulan sumber: ${provenance['corpus_version']}.',
    );
  }

  static const title = 'Penjelasan AI';
  static const subtitle = 'Ditulis AI dari data di atas. AI bisa salah.';
  static const sourcesTitle = 'Sumber yang dikutip';

  final List<BriefSection> sections;
  final List<ReportSource> sources;
  final String note;

  static String _title(String kind) => switch (kind) {
    'case_summary' => 'Ringkasan kasus',
    'evidence_explanation' => 'Penjelasan dari sumber',
    'initial_diagnosis_review' => 'Tinjauan diagnosis awal',
    'discussion_points' => 'Bahan diskusi dengan dokter',
    'uncertainty' => 'Yang belum pasti',
    'safety' => 'Keselamatan',
    _ => 'Catatan lain',
  };
}

typedef ReportSource = ({int number, String id, String excerpt});
