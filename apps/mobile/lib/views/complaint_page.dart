import 'package:material_ui/material_ui.dart';

// shortcut: hanya layar tujuan setelah persetujuan, isi saat fitur keluhan dikerjakan.
class ComplaintPage extends StatelessWidget {
  const ComplaintPage({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Keluhan')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Text(
          'Kasus sudah dibuat. Layar keluhan sedang dikerjakan.',
          style: Theme.of(context).textTheme.bodyLarge,
        ),
      ),
    );
  }
}
