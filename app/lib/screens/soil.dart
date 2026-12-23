import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/app_state.dart';
import '../core/local_db.dart';
import '../core/ui.dart';

/// Latest soil information for a field, with the ways to add more.
class SoilCard extends ConsumerWidget {
  const SoilCard(this.plotId, {super.key});
  final String plotId;
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final d = ref.watch(appProvider).requireValue;
    final all = d.soilsOf(plotId);
    final test = all.where((s) => s['confirmed'] == true).firstOrNull;
    // Photos newer than the confirmed test still need attention.
    final fresh = all.takeWhile((s) => s != test).toList();
    return Panel(
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          const Icon(Icons.science, size: 34, color: soil),
          const SizedBox(width: 12),
          Expanded(child: Text(d.t('soil_test'), style: context.text.titleMedium)),
          if (test != null) const Icon(Icons.check_circle, color: green),
        ]),
        if (test != null) Padding(padding: const EdgeInsets.only(top: 8), child: _Values(d, test['values'] as Map)),
        for (final s in fresh) _pending(context, d, s),
        const SizedBox(height: 14),
        for (final (icon, key, run) in [
          (Icons.document_scanner, 'soil_card', () => _photo(context, ref, d, 'card')),
          (Icons.landscape, 'soil_photo', () => _photo(context, ref, d, 'photo')),
          (Icons.edit, 'soil_manual', () => context.go<void>(SoilForm(plotId, values: test?['values'] as Map?))),
        ])
          Padding(padding: const EdgeInsets.only(bottom: 8), child: OutlinedButton.icon(onPressed: run, icon: Icon(icon), label: Text(d.t(key), textAlign: TextAlign.center))),
      ]),
    );
  }

  Future<void> _photo(BuildContext context, WidgetRef ref, AppData d, String kind) async {
    if (await capture(context, ref, kind: kind, id: plotId) && context.mounted) context.toast(d.t('waiting_photo'));
  }

  Widget _pending(BuildContext context, AppData d, Doc s) {
    final Widget body;
    if (s['status'] == 'failed') {
      final key = 'e.${s['error']}';
      body = Text(d.t(const {'e.not_soil_card', 'e.card_unreadable', 'e.not_soil'}.contains(key) ? key : 'e.other'), style: const TextStyle(color: red, fontSize: 16));
    } else if (s['status'] != 'ready') {
      body = Text(waitingText(d, s['id']));
    } else if (s['source'] == 'card') {
      body = FilledButton(onPressed: () => context.go<void>(SoilForm(plotId, values: s['values'] as Map, report: s)), child: Text(d.t('check_card'), textAlign: TextAlign.center));
    } else {
      body = Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(d.t('soil_seen', {'x': d.t('soil.${s['visual']?['texture'] ?? 'unknown'}')}), style: context.text.titleMedium),
        Text(d.t('photo_no_npk')),
      ]);
    }
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Row(children: [StoredPhoto(s['id'], size: 64), const SizedBox(width: 12), Expanded(child: body)]),
    );
  }
}

/// Why a photo has no result yet.
String waitingText(AppData d, String id) => d.waiting.contains(id) || !d.online
    ? d.t('waiting_photo')
    : d.ai == 'not_configured'
        ? d.t('ai_off')
        : d.t('checking');

class _Values extends StatelessWidget {
  const _Values(this.d, this.values);
  final AppData d;
  final Map values;
  @override
  Widget build(BuildContext context) => Wrap(spacing: 8, runSpacing: 8, children: [
        for (final k in soilKeys)
          if (values[k] != null)
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
              decoration: BoxDecoration(color: const Color(0xFFF1EAD8), borderRadius: BorderRadius.circular(8)),
              child: Text('${k == 'ph' ? 'pH' : k == 'zn' || k == 'fe' ? '${k[0].toUpperCase()}${k[1]}' : k.toUpperCase()} ${values[k]}', style: const TextStyle(fontWeight: FontWeight.w600)),
            ),
      ]);
}

const soilKeys = ['ph', 'n', 'p', 'k', 'oc', 'ec', 'zn', 'fe', 's', 'b'];
const _limits = {'ph': (3, 11), 'n': (0, 1500), 'p': (0, 300), 'k': (0, 2000), 'oc': (0, 10), 'ec': (0, 20), 'zn': (0, 50), 'fe': (0, 500), 's': (0, 500), 'b': (0, 20)};

class SoilForm extends ConsumerStatefulWidget {
  const SoilForm(this.plotId, {super.key, this.values, this.report});
  final String plotId;
  final Map? values;
  final Doc? report;
  @override
  ConsumerState<SoilForm> createState() => _SoilFormState();
}

class _SoilFormState extends ConsumerState<SoilForm> {
  late final _c = {for (final k in soilKeys) k: TextEditingController(text: '${widget.values?[k] ?? ''}')};
  Set<String> _bad = {};

  @override
  void dispose() {
    for (final c in _c.values) {
      c.dispose();
    }
    super.dispose();
  }

  Future<void> _save() async {
    final out = <String, double>{}, bad = <String>{};
    _c.forEach((k, c) {
      final text = c.text.trim().replaceAll(',', '.');
      if (text.isEmpty) return;
      final v = double.tryParse(text);
      final (lo, hi) = _limits[k]!;
      v == null || v < lo || v > hi ? bad.add(k) : out[k] = v;
    });
    if (out.isEmpty && bad.isEmpty) bad.add('ph');
    setState(() => _bad = bad);
    final d = ref.read(appProvider).requireValue;
    if (bad.isNotEmpty) return context.toast(d.t('bad_number'));
    await ref.read(appProvider.notifier).saveSoil(widget.plotId, out, report: widget.report);
    if (!mounted) return;
    context.toast(d.t('soil_done'));
    Navigator.pop(context);
  }

  @override
  Widget build(BuildContext context) {
    final d = ref.watch(appProvider).requireValue;
    return Scaffold(
      appBar: AppBar(title: Text(d.t(widget.report == null ? 'soil_test' : 'check_card'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        if (widget.report != null) Padding(padding: const EdgeInsets.only(bottom: 16), child: StoredPhoto(widget.report!['id'])),
        for (final k in soilKeys)
          Padding(
            padding: const EdgeInsets.only(bottom: 14),
            child: TextField(
              controller: _c[k],
              keyboardType: const TextInputType.numberWithOptions(decimal: true),
              style: const TextStyle(fontSize: 22),
              decoration: InputDecoration(labelText: d.t('v.$k'), errorText: _bad.contains(k) ? '${d.t('bad_number')} (${_limits[k]!.$1}–${_limits[k]!.$2})' : null),
            ),
          ),
        FilledButton.icon(onPressed: _save, icon: const Icon(Icons.check), label: Text(d.t('save'))),
      ]),
    );
  }
}
