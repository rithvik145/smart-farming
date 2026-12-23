import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:image_picker/image_picker.dart';
import 'package:intl/intl.dart';

import 'app_state.dart';

const green = Color(0xFF1F6B3A), soil = Color(0xFF8A5A2B), paper = Color(0xFFFBF8F0);
const amber = Color(0xFFB45F06), red = Color(0xFFB3261E);

ThemeData appTheme() {
  final base = ThemeData(colorScheme: ColorScheme.fromSeed(seedColor: green, surface: paper), scaffoldBackgroundColor: paper);
  final t = base.textTheme;
  return base.copyWith(
    textTheme: t.copyWith(
      titleLarge: t.titleLarge?.copyWith(fontWeight: FontWeight.w700),
      titleMedium: t.titleMedium?.copyWith(fontSize: 19, fontWeight: FontWeight.w700),
      bodyLarge: t.bodyLarge?.copyWith(fontSize: 18, height: 1.4),
      bodyMedium: t.bodyMedium?.copyWith(fontSize: 16, height: 1.4),
    ),
    appBarTheme: const AppBarTheme(backgroundColor: green, foregroundColor: Colors.white),
    filledButtonTheme: FilledButtonThemeData(style: FilledButton.styleFrom(minimumSize: const Size.fromHeight(60), textStyle: const TextStyle(fontSize: 19, fontWeight: FontWeight.w700))),
    outlinedButtonTheme: OutlinedButtonThemeData(style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(56), textStyle: const TextStyle(fontSize: 18))),
    inputDecorationTheme: const InputDecorationTheme(border: OutlineInputBorder(), filled: true, fillColor: Colors.white),
  );
}

extension AppContext on BuildContext {
  TextTheme get text => Theme.of(this).textTheme;
  void toast(String m) => ScaffoldMessenger.of(this)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(m, style: const TextStyle(fontSize: 17))));
  Future<T?> go<T>(Widget w) => Navigator.of(this).push<T>(MaterialPageRoute(builder: (_) => w));
}

String niceDate(String? lang, Object? iso) =>
    iso == null ? '' : DateFormat.MMMd(lang ?? 'en').format(DateTime.parse('$iso').toLocal());

class Panel extends StatelessWidget {
  const Panel({super.key, required this.child, this.color, this.edge, this.onTap});
  final Widget child;
  final Color? color, edge;
  final VoidCallback? onTap;
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: Material(
          color: color ?? Colors.white,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14), side: BorderSide(color: edge ?? const Color(0xFFE3DCCB), width: edge == null ? 1 : 2)),
          clipBehavior: Clip.antiAlias,
          child: InkWell(onTap: onTap, child: Padding(padding: const EdgeInsets.all(16), child: child)),
        ),
      );
}

/// Large icon button used for every main choice.
class BigTile extends StatelessWidget {
  const BigTile({super.key, required this.icon, required this.label, this.onTap, this.selected = false});
  final IconData icon;
  final String label;
  final VoidCallback? onTap;
  final bool selected;
  @override
  Widget build(BuildContext context) => Semantics(
        selected: selected,
        button: true,
        child: Material(
          color: selected ? green : Colors.white,
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14), side: BorderSide(color: selected ? green : const Color(0xFFCFC6B0), width: 1.5)),
          clipBehavior: Clip.antiAlias,
          child: InkWell(
            onTap: onTap,
            child: ConstrainedBox(
              constraints: const BoxConstraints(minHeight: 88),
              child: Padding(
                padding: const EdgeInsets.all(8),
                child: Column(mainAxisAlignment: MainAxisAlignment.center, mainAxisSize: MainAxisSize.min, children: [
                  Icon(icon, size: 32, color: selected ? Colors.white : green),
                  const SizedBox(height: 6),
                  Text(label, textAlign: TextAlign.center, style: TextStyle(fontSize: 16, fontWeight: FontWeight.w600, color: selected ? Colors.white : Colors.black87)),
                ]),
              ),
            ),
          ),
        ),
      );
}

class ChoiceGrid extends StatelessWidget {
  const ChoiceGrid({super.key, required this.title, required this.options, required this.value, required this.onPick, required this.label, this.columns = 3});
  final String title;
  final Map<String, IconData> options;
  final String value;
  final ValueChanged<String> onPick;
  final String Function(String) label;
  final int columns;
  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Padding(padding: const EdgeInsets.only(top: 20, bottom: 8), child: Text(title, style: context.text.titleMedium)),
        LayoutBuilder(builder: (_, c) {
          final w = (c.maxWidth - 8 * (columns - 1)) / columns;
          return Wrap(spacing: 8, runSpacing: 8, children: [
            for (final e in options.entries)
              SizedBox(width: w, child: BigTile(icon: e.value, label: label(e.key), selected: e.key == value, onTap: () => onPick(e.key))),
          ]);
        }),
      ]);
}

final _tts = FlutterTts();

class SpeakButton extends ConsumerWidget {
  const SpeakButton(this.text, {super.key, this.compact = false});
  final String text;
  final bool compact;

  Future<void> _speak(BuildContext context, AppData d) async {
    try {
      final code = {'en': 'en-IN', 'hi': 'hi-IN', 'te': 'te-IN', 'ta': 'ta-IN'}[d.lang] ?? 'en-IN';
      if (await _tts.isLanguageAvailable(code) != true) {
        if (context.mounted) context.toast(d.t('no_voice'));
        return;
      }
      await _tts.stop();
      await _tts.setLanguage(code);
      await _tts.setSpeechRate(0.45);
      await _tts.speak(text);
    } catch (_) {
      if (context.mounted) context.toast(d.t('no_voice'));
    }
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final d = ref.watch(appProvider).requireValue;
    if (compact) {
      return IconButton(iconSize: 30, color: green, tooltip: d.t('listen'), onPressed: () => _speak(context, d), icon: const Icon(Icons.volume_up));
    }
    return OutlinedButton.icon(onPressed: () => _speak(context, d), icon: const Icon(Icons.volume_up, size: 28), label: Text(d.t('listen')));
  }
}

/// Shows whether work is saved, waiting or refused.
class SyncBar extends ConsumerWidget {
  const SyncBar({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final d = ref.watch(appProvider).requireValue;
    final app = ref.read(appProvider.notifier);
    final (icon, color, text) = d.failed > 0
        ? (Icons.error_outline, red, d.t('rejected', {'n': d.failed}))
        : !d.online
            ? (Icons.cloud_off, amber, d.waiting.isEmpty ? d.t('offline') : d.t('pending', {'n': d.waiting.length}))
            : d.waiting.isNotEmpty
                ? (Icons.cloud_upload_outlined, amber, d.t('pending', {'n': d.waiting.length}))
                : (Icons.cloud_done_outlined, green, d.t('online'));
    return Material(
      color: color.withValues(alpha: 0.1),
      child: InkWell(
        onTap: d.failed > 0 ? app.retryFailed : app.sync,
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
          child: Row(children: [
            Icon(icon, color: color),
            const SizedBox(width: 10),
            Expanded(child: Text(text, style: TextStyle(color: color, fontSize: 16, fontWeight: FontWeight.w600))),
            if (d.syncing) const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2.5)),
          ]),
        ),
      ),
    );
  }
}

/// Files a photo under its field ('card'/'photo') or crop ('scan').
Future<void> _store(WidgetRef ref, String kind, String id, XFile file) async {
  final bytes = await file.readAsBytes();
  final app = ref.read(appProvider.notifier);
  await (kind == 'scan' ? app.addScan(id, bytes) : app.addSoilPhoto(id, kind, bytes));
}

/// Asks for camera or gallery, shrinks the photo and saves it on the phone. Returns true if one was saved.
Future<bool> capture(BuildContext context, WidgetRef ref, {required String kind, required String id}) async {
  final d = ref.read(appProvider).requireValue;
  final source = await showModalBottomSheet<ImageSource>(
    context: context,
    showDragHandle: true,
    builder: (c) => SafeArea(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 0, 16, 20),
        child: Column(mainAxisSize: MainAxisSize.min, children: [
          if (kind == 'scan') Padding(padding: const EdgeInsets.only(bottom: 16), child: Text(d.t('photo_help'), style: c.text.bodyLarge, textAlign: TextAlign.center)),
          Row(children: [
            Expanded(child: BigTile(icon: Icons.photo_camera, label: d.t('camera'), onTap: () => Navigator.pop(c, ImageSource.camera))),
            const SizedBox(width: 12),
            Expanded(child: BigTile(icon: Icons.photo_library, label: d.t('gallery'), onTap: () => Navigator.pop(c, ImageSource.gallery))),
          ]),
        ]),
      ),
    ),
  );
  if (source == null) return false;
  final db = ref.read(dbProvider);
  try {
    // Phones with little memory may close the app while the camera is open; see recoverPhoto.
    await db.set('shot', '$kind|$id');
    final f = await ImagePicker().pickImage(source: source, maxWidth: 1280, maxHeight: 1280, imageQuality: 72);
    if (f == null) return false;
    await _store(ref, kind, id, f);
    return true;
  } catch (_) {
    if (context.mounted) context.toast(d.t('camera_failed'));
    return false;
  }
}

/// Restores a photo taken just before Android closed the app.
Future<void> recoverPhoto(WidgetRef ref) async {
  try {
    final lost = await ImagePicker().retrieveLostData();
    final shot = (await ref.read(dbProvider).get('shot'))?.split('|');
    if (lost.file != null && shot != null && shot.length == 2) await _store(ref, shot[0], shot[1], lost.file!);
  } catch (_) {/* not supported on this platform */}
}

class StoredPhoto extends ConsumerWidget {
  const StoredPhoto(this.id, {super.key, this.size});
  final String id;
  final double? size;
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final bytes = ref.watch(photoProvider(id)).value;
    return ClipRRect(
      borderRadius: BorderRadius.circular(10),
      child: bytes == null
          ? Container(width: size, height: size ?? 180, color: const Color(0xFFE9E2D0), child: const Icon(Icons.image_outlined, color: soil))
          : Image.memory(bytes, width: size ?? double.infinity, height: size ?? 260, fit: BoxFit.cover, cacheWidth: size == null ? 1000 : 250),
    );
  }
}
