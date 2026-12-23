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
          edge: e.key == now ? green : null,
          onTap: () async {
            await ref.read(appProvider.notifier).setLanguage(e.key);
            onDone?.call();
          },
          child: Row(children: [
            Expanded(child: Text(e.value, style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w700))),
            const Icon(Icons.arrow_forward, color: green, size: 28),
          ]),
        ),
    ]);
  }
}

class LanguageScreen extends StatelessWidget {
  const LanguageScreen({super.key});
  @override
  Widget build(BuildContext context) => const Scaffold(
        body: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: EdgeInsets.all(20),
              child: Column(children: [Icon(Icons.agriculture, size: 88, color: green), SizedBox(height: 24), LanguageList()]),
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
        const Icon(Icons.person, size: 80, color: green),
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

/// Language is one tap away on every main screen.
class SettingsButton extends ConsumerWidget {
  const SettingsButton({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) => IconButton(
        iconSize: 30,
        tooltip: ref.watch(appProvider).requireValue.t('settings'),
        icon: const Icon(Icons.translate),
        onPressed: () => showModalBottomSheet<void>(context: context, isScrollControlled: true, showDragHandle: true, builder: (_) => const _Settings()),
      );
}

class _Settings extends ConsumerStatefulWidget {
  const _Settings();
  @override
  ConsumerState<_Settings> createState() => _SettingsState();
}

class _SettingsState extends ConsumerState<_Settings> {
  late final _server = TextEditingController(text: ref.read(appProvider).requireValue.server);

  @override
  void dispose() {
    _server.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final d = ref.watch(appProvider).requireValue;
    return SafeArea(
      child: SingleChildScrollView(
        padding: EdgeInsets.fromLTRB(16, 0, 16, 16 + MediaQuery.viewInsetsOf(context).bottom),
        child: Column(children: [
          LanguageList(onDone: () => Navigator.pop(context)),
          ExpansionTile(title: Text(d.t('server')), children: [
            TextField(controller: _server, keyboardType: TextInputType.url),
            const SizedBox(height: 12),
            FilledButton(
                onPressed: () {
                  final u = Uri.tryParse(_server.text.trim());
                  if (u == null || !u.isScheme('http') && !u.isScheme('https') || u.host.isEmpty) return;
                  ref.read(appProvider.notifier).setServer(_server.text);
                  Navigator.pop(context);
                },
                child: Text(d.t('save'))),
          ]),
        ]),
      ),
    );
  }
}
