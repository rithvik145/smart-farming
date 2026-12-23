import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:smart_farming/core/app_state.dart';
import 'package:smart_farming/core/strings.dart';
import 'package:smart_farming/main.dart';
import 'package:smart_farming/screens/crops.dart';
import 'package:smart_farming/screens/field.dart';
import 'package:smart_farming/screens/onboarding.dart';
import 'package:smart_farming/screens/plot_form.dart';
import 'package:smart_farming/screens/scan.dart';
import 'package:smart_farming/screens/soil.dart';

final png = base64Decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==');

/// Shows fixed data and never touches the phone's database or the network.
class FakeApp extends AppNotifier {
  FakeApp(this.data);
  final AppData data;
  @override
  Future<AppData> build() async => data;
  @override
  Future<void> sync() async {}
}

void main() {
  final fix = jsonDecode(File('test/fixture.json').readAsStringSync()) as Map<String, dynamic>;
  final now = DateTime.now().toUtc().toIso8601String();
  AppData data(String lang, String size, String theme) => AppData(
        lang: lang, size: size, theme: theme, farmer: const {'id': 'f', 'name': 'Ravi'},
        plots: [for (final (i, n) in ['Tomato field', 'Mango field', 'Empty field'].indexed) {'id': 'p$i', 'name': n, 'lat': 17.4, 'lon': 78.5, 'area_acres': 2, 'water': 'borewell', 'season': 'rabi', 'soil_type': 'red'}],
        soils: [{'id': 's', 'plot_id': 'p0', 'source': 'manual', 'values': {'ph': 5.2, 'n': 188, 'p': 8.6, 'k': 164, 'oc': 0.42}, 'confirmed': true, 'status': 'ready', 'created_at': now}],
        cycles: [
          {'id': 'c0', 'plot_id': 'p0', 'crop': 'tomato', 'sowing_date': '2026-11-08', 'active': true},
          {'id': 'c1', 'plot_id': 'p1', 'crop': 'mango', 'sowing_date': '2026-06-08', 'active': true},
        ],
        scans: [
          {'id': 'x0', 'cycle_id': 'c0', 'status': 'done', 'taken_at': now, 'treatment': fix['treatment'], 'result': {'issue': 'blight', 'severity': 'moderate', 'confidence': 82, 'symptoms': 'Brown rings on the lower leaves.', 'trend': 'worsening', 'ask_kvk': false}},
          {'id': 'x1', 'cycle_id': 'c0', 'status': 'queued', 'taken_at': now},
        ],
        recs: {'p2': fix['rec'] as Map<String, dynamic>},
        advice: {'c0': fix['advice']['tomato'] as Map<String, dynamic>, 'c1': fix['advice']['mango'] as Map<String, dynamic>},
      );

  Future<void> open(WidgetTester t, AppData d, Widget? screen) async {
    await t.pumpWidget(ProviderScope(key: UniqueKey(), overrides: [
      appProvider.overrideWith(() => FakeApp(d)),
      dbProvider.overrideWith((_) => throw StateError('no database in this test')),
      photoProvider.overrideWith((ref, id) async => Uint8List.fromList(png)),
    ], child: const FarmApp()));
    await t.pump();
    await t.pump(const Duration(milliseconds: 50));
    if (screen != null) {
      Navigator.of(t.element(find.byType(Scaffold).first)).push(MaterialPageRoute<void>(builder: (_) => screen));
      await t.pump();
      await t.pump(const Duration(seconds: 1));
    }
  }

  Future<void> scrollThrough(WidgetTester t) async {
    for (var i = 0; i < 12; i++) {
      final list = find.byType(ListView).hitTestable();
      if (list.evaluate().isEmpty) return;
      await t.drag(list.first, const Offset(0, -600));
      await t.pump(const Duration(milliseconds: 100));
    }
  }

  setUpAll(initializeDateFormatting);

  final screens = <String, Widget?>{
    'home': null, 'tomato field': const FieldScreen('p0'), 'mango field': const FieldScreen('p1'), 'empty field': const FieldScreen('p2'),
    'crops': const CropsScreen('p2'), 'add field': const PlotForm(), 'soil form': const SoilForm('p0'), 'scan': const ScanScreen('x0'), 'settings': const SettingsScreen(),
  };
  for (final e in screens.entries) {
    testWidgets('${e.key} fits a small phone in every language, theme and text size', (t) async {
      t.view.physicalSize = const Size(360, 720);
      t.view.devicePixelRatio = 1;
      addTearDown(t.view.reset);
      for (final lang in languages.keys) {
        for (final (size, theme) in [('s', 'light'), ('x', 'dark')]) {
          await open(t, data(lang, size, theme), e.value);
          await scrollThrough(t);
          expect(t.takeException(), isNull, reason: '${e.key} $lang $size $theme');
        }
      }
    });
  }

  testWidgets('crop groups and search', (t) async {
    await open(t, data('en', 'm', 'light'), const CropsScreen('p2'));
    await t.tap(find.textContaining('Fruits'));
    await t.pump();
    await t.enterText(find.byType(TextField), 'आम');
    await t.pump();
    await t.drag(find.byType(ListView).hitTestable().first, const Offset(0, -300));
    await t.pump();
    expect(find.text('Mango'), findsOneWidget);
  });
}
