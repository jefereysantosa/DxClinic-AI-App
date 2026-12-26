import 'package:material_ui/material_ui.dart';

// shortcut: hanya layar tujuan setelah tanda bahaya, isi saat fitur periksa temuan dikerjakan.
class FindingsPage extends StatelessWidget {
  const FindingsPage({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Periksa temuan')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Text(
          'Keluhan sudah tersimpan. Layar periksa temuan sedang dikerjakan.',
          style: Theme.of(context).textTheme.bodyLarge,
        ),
      ),
    );
  }
}
