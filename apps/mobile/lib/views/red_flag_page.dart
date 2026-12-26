import 'package:material_ui/material_ui.dart';

// shortcut: hanya layar tujuan setelah diagnosis awal, isi saat fitur tanda bahaya dikerjakan.
class RedFlagPage extends StatelessWidget {
  const RedFlagPage({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Tanda bahaya')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Text(
          'Keluhan sudah tersimpan. Layar tanda bahaya sedang dikerjakan.',
          style: Theme.of(context).textTheme.bodyLarge,
        ),
      ),
    );
  }
}
