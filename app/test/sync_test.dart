import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:smart_farming/core/local_db.dart';
import 'package:smart_farming/core/sync.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

void main() {
  sqfliteFfiInit();
  late LocalDb db;
  late List<String> calls;
  late int Function(http.Request) status;

  SyncEngine engine() => SyncEngine(db, client: MockClient((r) async {
        final code = status(r);
        if (code == 0) throw http.ClientException('no signal');
        if (r.method == 'PUT') calls.add(r.url.path);
        final body = r.url.path == '/v1/sync'
            ? {'plots': [{'id': 'p1', 'name': 'server'}], 'soil': [], 'cycles': [], 'scans': [], 'ai': 'ok'}
            : {'crops': []};
        return http.Response(jsonEncode(body), code);
      }));

  Future<void> plot(String name) => db.saveAndQueue('plot', {'id': 'p1', 'name': name}, kind: 'plots', body: {'name': name});

  setUp(() async {
    db = await LocalDb.open(inMemoryDatabasePath, factory: databaseFactoryFfiNoIsolate);
    calls = [];
    status = (_) => 200;
    await db.set('secret', 'x' * 48);
    await db.saveAndQueue('farmer', {'id': 'f1', 'name': 'Ravi'}, kind: 'farmer', body: {'id': 'f1', 'name': 'Ravi'});
  });
  tearDown(() => db.close());

  test('work done offline is kept, then sent in order once', () async {
    status = (_) => 0;
    await plot('a');
    await db.saveAndQueue('cycle', {'id': 'c1'}, kind: 'cycles', body: {'plot_id': 'p1'});
    await db.saveAndQueue('scan', {'id': 's1'}, kind: 'scan_photo', body: {'cycle_id': 'c1'}, photo: Uint8List.fromList([1, 2]));
    await plot('renamed'); // editing keeps the field ahead of its crop
    expect((await engine().run()).online, isFalse);
    expect(await db.outbox(), hasLength(4));
    status = (_) => 200;
    expect((await engine().run()).online, isTrue);
    expect(calls, ['/v1/farmer', '/v1/plots/p1', '/v1/cycles/c1', '/v1/scans/s1']);
    await engine().run();
    expect(calls, hasLength(4));
  });

  test('an edit made during upload is not lost', () async {
    await plot('old');
    final sent = (await db.outbox()).last;
    await plot('new');
    await db.done(sent);
    expect((await db.outbox()).last.body['name'], 'new');
    await db.merge('plot', [{'id': 'p1', 'name': 'server'}]);
    expect((await db.docs('plot')).single['name'], 'new');
  });

  test('a refused record does not block the rest', () async {
    await plot('a');
    await db.saveAndQueue('cycle', {'id': 'c1'}, kind: 'cycles', body: {});
    status = (r) => r.url.path == '/v1/plots/p1' ? 422 : 200;
    await engine().run();
    final left = await db.outbox();
    expect(left.single.id, 'p1');
    expect(left.single.failed, isTrue);
    expect(calls.last, '/v1/cycles/c1');
  });

  test('a server error keeps everything queued', () async {
    status = (_) => 503;
    expect((await engine().run()).online, isFalse);
    expect((await db.outbox()).single.failed, isFalse);
  });
}
