import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/app_state.dart';
import '../core/local_db.dart';
import '../core/strings.dart';
import '../core/ui.dart';
import 'field.dart';
import 'onboarding.dart';
import 'plot_form.dart';

class HomeScreen extends ConsumerStatefulWidget {
  const HomeScreen({super.key});
  @override
  ConsumerState<HomeScreen> createState() => _HomeState();
}

class _HomeState extends ConsumerState<HomeScreen> with WidgetsBindingObserver {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    recoverPhoto(ref);
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState s) {
    if (s == AppLifecycleState.resumed) ref.read(appProvider.notifier).sync();
  }

  @override
  Widget build(BuildContext context) {
    final d = ref.watch(appProvider).requireValue;
    return Scaffold(
      appBar: AppBar(title: Text(d.t('app')), actions: const [SettingsButton()]),
      body: Column(children: [
        const SyncBar(),
        Expanded(
          child: RefreshIndicator(
            onRefresh: ref.read(appProvider.notifier).sync,
            child: ListView(padding: const EdgeInsets.all(16), children: [
              _Greeting(d),
              if (d.plots.isEmpty)
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 48),
                  child: Column(children: [
                    Icon(Icons.grass, size: 88, color: context.leaf),
                    const SizedBox(height: 16),
                    Text(d.t('no_fields'), style: context.text.titleMedium, textAlign: TextAlign.center),
                  ]),
                ),
              if (d.plots.isNotEmpty) Padding(padding: const EdgeInsets.only(bottom: 10), child: Text(d.t('my_fields'), style: context.text.titleLarge)),
              for (final p in d.plots) _PlotCard(d, p),
              const SizedBox(height: 8),
              FilledButton.icon(onPressed: () => context.go(const PlotForm()), icon: const Icon(Icons.add, size: 30), label: Text(d.t('add_field'))),
            ]),
          ),
        ),
      ]),
    );
  }
}

class _Greeting extends StatelessWidget {
  const _Greeting(this.d);
  final AppData d;
  @override
  Widget build(BuildContext context) {
    final today = isoDate(DateTime.now());
    final w = [for (final a in d.advice.values) ...((a['forecast'] ?? []) as List)].where((x) => x['date'] == today).firstOrNull;
    return GreenBanner(
      child: Row(children: [
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(niceDate(d.lang, today)),
            Text('${d.t('hello')}, ${d.farmer?['name'] ?? ''}', style: const TextStyle(fontSize: 23, fontWeight: FontWeight.w800)),
          ]),
        ),
        if (w != null)
          Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
            Icon((w['rain'] as num) >= 2 ? Icons.cloudy_snowing : Icons.wb_sunny, size: 36, color: const Color(0xFFFFD766)),
            Text('${(w['tmax'] as num).round()}° / ${(w['tmin'] as num).round()}°', style: const TextStyle(fontWeight: FontWeight.w700)),
          ]),
      ]),
    );
  }
}

class _PlotCard extends StatelessWidget {
  const _PlotCard(this.d, this.p);
  final AppData d;
  final Doc p;
  @override
  Widget build(BuildContext context) {
    final c = d.activeCycle(p['id']);
    final stage = c == null ? null : d.advice[c['id']]?['stage'];
    final urgent = c != null && ((d.advice[c['id']]?['items'] as List?)?.any((i) => i['urgent'] == true) ?? false);
    return Panel(
      edge: urgent ? context.amber : null,
      onTap: () => context.go(FieldScreen(p['id'])),
      child: Row(children: [
        SizedBox(width: 56, child: Center(child: c == null ? Icon(Icons.grass, size: 40, color: context.earth) : Text(cropIcons[c['crop']] ?? '🌱', style: TextStyle(fontSize: 38)))),
        const SizedBox(width: 12),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(p['name'], style: context.text.titleMedium),
            Text(c == null ? d.t('choose_crop') : [d.t('c.${c['crop']}'), if (stage != null) d.t('s.${stage['stage']}')].join(' · ')),
          ]),
        ),
        if (urgent) Icon(Icons.notifications_active, color: context.amber, size: 30),
        const Icon(Icons.chevron_right, size: 30),
      ]),
    );
  }
}
