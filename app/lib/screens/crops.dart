import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/app_state.dart';
import '../core/local_db.dart';
import '../core/strings.dart';
import '../core/ui.dart';

String _factors(AppData d, List l) => l.map((f) => d.t('f.$f')).join(', ');

class CropsScreen extends ConsumerWidget {
  const CropsScreen(this.plotId, {super.key});
  final String plotId;
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final d = ref.watch(appProvider).requireValue;
    final r = d.recs[plotId];
    final crops = ((r?['crops'] ?? []) as List).cast<Doc>();
    final missing = (r?['missing'] ?? []) as List, tips = (r?['tips'] ?? []) as List;
    return Scaffold(
      appBar: AppBar(title: Text(d.t('choose_crop'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        if (r == null)
          Panel(child: Column(children: [const CircularProgressIndicator(), const SizedBox(height: 16), Text(d.t('crops_wait'), style: context.text.bodyLarge, textAlign: TextAlign.center)])),
        if (crops.isNotEmpty && (crops.first['score'] as num) < 50) _Note(d.t('poor_fit')),
        if (missing.contains('soil_test')) _Note(d.t('no_soil_test')),
        if (missing.contains('climate')) _Note(d.t('no_climate')),
        for (final (i, c) in crops.indexed) _CropCard(d, c, i, () => _start(context, ref, d, c)),
        if (tips.isNotEmpty)
          Panel(
            color: const Color(0xFFF1EAD8),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [Expanded(child: Text(d.t('improve_soil'), style: context.text.titleMedium)), SpeakButton(tips.map((t) => d.t('t.$t')).join(' '), compact: true)]),
              for (final t in tips) Padding(padding: const EdgeInsets.only(top: 8), child: Text('• ${d.t('t.$t')}', style: context.text.bodyLarge)),
            ]),
          ),
      ]),
    );
  }

  Future<void> _start(BuildContext context, WidgetRef ref, AppData d, Doc c) async {
    final now = DateTime.now();
    final date = await showDatePicker(
        context: context, helpText: '${d.t('c.${c['crop']}')} · ${d.t('sowing_date')}', confirmText: d.t('start_crop'), cancelText: d.t('cancel'),
        initialDate: now, firstDate: now.subtract(const Duration(days: 365)), lastDate: now.add(const Duration(days: 90)));
    if (date == null) return;
    await ref.read(appProvider.notifier).saveCycle({'plot_id': plotId, 'crop': c['crop'], 'sowing_date': isoDate(date)});
    if (context.mounted) Navigator.pop(context);
  }
}

class _Note extends StatelessWidget {
  const _Note(this.text);
  final String text;
  @override
  Widget build(BuildContext context) => Panel(
      color: const Color(0xFFFFF4DF),
      child: Row(children: [const Icon(Icons.info_outline, color: amber), const SizedBox(width: 12), Expanded(child: Text(text, style: context.text.bodyMedium))]));
}

class _CropCard extends StatelessWidget {
  const _CropCard(this.d, this.c, this.rank, this.onStart);
  final AppData d;
  final Doc c;
  final int rank;
  final VoidCallback onStart;
  @override
  Widget build(BuildContext context) {
    final good = c['good'] as List, weak = c['weak'] as List, y = c['yield_kg_acre'] as List;
    final name = d.t('c.${c['crop']}');
    final why = [if (good.isNotEmpty) d.t('good_for', {'x': _factors(d, good)}), if (weak.isNotEmpty) d.t('weak_for', {'x': _factors(d, weak)})];
    final facts = [
      d.t('days', {'n': c['days']}), d.t('water_need', {'n': c['water_mm']}),
      d.t('yield', {'a': (y[0] as num).round(), 'b': (y[1] as num).round()}), d.t('cost.${c['cost']}'),
    ];
    return Panel(
      edge: rank == 0 ? green : null,
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Text(cropIcons[c['crop']] ?? '🌱', style: const TextStyle(fontSize: 40)),
          const SizedBox(width: 12),
          Expanded(child: Text(name, style: context.text.titleLarge)),
          Text('${c['score']}%', style: context.text.titleLarge?.copyWith(color: (c['score'] as num) >= 70 ? green : amber)),
          SpeakButton('$name. ${why.join('. ')}. ${facts.join('. ')}', compact: true),
        ]),
        const SizedBox(height: 8),
        for (final w in why) Text(w, style: context.text.bodyLarge),
        const SizedBox(height: 8),
        Text(facts.join('  ·  ')),
        const SizedBox(height: 12),
        FilledButton(onPressed: onStart, child: Text(d.t('start_crop'))),
      ]),
    );
  }
}
