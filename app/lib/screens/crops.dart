import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/app_state.dart';
import '../core/local_db.dart';
import '../core/strings.dart';
import '../core/ui.dart';

String _factors(AppData d, List l) => l.map((f) => d.t('f.$f')).join(', ');

class CropsScreen extends ConsumerStatefulWidget {
  const CropsScreen(this.plotId, {super.key});
  final String plotId;
  @override
  ConsumerState<CropsScreen> createState() => _CropsScreenState();
}

class _CropsScreenState extends ConsumerState<CropsScreen> {
  String group = 'best', query = '';
  final search = TextEditingController();

  @override
  void dispose() {
    search.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final d = ref.watch(appProvider).requireValue;
    final r = d.recs[widget.plotId];
    final best = ((r?['crops'] ?? []) as List).cast<Doc>();
    final groups = ((r?['groups'] ?? {}) as Map).cast<String, dynamic>();
    final off = ((r?['off_season'] ?? []) as List).cast<Doc>();
    final all = [for (final g in groups.values) ...(g as List).cast<Doc>(), ...off];
    final q = query.trim().toLowerCase();
    final shown = q.isNotEmpty
        ? all.where((c) => (strings['c.${c['crop']}'] ?? const []).any((n) => n.toLowerCase().contains(q))).toList()
        : group == 'best'
            ? best
            : all.where((c) => c['group'] == group).toList();
    final missing = (r?['missing'] ?? []) as List, tips = (r?['tips'] ?? []) as List;
    return Scaffold(
      appBar: AppBar(title: Text(d.t('choose_crop'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        if (r == null)
          Panel(child: Column(children: [const CircularProgressIndicator(), const SizedBox(height: 16), Text(d.t('crops_wait'), style: context.text.bodyLarge, textAlign: TextAlign.center)])),
        if (best.isNotEmpty && (best.first['score'] as num) < 50) _Note(d.t('poor_fit')),
        if (missing.contains('soil_test')) _Note(d.t('no_soil_test')),
        if (missing.contains('climate')) _Note(d.t('no_climate')),
        if (all.isNotEmpty) ...[
          TextField(
            controller: search,
            decoration: InputDecoration(prefixIcon: const Icon(Icons.search), labelText: d.t('search_crop')),
            onChanged: (v) => setState(() => query = v),
          ),
          const SizedBox(height: 12),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final g in ['best', ...cropGroups])
              ChoiceChip(
                label: Text('${groupIcons[g]} ${d.t('g.$g')}'),
                selected: q.isEmpty && g == group,
                onSelected: (_) => setState(() {
                  group = g;
                  query = '';
                  search.clear();
                }),
              ),
          ]),
          const SizedBox(height: 12),
          if (shown.isEmpty) Panel(child: Text(d.t('no_crop_found'), style: context.text.bodyLarge)),
        ],
        for (final (i, c) in shown.indexed)
          if (c['score'] == null) _OffSeason(d, c) else _CropCard(d, c, q.isEmpty ? i : 1, () => _start(d, c)),
        if (tips.isNotEmpty)
          Panel(
            color: context.tip,
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [Expanded(child: Text(d.t('improve_soil'), style: context.text.titleMedium)), SpeakButton(tips.map((t) => d.t('t.$t')).join(' '), compact: true)]),
              for (final t in tips) Padding(padding: const EdgeInsets.only(top: 8), child: Text('• ${d.t('t.$t')}', style: context.text.bodyLarge)),
            ]),
          ),
      ]),
    );
  }

  Future<void> _start(AppData d, Doc c) async {
    final now = DateTime.now();
    final date = await showDatePicker(
        context: context, helpText: '${d.t('c.${c['crop']}')} · ${d.t('sowing_date')}', confirmText: d.t('start_crop'), cancelText: d.t('cancel'),
        initialDate: now, firstDate: now.subtract(Duration(days: c['perennial'] == true ? 7300 : 365)), lastDate: now.add(const Duration(days: 90)));
    if (date == null) return;
    await ref.read(appProvider.notifier).saveCycle({'plot_id': widget.plotId, 'crop': c['crop'], 'sowing_date': isoDate(date)});
    if (mounted) Navigator.pop(context);
  }
}

class _Note extends StatelessWidget {
  const _Note(this.text);
  final String text;
  @override
  Widget build(BuildContext context) => Panel(
      color: context.warn,
      child: Row(children: [Icon(Icons.info_outline, color: context.amber), const SizedBox(width: 12), Expanded(child: Text(text, style: context.text.bodyMedium))]));
}

String _seasons(AppData d, Doc c) => (c['plant_in'] as List).map((s) => d.t('season.$s')).join(', ');

class _OffSeason extends StatelessWidget {
  const _OffSeason(this.d, this.c);
  final AppData d;
  final Doc c;
  @override
  Widget build(BuildContext context) => Panel(
          child: Row(children: [
        Text(cropIcons[c['crop']] ?? '🌱', style: const TextStyle(fontSize: 40)),
        const SizedBox(width: 12),
        Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(d.t('c.${c['crop']}'), style: context.text.titleLarge),
          Text('${d.t('other_season')}\n${d.t('grow_in', {'x': _seasons(d, c)})}'),
        ])),
      ]));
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
      if (c['perennial'] == true) ...[
        d.t('first_harvest', {'n': ((c['days'] as num) / 30.4).round()}), d.t('water_year', {'n': c['water_mm']}),
        d.t('yield_year', {'a': (y[0] as num).round(), 'b': (y[1] as num).round()}), d.t('plant_in', {'x': _seasons(d, c)}),
      ] else ...[
        d.t('days', {'n': c['days']}), d.t('water_need', {'n': c['water_mm']}),
        d.t('yield', {'a': (y[0] as num).round(), 'b': (y[1] as num).round()}),
      ],
      d.t('cost.${c['cost']}'),
    ];
    return Panel(
      edge: rank == 0 ? context.leaf : null,
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Text(cropIcons[c['crop']] ?? '🌱', style: const TextStyle(fontSize: 40)),
          const SizedBox(width: 12),
          Expanded(child: Text(name, style: context.text.titleLarge)),
          Text('${c['score']}%', style: context.text.titleLarge?.copyWith(color: (c['score'] as num) >= 70 ? context.leaf : context.amber)),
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
