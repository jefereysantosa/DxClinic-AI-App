import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/models/analysis_result.dart';
import 'package:dxclinic_mobile/views/summary_page.dart';
import 'package:dxclinic_mobile/views/widgets/action_row.dart';
import 'package:dxclinic_mobile/views/widgets/info_box.dart';
import 'package:dxclinic_mobile/views/widgets/rank_track.dart';
import 'package:material_ui/material_ui.dart';

class DualPassPage extends StatelessWidget {
  const DualPassPage({required this.reflection, super.key});

  final Reflection reflection;

  @override
  Widget build(BuildContext context) {
    final style = Theme.of(context).textTheme.bodyLarge
        ?.copyWith(color: AppColors.inkSecondary);

    return Scaffold(
      appBar: AppBar(title: const Text('Pengaruh diagnosis awal')),
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Expanded(
            child: SingleChildScrollView(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  ExcludeSemantics(
                    child: Padding(
                      padding: const EdgeInsets.all(24),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Expanded(
                            child: Text('Tanpa\ndiagnosis awal', style: style),
                          ),
                          Expanded(
                            child: Text(
                              'Dengan\ndiagnosis awal',
                              textAlign: TextAlign.end,
                              style: style,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                  RankTrack(reflection: reflection),
                  const SizedBox(height: 16),
                  if (reflection.isChanged)
                    const InfoBox(
                      title: 'Urutannya berubah',
                      'Hasil ini terpengaruh diagnosis awal, jadi layak '
                      'ditanyakan lagi. Ini bukan bukti dokter salah.',
                    )
                  else
                    const InfoBox(
                      title: 'Urutannya tetap',
                      'Diagnosis awal tidak mengubah urutan kemungkinan. Ini '
                      'bukan bukti diagnosisnya benar.',
                    ),
                ],
              ),
            ),
          ),
          ActionRow(
            label: 'Buat ringkasan',
            color: AppColors.ink,
            foregroundColor: Colors.white,
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute<void>(builder: (_) => const SummaryPage()),
            ),
          ),
        ],
      ),
    );
  }
}
