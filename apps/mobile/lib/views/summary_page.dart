import 'package:material_ui/material_ui.dart';

// shortcut: hanya layar tujuan setelah hasil, isi saat fitur ringkasan dikerjakan.
class SummaryPage extends StatelessWidget {
  const SummaryPage({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Ringkasan')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Text(
          'Layar ringkasan untuk dokter sedang dikerjakan.',
          style: Theme.of(context).textTheme.bodyLarge,
        ),
      ),
    );
  }
}
