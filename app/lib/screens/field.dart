import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/intl.dart';

import '../core/app_state.dart';
import '../core/local_db.dart';
import '../core/strings.dart';
import '../core/ui.dart';
import 'crops.dart';
import 'scan.dart';
import 'soil.dart';

/// One field: soil test and crop choice first, then day-to-day advice once a crop is growing.
class FieldScreen extends ConsumerWidget {
  const FieldScreen(this.plotId, {super.key});
  final String plotId;
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final d = ref.watch(appProvider).requireValue;
    final p = d.plot(plotId)!;
    final c = d.activeCycle(plotId);
    return Scaffold(
      appBar: AppBar(title: Text(p['name'])),
      body: Column(children: [
        const SyncBar(),
        Expanded(
          child: RefreshIndicator(
            onRefresh: ref.read(appProvider.notifier).sync,
            child: ListView(padding: const EdgeInsets.all(16), children: [
              if (c != null) ..._growing(context, ref, d, c),
              SoilCard(plotId),
              if (c == null)
                FilledButton.icon(onPressed: () => context.go(CropsScreen(plotId)), icon: const Icon(Icons.eco, size: 28), label: Text(d.t('choose_crop'))),
              if (c != null)
                TextButton.icon(onPressed: () => _finish(context, ref, d, c), icon: const Icon(Icons.flag), label: Text(d.t('finish_crop'))),
            ]),
          ),
        ),
      ]),
    );
  }

  Future<void> _finish(BuildContext context, WidgetRef ref, AppData d, Doc c) async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (x) => AlertDialog(content: Text(d.t('finish_ask'), style: x.text.bodyLarge), actions: [
        TextButton(onPressed: () => Navigator.pop(x, false), child: Text(d.t('cancel'))),
        TextButton(onPressed: () => Navigator.pop(x, true), child: Text(d.t('finish_crop'))),
      ]),
    );
    if (yes == true) await ref.read(appProvider.notifier).saveCycle({...c, 'active': false});
  }

  List<Widget> _growing(BuildContext context, WidgetRef ref, AppData d, Doc c) {
    final a = d.advice[c['id']];
    final stage = a?['stage'];
    final items = ((a?['items'] ?? []) as List).cast<Doc>();
    return [
      GreenBanner(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [
            Text(cropIcons[c['crop']] ?? '🌱', style: const TextStyle(fontSize: 48)),
            const SizedBox(width: 14),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(d.t('c.${c['crop']}'), style: const TextStyle(fontSize: 23, fontWeight: FontWeight.w800)),
                if (stage != null) Text(d.t('s.${stage['stage']}')),
              ]),
            ),
          ]),
          if (stage != null && (stage['age'] as num) >= 0 && stage['age'] <= stage['days']) ...[
            const SizedBox(height: 12),
            LinearProgressIndicator(
                value: ((stage['age'] as num) / (stage['days'] as num)).clamp(0.0, 1.0).toDouble(),
                minHeight: 10, borderRadius: BorderRadius.circular(5), color: Colors.white, backgroundColor: Colors.white24),
            const SizedBox(height: 6),
            Text(d.t('day_of', {'a': stage['age'], 'b': stage['days']})),
          ],
        ]),
      ),
      FilledButton.icon(
        onPressed: () async {
          if (await capture(context, ref, kind: 'scan', id: c['id']) && context.mounted) context.toast(d.t('waiting_photo'));
        },
        icon: const Icon(Icons.photo_camera, size: 30),
        label: Text(d.t('check_crop')),
      ),
      const SizedBox(height: 20),
      Row(children: [
        Expanded(child: Text(d.t('today'), style: context.text.titleLarge)),
        if (items.isNotEmpty) SpeakButton(items.map((i) => adviceText(d, i)).join(' '), compact: true),
      ]),
      const SizedBox(height: 8),
      if (a == null) Panel(child: Text(d.t('advice_wait'), style: context.text.bodyLarge)),
      if (a != null && a['date'] != isoDate(DateTime.now()))
        Panel(color: context.warn, child: Text(d.t('old_advice', {'date': niceDate(d.lang, a['date'])}))),
      for (final i in items) AdviceCard(i, cycle: c),
      if (a?['forecast'] != null) _Forecast(d, (a!['forecast'] as List).cast<Doc>()),
      const SizedBox(height: 12),
      Text(d.t('history'), style: context.text.titleLarge),
      const SizedBox(height: 8),
      ScanTimeline(c),
      const SizedBox(height: 12),
    ];
  }
}

String adviceText(AppData d, Doc i) {
  final p = (i['params'] as Map).cast<String, dynamic>();
  final args = {
    ...p,
    if (p['date'] != null) 'date': niceDate(d.lang, p['date']),
    if (p['issue'] != null) 'issue': d.t('i.${p['issue']}'),
    if (p['severity'] != null) 'severity': d.t('sv.${p['severity']}'),
    if (p['litres'] != null) 'litres': NumberFormat.decimalPattern('en_IN').format((p['litres'] as num).round()),
  };
  return [
    d.t('a.${i['code']}', args),
    if (p['hold_for_rain'] == true) d.t('hold_rain'),
    if (p['soil_based'] == false) d.t('std_dose'),
  ].join(' ');
}

class AdviceCard extends ConsumerWidget {
  const AdviceCard(this.item, {super.key, required this.cycle});
  final Doc item, cycle;
  static const _icons = {'irrigation': Icons.water_drop, 'fertilizer': Icons.compost, 'protection': Icons.shield, 'harvest': Icons.agriculture};
  static const _askWatered = {'irrigate_now', 'irrigate_on', 'check_soil_no_forecast'};
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final d = ref.watch(appProvider).requireValue;
    final urgent = item['urgent'] == true;
    final today = isoDate(DateTime.now());
    return Panel(
      edge: urgent ? context.amber : null,
      child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(_icons[item['kind']], size: 38, color: urgent ? context.amber : context.leaf),
        const SizedBox(width: 14),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(d.t('k.${item['kind']}'), style: context.text.titleMedium),
            Text(adviceText(d, item), style: context.text.bodyLarge),
            if (_askWatered.contains(item['code']) && cycle['last_irrigated'] != today)
              Padding(
                padding: const EdgeInsets.only(top: 10),
                child: OutlinedButton.icon(
                    onPressed: () => ref.read(appProvider.notifier).saveCycle({...cycle, 'last_irrigated': today}),
                    icon: const Icon(Icons.check),
                    label: Text(d.t('watered_today'))),
              ),
          ]),
        ),
      ]),
    );
  }
}

class _Forecast extends StatelessWidget {
  const _Forecast(this.d, this.days);
  final AppData d;
  final List<Doc> days;
  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(d.t('forecast'), style: context.text.titleLarge),
        const SizedBox(height: 8),
        SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: Row(children: [
            for (final x in days)
              Container(
                width: 84,
                margin: const EdgeInsets.only(right: 8, bottom: 8),
                padding: const EdgeInsets.symmetric(vertical: 10),
                decoration: BoxDecoration(color: context.card, borderRadius: BorderRadius.circular(12), border: Border.all(color: context.line)),
                child: Column(children: [
                  Text(niceDate(d.lang, x['date']), textAlign: TextAlign.center),
                  Icon((x['rain'] as num) >= 2 ? Icons.cloudy_snowing : Icons.wb_sunny, color: (x['rain'] as num) >= 2 ? Colors.blue.shade700 : Colors.orange.shade700, size: 32),
                  Text('${(x['tmax'] as num).round()}°', style: const TextStyle(fontWeight: FontWeight.w700)),
                  Text('${(x['rain'] as num).round()} mm'),
                ]),
              ),
          ]),
        ),
      ]);
}
