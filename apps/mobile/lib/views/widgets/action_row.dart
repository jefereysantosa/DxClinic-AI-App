import 'package:material_ui/material_ui.dart';

/// Baris tombol selebar layar dengan ikon di kanan.
class ActionRow extends StatelessWidget {
  const ActionRow({
    required this.label,
    required this.color,
    required this.foregroundColor,
    required this.onPressed,
    this.icon = Icons.arrow_forward,
    this.isLoading = false,
    super.key,
  });

  final String label;
  final Color color;
  final Color foregroundColor;
  final VoidCallback? onPressed;
  final IconData icon;
  final bool isLoading;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      button: true,
      enabled: onPressed != null,
      child: Material(
        color: color,
        child: InkWell(
          onTap: onPressed,
          child: SafeArea(
            top: false,
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 24),
              child: Row(
                children: [
                  Expanded(
                    child: Text(
                      label,
                      style: Theme.of(context).textTheme.titleLarge?.copyWith(
                        color: foregroundColor,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ),
                  if (isLoading)
                    SizedBox.square(
                      dimension: 24,
                      child: CircularProgressIndicator(
                        color: foregroundColor,
                        strokeWidth: 3,
                        semanticsLabel: 'Memuat',
                      ),
                    )
                  else
                    Icon(icon, color: foregroundColor),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
