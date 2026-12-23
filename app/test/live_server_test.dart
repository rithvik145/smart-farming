// Runs the app's own storage and sync against a real server:
//   flutter test --dart-define=LIVE=http://127.0.0.1:8000 test/live_server_test.dart
import 'package:flutter_test/flutter_test.dart';
import 'package:smart_farming/core/local_db.dart';
import 'package:smart_farming/core/sync.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';
import 'package:uuid/uuid.dart';

const live = String.fromEnvironment('LIVE');

void main() {
  test('a new farmer, field, soil test and crop reach the server and advice comes back', () async {
    sqfliteFfiInit();
    final db = await LocalDb.open(inMemoryDatabasePath, factory: databaseFactoryFfiNoIsolate);
    addTearDown(db.close);
    String id() => const Uuid().v4();
    final farmer = {'id': id(), 'name': 'Test farmer', 'phone': null, 'language': 'te'}, plot = id(), cycle = id();
    await db.set('server', 'http://127.0.0.1:9'); // nobody there: the phone is offline
    await db.set('secret', id().replaceAll('-', '') * 2);
    await db.saveAndQueue('farmer', farmer, kind: 'farmer', body: farmer);
    final p = {'name': 'Mango land', 'lat': 17.4, 'lon': 78.5, 'area_acres': 2.0, 'soil_type': 'red', 'water': 'borewell', 'season': 'rabi'};
    await db.saveAndQueue('plot', {...p, 'id': plot}, kind: 'plots', body: p);
    final soil = {'plot_id': plot, 'source': 'manual', 'values': {'ph': 6.5, 'n': 250.0, 'p': 15.0, 'k': 200.0}, 'created_at': DateTime.now().toUtc().toIso8601String()};
    final soilId = id();
    await db.saveAndQueue('soil', {...soil, 'id': soilId}, kind: 'soil', body: soil);
    final c = {'plot_id': plot, 'crop': 'mango', 'sowing_date': '2025-07-01', 'last_irrigated': null, 'active': true};
    await db.saveAndQueue('cycle', {...c, 'id': cycle}, kind: 'cycles', body: c);
    final engine = SyncEngine(db);
    expect((await engine.run()).online, isFalse);
    expect(await db.outbox(), hasLength(4));

    await db.set('server', live); // the connection returns
    expect((await engine.run()).online, isTrue);
    expect(await db.outbox(), isEmpty);
    final rec = (await db.docs('rec')).single, advice = (await db.docs('advice')).single;
    final groups = rec['groups'] as Map;
    final n = groups.values.fold<int>(0, (a, l) => a + (l as List).length) + (rec['off_season'] as List).length;
    expect(n, greaterThanOrEqualTo(115));
    expect(rec['missing'], isEmpty, reason: 'soil test and climate were both used');
    expect(advice['stage']['stage'], 'establishing');
    // ignore: avoid_print
    print('best: ${[for (final c in rec['crops']) '${c['crop']} ${c['score']}']}; advice: ${[for (final i in advice['items']) i['code']]}');
  }, skip: live.isEmpty ? 'needs --dart-define=LIVE=<server>' : false, timeout: const Timeout(Duration(minutes: 2)));
}
