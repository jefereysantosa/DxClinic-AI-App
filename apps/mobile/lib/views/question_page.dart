import 'package:material_ui/material_ui.dart';

// shortcut: hanya layar tujuan setelah periksa temuan, isi saat fitur pertanyaan dikerjakan.
class QuestionPage extends StatelessWidget {
  const QuestionPage({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Pertanyaan')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Text(
          'Gejala sudah tersimpan. Layar pertanyaan sedang dikerjakan.',
          style: Theme.of(context).textTheme.bodyLarge,
        ),
      ),
    );
  }
}
