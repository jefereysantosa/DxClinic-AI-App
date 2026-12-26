import 'package:dxclinic_mobile/app/app_theme.dart';
import 'package:dxclinic_mobile/views/widgets/action_row.dart';
import 'package:dxclinic_mobile/views/widgets/error_banner.dart';
import 'package:dxclinic_mobile/views/widgets/step_track.dart';
import 'package:material_ui/material_ui.dart';

/// Kerangka satu langkah: jalur kemajuan, pertanyaan, isian, dan tombol bawah.
class StepPage extends StatefulWidget {
  const StepPage({
    required this.title,
    required this.step,
    required this.question,
    required this.children,
    required this.onNext,
    this.actionLabel = 'Lanjut',
    this.isLoading = false,
    this.errorMessage,
    super.key,
  });

  final String title;
  final int step;
  final String question;
  final List<Widget> children;

  /// Dipanggil hanya bila semua isian lolos pemeriksaan.
  final VoidCallback onNext;
  final String actionLabel;
  final bool isLoading;
  final String? errorMessage;

  @override
  State<StepPage> createState() => _StepPageState();
}

class _StepPageState extends State<StepPage> {
  final _formKey = GlobalKey<FormState>();

  void _next() {
    FocusManager.instance.primaryFocus?.unfocus();
    final invalid = _formKey.currentState!.validateGranularly();
    if (invalid.isEmpty) {
      widget.onNext();
    } else {
      Scrollable.ensureVisible(invalid.first.context, alignment: 0.2);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(widget.title)),
      // Tombol ada di body, bukan bottomNavigationBar, agar tetap terlihat saat keyboard terbuka.
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Expanded(
            child: SingleChildScrollView(
              child: Form(
                key: _formKey,
                autovalidateMode: AutovalidateMode.onUserInteractionIfError,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Padding(
                      padding: const EdgeInsets.fromLTRB(24, 16, 24, 24),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          StepTrack(step: widget.step),
                          const SizedBox(height: 16),
                          Semantics(
                            header: true,
                            child: Text(
                              widget.question,
                              style: Theme.of(context).textTheme.headlineMedium
                                  ?.copyWith(fontWeight: FontWeight.w800),
                            ),
                          ),
                        ],
                      ),
                    ),
                    ...widget.children,
                  ],
                ),
              ),
            ),
          ),
          if (widget.errorMessage case final message?) ErrorBanner(message),
          ActionRow(
            label: widget.actionLabel,
            color: AppColors.ink,
            foregroundColor: Colors.white,
            isLoading: widget.isLoading,
            onPressed: widget.isLoading ? null : _next,
          ),
        ],
      ),
    );
  }
}
