import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

import 'local_db.dart';

const defaultServer = String.fromEnvironment('API_URL', defaultValue: 'http://10.0.2.2:8000');

class SyncResult {
  const SyncResult({required this.online, this.ai = 'unknown'});
  final bool online;
  final String ai;
}

class _Offline implements Exception {}

/// Sends queued changes in order, then refreshes the offline cache.
/// Safe to repeat: every record keeps the id the phone gave it.
class SyncEngine {
  SyncEngine(this.db, {http.Client? client}) : _http = client ?? http.Client();
  final LocalDb db;
  final http.Client _http;
  Future<SyncResult>? _running;

  Future<SyncResult> run() => _running ??= _run().whenComplete(() => _running = null);

  Future<SyncResult> _run() async {
    final base = await db.get('server') ?? defaultServer;
    final farmer = await db.docs('farmer');
    if (farmer.isEmpty) return const SyncResult(online: true);
    final auth = {'Authorization': 'Bearer ${farmer.first['id']}.${await db.get('secret')}'};
    try {
      await _push(base, auth);
      final all = await _get('$base/v1/sync', auth) as Doc;
      for (final (type, key) in [('plot', 'plots'), ('soil', 'soil'), ('cycle', 'cycles'), ('scan', 'scans')]) {
        await db.merge(type, (all[key] as List).cast<Doc>());
      }
      await _refresh(base, auth);
      return SyncResult(online: true, ai: all['ai'] as String);
    } on _Offline {
      return const SyncResult(online: false);
    }
  }

  Future<void> _push(String base, Map<String, String> auth) async {
    for (final item in await db.outbox()) {
      if (item.failed) continue;
      final http.BaseRequest req;
      if (item.kind.endsWith('_photo')) {
        final path = item.kind == 'scan_photo' ? '/v1/scans/${item.id}' : '/v1/soil/${item.id}/image';
        final bytes = await db.photo(item.id);
        if (bytes == null) {
          await db.fail(item);
          continue;
        }
        req = http.MultipartRequest('PUT', Uri.parse('$base$path'))
          ..fields.addAll(item.body.map((k, v) => MapEntry(k, '$v')))
          ..files.add(http.MultipartFile.fromBytes('image', bytes, filename: 'photo.jpg'));
      } else {
        final path = item.kind == 'farmer' ? '/v1/farmer' : '/v1/${item.kind}/${item.id}';
        req = http.Request('PUT', Uri.parse('$base$path'))
          ..headers['Content-Type'] = 'application/json'
          ..body = jsonEncode(item.kind == 'farmer' ? {...item.body, 'secret': await db.get('secret')} : item.body);
      }
      req.headers.addAll(auth);
      final res = await _send(req, const Duration(seconds: 90));
      if (res.statusCode < 300) {
        await db.done(item);
      } else if (res.statusCode >= 500 || const {401, 408, 409, 429}.contains(res.statusCode)) {
        throw _Offline(); // try the whole queue again later
      } else {
        await db.fail(item); // the server will never accept this version; let the rest through
      }
    }
  }

  Future<void> _refresh(String base, Map<String, String> auth) async {
    for (final c in await db.docs('cycle')) {
      if (c['active'] != true) continue;
      final a = await _tryGet('$base/v1/cycles/${c['id']}/advice', auth);
      if (a != null) await db.putDoc('advice', {...a, 'id': c['id']});
    }
    for (final p in await db.docs('plot')) {
      final r = await _tryGet('$base/v1/plots/${p['id']}/recommendations', auth);
      if (r != null) await db.putDoc('rec', {...r, 'id': p['id']});
    }
  }

  Future<Doc?> _tryGet(String url, Map<String, String> auth) async {
    try {
      return await _get(url, auth) as Doc;
    } on FormatException {
      return null;
    }
  }

  Future<dynamic> _get(String url, Map<String, String> auth) async {
    final res = await _send(http.Request('GET', Uri.parse(url))..headers.addAll(auth), const Duration(seconds: 60));
    if (res.statusCode == 404) throw const FormatException('not on server');
    if (res.statusCode != 200) throw _Offline();
    return jsonDecode(utf8.decode(res.bodyBytes));
  }

  Future<http.Response> _send(http.BaseRequest req, Duration limit) async {
    try {
      return await http.Response.fromStream(await _http.send(req).timeout(limit)).timeout(limit);
    } catch (_) {
      throw _Offline();
    }
  }
}
