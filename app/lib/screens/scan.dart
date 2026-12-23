import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/app_state.dart';
import '../core/local_db.dart';
import '../core/ui.dart';
import 'soil.dart';

const _sevColor = {'healthy': green, 'mild': Color(0xFF8A6D00), 'moderate': amber, 'critical': red};
const _trendIcon = {'improving': Icons.trending_up, 'stable': Icons.trending_flat, 'worsening': Icons.trending_down, 'first': Icons.flag_outlined, 'cannot_compare': Icons.question_mark};
const _trendColor = {'improving': green, 'worsening': red};

class ScanTimeline extends ConsumerWidget {
  const ScanTimeline(this.cycle, {super.key});
  final Doc cycle;
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final d = ref.watch(appProvider).requireValue;
    final scans = d.scansOf(cycle['id']);
    if (scans.isEmpty) return Panel(child: Text(d.t('no_scans'), style: context.text.bodyLarge));
    return Column(children: [for (final s in scans) _row(context, d, s)]);
  }

  Widget _row(BuildContext context, AppData d, Doc s) {
    final r = s['result'] as Map?;
    return Panel(
      onTap: r == null ? null : () => context.go<void>(ScanScreen(s['id'])),
      child: Row(children: [
        StoredPhoto(s['id'], size: 76),
        const SizedBox(width: 14),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(niceDate(d.lang, s['taken_at'])),
            if (r != null) ...[
              Text(d.t('i.${r['issue']}'), style: context.text.titleMedium),
              if (r['severity'] != null) Text(d.t('sv.${r['severity']}'), style: TextStyle(color: _sevColor[r['severity']], fontWeight: FontWeight.w700)),
              _Trend(d, r['trend']),
            ] else
              Text(s['status'] == 'failed' ? d.t('e.other') : waitingText(d, s['id'])),
          ]),
        ),
        if (r != null) const Icon(Icons.chevron_right),
      ]),
    );
  }
}

class _Trend extends StatelessWidget {
  const _Trend(this.d, this.trend);
  final AppData d;
  final String trend;
  @override
  Widget build(BuildContext context) => Row(children: [
        Icon(_trendIcon[trend], color: _trendColor[trend] ?? Colors.black54),
        const SizedBox(width: 6),
        Expanded(child: Text(d.t('tr.$trend'), style: TextStyle(fontSize: 16, color: _trendColor[trend] ?? Colors.black87))),
      ]);
}

class ScanScreen extends ConsumerWidget {
  const ScanScreen(this.id, {super.key});
  final String id;
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final d = ref.watch(appProvider).requireValue;
    final s = d.scans.firstWhere((x) => x['id'] == id);
    final r = s['result'] as Map, t = s['treatment'] as Map;
    final chem = t['chemical'] as Map?;
    final organic = [for (final o in t['organic'] as List) d.t('o.$o')];
    final chemText = chem == null ? null : d.t('chem_line', {'name': chem['name'], 'dose': chem['dose']});
    final sev = r['severity'] as String?;
    return Scaffold(
      appBar: AppBar(title: Text(niceDate(d.lang, s['taken_at']))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        StoredPhoto(id),
        const SizedBox(height: 16),
        Text(d.t('i.${r['issue']}'), style: context.text.headlineSmall?.copyWith(fontWeight: FontWeight.w800)),
        const SizedBox(height: 8),
        if (sev != null)
          Text(sev == 'healthy' ? d.t('sure', {'n': r['confidence']}) : '${d.t('sv.$sev')} · ${d.t('sure', {'n': r['confidence']})}', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w700, color: _sevColor[sev])),
        const SizedBox(height: 6),
        _Trend(d, r['trend']),
        const SizedBox(height: 12),
        Text(r['symptoms'], style: context.text.bodyLarge),
        const SizedBox(height: 16),
        SpeakButton([d.t('i.${r['issue']}'), if (sev != null) d.t('sv.$sev'), r['symptoms'], ...organic, ?chemText, if (chem != null) d.t('chem_safe'), if (t['ask_kvk'] == true) d.t('ask_kvk')].join('. ')),
        const SizedBox(height: 16),
        if (t['ask_kvk'] == true)
          Panel(color: const Color(0xFFFFF4DF), edge: amber, child: Row(children: [const Icon(Icons.support_agent, size: 34, color: amber), const SizedBox(width: 12), Expanded(child: Text(d.t('ask_kvk'), style: context.text.bodyLarge))])),
        Panel(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [const Icon(Icons.eco, color: green, size: 30), const SizedBox(width: 10), Text(d.t('organic'), style: context.text.titleMedium)]),
            for (final o in organic) Padding(padding: const EdgeInsets.only(top: 8), child: Text('• $o', style: context.text.bodyLarge)),
          ]),
        ),
        if (chem != null)
          Panel(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [const Icon(Icons.sanitizer, color: amber, size: 30), const SizedBox(width: 10), Text(d.t('chemical'), style: context.text.titleMedium)]),
              const SizedBox(height: 8),
              Text(chemText!, style: context.text.bodyLarge),
              const SizedBox(height: 8),
              Text(d.t('chem_safe'), style: const TextStyle(color: red, fontSize: 16)),
            ]),
          ),
      ]),
    );
  }
}
