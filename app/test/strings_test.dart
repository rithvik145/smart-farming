import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:smart_farming/core/strings.dart';

void main() {
  test('every text exists in all four languages with the same blanks', () {
    final blank = RegExp(r'\{\w+\}');
    strings.forEach((key, row) {
      expect(row.length, 4, reason: key);
      final want = blank.allMatches(row[0]).map((m) => m[0]).toSet();
      for (final t in row) {
        expect(t.trim(), isNotEmpty, reason: key);
        expect(blank.allMatches(t).map((m) => m[0]).toSet(), want, reason: '$key: $t');
      }
    });
  });

  test('every code the server can send has a text', () {
    String src(String f) => File('../server/app/$f').readAsStringSync();
    final agro = src('agronomy.py'), table = src('crops.py'), adv = src('advisory.py'), rec = src('recommend.py');
    Iterable<String> find(String s, String re) => RegExp(re).allMatches(s).map((m) => m[1]!);
    final keys = {
      ...find(table, r'"(\w+)": [AP]\(').map((c) => 'c.$c'),
      ...find(agro, r'"(\w+)": \{"organic"').map((i) => 'i.$i'),
      for (final l in find(agro, r'"organic": \[([^\]]+)\]')) ...find(l, r'"(\w+)"').map((o) => 'o.$o'),
      ...find(adv, r'_item\("\w+", "(\w+)"').map((a) => 'a.$a'),
      ...find(rec, r'tips.append\("(\w+)"').map((t) => 't.$t'),
    };
    expect(keys.length, greaterThan(170));
    expect(keys.where((k) => !strings.containsKey(k)), isEmpty);
  });
}
