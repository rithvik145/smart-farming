import 'dart:convert';
import 'dart:typed_data';

import 'package:sqflite/sqflite.dart';

typedef Doc = Map<String, dynamic>;

/// One change waiting to reach the server. [rev] grows when the record is
/// edited again, so an older upload can never clear a newer edit.
class OutboxItem {
  OutboxItem(this.seq, this.kind, this.id, this.body, this.rev, this.failed);
  final int seq, rev;
  final String kind, id;
  final Doc body;
  final bool failed;
}

/// SQLite store: cached records, photos, settings and the upload queue.
class LocalDb {
  LocalDb(this._db);
  final Database _db;

  static Future<LocalDb> open(String path, {DatabaseFactory? factory}) async {
    final db = await (factory ?? databaseFactory).openDatabase(
      path,
      options: OpenDatabaseOptions(
        version: 1,
        onCreate: (db, _) async {
          await db.execute('CREATE TABLE docs(type TEXT, id TEXT, json TEXT, PRIMARY KEY(type, id))');
          await db.execute('CREATE TABLE outbox(seq INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, id TEXT, json TEXT, '
              'rev INTEGER DEFAULT 1, failed INTEGER DEFAULT 0, UNIQUE(kind, id))');
          await db.execute('CREATE TABLE photos(id TEXT PRIMARY KEY, bytes BLOB)');
          await db.execute('CREATE TABLE kv(k TEXT PRIMARY KEY, v TEXT)');
        },
      ),
    );
    return LocalDb(db);
  }

  Future<void> close() => _db.close();

  Future<String?> get(String k) async {
    final r = await _db.query('kv', where: 'k = ?', whereArgs: [k]);
    return r.isEmpty ? null : r.first['v'] as String;
  }

  Future<void> set(String k, String v) =>
      _db.insert('kv', {'k': k, 'v': v}, conflictAlgorithm: ConflictAlgorithm.replace);

  Future<List<Doc>> docs(String type) async => [
        for (final r in await _db.query('docs', where: 'type = ?', whereArgs: [type])) jsonDecode(r['json'] as String) as Doc
      ];

  Future<void> putDoc(String type, Doc doc) => _put(_db, type, doc);

  static Future<void> _put(DatabaseExecutor db, String type, Doc doc) =>
      db.insert('docs', {'type': type, 'id': doc['id'], 'json': jsonEncode(doc)}, conflictAlgorithm: ConflictAlgorithm.replace);

  /// Saves a record and queues its upload together, so neither can be lost.
  Future<void> saveAndQueue(String type, Doc doc, {required String kind, required Doc body, Uint8List? photo}) =>
      _db.transaction((t) async {
        await _put(t, type, doc);
        if (photo != null) {
          await t.insert('photos', {'id': doc['id'], 'bytes': photo}, conflictAlgorithm: ConflictAlgorithm.replace);
        }
        // Keeps its place in the queue: a field must reach the server before its crop.
        await t.rawInsert(
            'INSERT INTO outbox(kind, id, json) VALUES(?, ?, ?) '
            'ON CONFLICT(kind, id) DO UPDATE SET json = excluded.json, rev = rev + 1, failed = 0',
            [kind, doc['id'], jsonEncode(body)]);
      });

  Future<Uint8List?> photo(String id) async {
    final r = await _db.query('photos', columns: ['bytes'], where: 'id = ?', whereArgs: [id]);
    return r.isEmpty ? null : r.first['bytes'] as Uint8List;
  }

  Future<List<OutboxItem>> outbox() async => [
        for (final r in await _db.query('outbox', orderBy: 'seq'))
          OutboxItem(r['seq'] as int, r['kind'] as String, r['id'] as String, jsonDecode(r['json'] as String) as Doc,
              r['rev'] as int, r['failed'] == 1)
      ];

  Future<void> done(OutboxItem i) => _db.delete('outbox', where: 'seq = ? AND rev = ?', whereArgs: [i.seq, i.rev]);
  Future<void> fail(OutboxItem i) =>
      _db.update('outbox', {'failed': 1}, where: 'seq = ? AND rev = ?', whereArgs: [i.seq, i.rev]);
  Future<void> retryFailed() => _db.update('outbox', {'failed': 0});

  /// Takes the server's copy of each record, except those with unsent local edits.
  Future<void> merge(String type, List<Doc> rows) => _db.transaction((t) async {
        final waiting = {for (final r in await t.query('outbox', columns: ['id'])) r['id']};
        for (final d in rows) {
          if (!waiting.contains(d['id'])) await _put(t, type, d);
        }
      });
}
