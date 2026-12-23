import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/app_state.dart';
import '../core/strings.dart';
import '../core/ui.dart';

class LanguageList extends ConsumerWidget {
  const LanguageList({super.key, this.onDone});
  final VoidCallback? onDone;
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final now = ref.watch(appProvider).value?.lang;
    return Column(mainAxisSize: MainAxisSize.min, children: [
      for (final e in languages.entries)
        Panel(
          edge: e.key == now ? context.leaf : null,
          onTap: () async {
            await ref.read(appProvider.notifier).setLanguage(e.key);
            onDone?.call();
          },
          child: Row(children: [
            Expanded(child: Text(e.value, style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w700))),
            Icon(Icons.arrow_forward, color: context.leaf, size: 28),
          ]),
        ),
    ]);
  }
}

class LanguageScreen extends StatelessWidget {
  const LanguageScreen({super.key});
  @override
  Widget build(BuildContext context) => Scaffold(
        body: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(20),
              child: Column(children: [Icon(Icons.agriculture, size: 88, color: context.leaf), const SizedBox(height: 24), const LanguageList()]),
            ),
          ),
        ),
      );
}

class ProfileScreen extends ConsumerStatefulWidget {
  const ProfileScreen({super.key});
  @override
  ConsumerState<ProfileScreen> createState() => _ProfileState();
}

class _ProfileState extends ConsumerState<ProfileScreen> {
  final _name = TextEditingController(), _phone = TextEditingController();
  bool _busy = false, _missing = false;

  @override
  void dispose() {
    _name.dispose();
    _phone.dispose();
    super.dispose();
  }

  Future<void> _next() async {
    if (_name.text.trim().isEmpty) return setState(() => _missing = true);
    setState(() => _busy = true);
    await ref.read(appProvider.notifier).register(_name.text.trim(), _phone.text.trim());
  }

  @override
  Widget build(BuildContext context) {
    final d = ref.watch(appProvider).requireValue;
    return Scaffold(
      appBar: AppBar(title: Text(d.t('app')), actions: const [SettingsButton()]),
      body: ListView(padding: const EdgeInsets.all(20), children: [
        Icon(Icons.person, size: 80, color: context.leaf),
        const SizedBox(height: 20),
        TextField(controller: _name, maxLength: 80, style: const TextStyle(fontSize: 22), textCapitalization: TextCapitalization.words,
            decoration: InputDecoration(labelText: d.t('your_name'), errorText: _missing ? d.t('need_name') : null, counterText: '')),
        const SizedBox(height: 16),
        TextField(controller: _phone, maxLength: 15, style: const TextStyle(fontSize: 22), keyboardType: TextInputType.phone,
            decoration: InputDecoration(labelText: d.t('phone'), counterText: '')),
        const SizedBox(height: 24),
        FilledButton(onPressed: _busy ? null : _next, child: Text(d.t('next'))),
      ]),
    );
  }
}

/// Settings are one tap away on every main screen.
class SettingsButton extends ConsumerWidget {
  const SettingsButton({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) => IconButton(
        iconSize: 30,
        tooltip: ref.watch(appProvider).requireValue.t('settings'),
        icon: const Icon(Icons.settings),
        onPressed: () => context.go(const SettingsScreen()),
      );
}

class SettingsScreen extends ConsumerStatefulWidget {
  const SettingsScreen({super.key});
  @override
  ConsumerState<SettingsScreen> createState() => _SettingsState();
}

class _SettingsState extends ConsumerState<SettingsScreen> {
  late final _server = TextEditingController(text: ref.read(appProvider).requireValue.server);
  bool _bad = false;

  @override
  void dispose() {
    _server.dispose();
    super.dispose();
  }

  void _saveServer(AppData d) {
    final u = Uri.tryParse(_server.text.trim());
    final bad = u == null || !u.isScheme('http') && !u.isScheme('https') || u.host.isEmpty;
    setState(() => _bad = bad);
    if (bad) return;
    ref.read(appProvider.notifier).setServer(_server.text);
    Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) {
    final d = ref.watch(appProvider).requireValue;
    final app = ref.read(appProvider.notifier);
    return Scaffold(
      appBar: AppBar(title: Text(d.t('settings'))),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 0, 16, 32), children: [
        ChoiceGrid(
            title: d.t('theme'), value: d.theme, label: (k) => d.t('theme.$k'), onPick: (k) => app.setLook('theme', k),
            options: const {'light': Icons.light_mode, 'dark': Icons.dark_mode, 'auto': Icons.phone_android}),
        ChoiceGrid(
            title: d.t('text_size'), value: d.size, label: (k) => d.t('size.$k'), onPick: (k) => app.setLook('size', k), columns: 2,
            options: const {'s': Icons.text_decrease, 'm': Icons.text_fields, 'l': Icons.text_increase, 'x': Icons.format_size}),
        ChoiceGrid(
            title: d.t('language'), value: d.lang ?? 'en', label: (k) => languages[k]!, onPick: app.setLanguage, columns: 2,
            options: {for (final k in languages.keys) k: Icons.translate}),
        const SizedBox(height: 20),
        ExpansionTile(title: Text(d.t('server')), childrenPadding: const EdgeInsets.symmetric(vertical: 8), children: [
          TextField(controller: _server, keyboardType: TextInputType.url, autocorrect: false,
              decoration: InputDecoration(hintText: 'http://192.168.1.10:8000', errorText: _bad ? 'http://…' : null)),
          const SizedBox(height: 12),
          FilledButton(onPressed: () => _saveServer(d), child: Text(d.t('save'))),
        ]),
      ]),
    );
  }
}
