import 'package:material_ui/material_ui.dart';

// shortcut: hanya layar tujuan setelah pertanyaan, isi saat fitur hasil dikerjakan.
class ResultPage extends StatelessWidget {
  const ResultPage({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Hasil telaah')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Text(
          'Jawaban sudah tersimpan. Layar hasil sedang dikerjakan.',
          style: Theme.of(context).textTheme.bodyLarge,
        ),
      ),
    );
  }
}
