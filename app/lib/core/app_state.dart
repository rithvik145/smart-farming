import 'dart:async';
import 'dart:math';
import 'dart:typed_data';

import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:uuid/uuid.dart';

import 'local_db.dart';
import 'strings.dart' as s;
import 'sync.dart';

final dbProvider = Provider<LocalDb>((_) => throw UnimplementedError('set in main'));
final syncProvider = Provider<SyncEngine>((ref) => SyncEngine(ref.watch(dbProvider)));
final appProvider = AsyncNotifierProvider<AppNotifier, AppData>(AppNotifier.new);
final photoProvider = FutureProvider.family<Uint8List?, String>((ref, id) => ref.watch(dbProvider).photo(id));

String isoDate(DateTime d) => d.toIso8601String().substring(0, 10);

/// Everything the screens show, read from the phone's own database.
class AppData {
  const AppData({
    this.lang, this.farmer, this.plots = const [], this.soils = const [], this.cycles = const [], this.scans = const [],
    this.recs = const {}, this.advice = const {}, this.waiting = const {}, this.failed = 0, this.online = true,
    this.syncing = false, this.ai = 'unknown', this.server = defaultServer,
    this.theme = 'auto', this.size = 'm',
  });
  final String? lang;
  final Doc? farmer;
  final List<Doc> plots, soils, cycles, scans;
  final Map<String, Doc> recs, advice;
  final Set<String> waiting;
  final int failed;
  final bool online, syncing;
  final String ai, server, theme, size;

  String t(String key, [Map<String, Object?> args = const {}]) => s.tr(lang ?? 'en', key, args);

  Doc? plot(String id) => plots.where((p) => p['id'] == id).firstOrNull;
  Doc? activeCycle(String plotId) => cycles.where((c) => c['plot_id'] == plotId && c['active'] == true).lastOrNull;

  /// Newest first.
  List<Doc> scansOf(String cycleId) => scans.where((x) => x['cycle_id'] == cycleId).toList()
    ..sort((a, b) => DateTime.parse('${b['taken_at']}').compareTo(DateTime.parse('${a['taken_at']}')));
  List<Doc> soilsOf(String plotId) => soils.where((x) => x['plot_id'] == plotId).toList()
    ..sort((a, b) => DateTime.parse('${b['created_at']}').compareTo(DateTime.parse('${a['created_at']}')));

  bool get analysing => [...soils, ...scans].any((x) => x['status'] == 'queued' || x['status'] == 'working');

  AppData copy({bool? online, bool? syncing, String? ai}) => AppData(
      lang: lang, farmer: farmer, plots: plots, soils: soils, cycles: cycles, scans: scans, recs: recs, advice: advice,
      waiting: waiting, failed: failed, server: server, theme: theme, size: size,
      online: online ?? this.online, syncing: syncing ?? this.syncing, ai: ai ?? this.ai);
}

class AppNotifier extends AsyncNotifier<AppData> {
  LocalDb get _db => ref.read(dbProvider);
  static const _uuid = Uuid();
  Timer? _timer;
  bool _again = false;

  @override
  Future<AppData> build() async {
    final sub = Connectivity().onConnectivityChanged.listen((r) {
      if (!r.contains(ConnectivityResult.none)) sync();
    }, onError: (_) {});
    ref.onDispose(() {
      sub.cancel();
      _timer?.cancel();
    });
    Future.microtask(sync);
    return _load(const AppData());
  }

  Future<AppData> _load(AppData old) async {
    final out = await _db.outbox();
    Map<String, Doc> byId(List<Doc> l) => {for (final d in l) d['id'] as String: d};
    return AppData(
      lang: await _db.get('lang'), server: await _db.get('server') ?? defaultServer,
      theme: await _db.get('theme') ?? 'auto', size: await _db.get('size') ?? 'm',
      farmer: (await _db.docs('farmer')).firstOrNull,
      plots: await _db.docs('plot'), soils: await _db.docs('soil'), cycles: await _db.docs('cycle'), scans: await _db.docs('scan'),
      recs: byId(await _db.docs('rec')), advice: byId(await _db.docs('advice')),
      waiting: {for (final o in out) if (!o.failed) o.id}, failed: out.where((o) => o.failed).length,
      online: old.online, syncing: old.syncing, ai: old.ai,
    );
  }

  Future<void> _reload() async {
    final data = await _load(state.value ?? const AppData());
    if (ref.mounted) state = AsyncData(data);
  }

  Future<void> sync() async {
    final now = state.value;
    if (now == null || now.farmer == null) return;
    if (now.syncing) {
      _again = true; // something changed during a sync; go once more
      return;
    }
    _timer?.cancel();
    state = AsyncData(now.copy(syncing: true));
    SyncResult r;
    try {
      r = await ref.read(syncProvider).run();
    } catch (_) {
      r = const SyncResult(online: false);
    }
    if (!ref.mounted) return;
    state = AsyncData((await _load(state.value!)).copy(online: r.online, syncing: false, ai: r.ai));
    final d = state.value!;
    if (_again) {
      _again = false;
      unawaited(sync());
    } else if (d.analysing && d.online) {
      _timer = Timer(Duration(seconds: d.ai == 'not_configured' ? 60 : 6), sync);
    } else if (!d.online || d.waiting.isNotEmpty) {
      _timer = Timer(const Duration(seconds: 30), sync);
    }
  }

  Future<void> _save(String type, Doc doc, {required String kind, required Doc body, Uint8List? photo}) async {
    await _db.saveAndQueue(type, doc, kind: kind, body: body, photo: photo);
    await _reload();
    unawaited(sync());
  }

  Future<void> setLanguage(String lang) async {
    await _db.set('lang', lang);
    final f = state.value?.farmer;
    if (f != null) return _save('farmer', {...f, 'language': lang}, kind: 'farmer', body: {...f, 'language': lang});
    await _reload();
  }

  /// Screen colour ('theme') or text size ('size').
  Future<void> setLook(String key, String value) async {
    await _db.set(key, value);
    await _reload();
  }

  Future<void> setServer(String url) async {
    await _db.set('server', url.trim().replaceAll(RegExp(r'/+$'), ''));
    await _reload();
    unawaited(sync());
  }

  Future<void> retryFailed() async {
    await _db.retryFailed();
    await _reload();
    unawaited(sync());
  }

  Future<void> register(String name, String phone) async {
    final r = Random.secure();
    await _db.set('secret', List.generate(48, (_) => r.nextInt(16).toRadixString(16)).join());
    final f = {'id': _uuid.v4(), 'name': name, 'phone': phone.isEmpty ? null : phone, 'language': state.value!.lang};
    await _save('farmer', f, kind: 'farmer', body: f);
  }

  Future<void> savePlot(Doc p) {
    final doc = {...p, 'id': p['id'] ?? _uuid.v4()};
    return _save('plot', doc, kind: 'plots', body: {...doc}..remove('id'));
  }

  /// Values typed or checked by the farmer. [report] is the photographed card being confirmed, if any.
  Future<void> saveSoil(String plotId, Map<String, double> values, {Doc? report}) {
    final at = report?['created_at'] ?? DateTime.now().toUtc().toIso8601String();
    final source = report?['source'] ?? 'manual';
    final body = {'plot_id': plotId, 'source': source, 'values': values, 'created_at': at};
    return _save('soil', {...?report, ...body, 'id': report?['id'] ?? _uuid.v4(), 'confirmed': true, 'status': 'ready', 'error': null},
        kind: 'soil', body: body);
  }

  Future<void> addSoilPhoto(String plotId, String source, Uint8List photo) {
    final body = {'plot_id': plotId, 'source': source, 'created_at': DateTime.now().toUtc().toIso8601String()};
    return _save('soil', {...body, 'id': _uuid.v4(), 'values': {}, 'confirmed': false, 'status': 'queued'},
        kind: 'soil_photo', body: body, photo: photo);
  }

  Future<void> saveCycle(Doc c) {
    final doc = {'last_irrigated': null, 'active': true, ...c, 'id': c['id'] ?? _uuid.v4()};
    return _save('cycle', doc, kind: 'cycles', body: {...doc}..remove('id'));
  }

  Future<void> addScan(String cycleId, Uint8List photo) {
    final body = {'cycle_id': cycleId, 'taken_at': DateTime.now().toUtc().toIso8601String()};
    return _save('scan', {...body, 'id': _uuid.v4(), 'status': 'queued'}, kind: 'scan_photo', body: body, photo: photo);
  }
}
