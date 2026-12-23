import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:workmanager/workmanager.dart';

import 'core/app_state.dart';
import 'core/db_factory_io.dart' if (dart.library.js_interop) 'core/db_factory_web.dart';
import 'core/local_db.dart';
import 'core/strings.dart';
import 'core/sync.dart';
import 'core/ui.dart';
import 'screens/home.dart';
import 'screens/onboarding.dart';

/// Runs when Android wakes the app with a connection, even if it was closed.
@pragma('vm:entry-point')
void backgroundSync() => Workmanager().executeTask((_, _) async {
      final db = await LocalDb.open(await dbPath(), factory: platformFactory);
      return (await SyncEngine(db).run()).online;
    });

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await initializeDateFormatting();
  final db = await LocalDb.open(await dbPath(), factory: platformFactory);
  if (!kIsWeb) {
    await Workmanager().initialize(backgroundSync);
    await Workmanager().registerPeriodicTask('sync', 'sync',
        frequency: const Duration(minutes: 15),
        constraints: Constraints(networkType: NetworkType.connected),
        existingWorkPolicy: ExistingPeriodicWorkPolicy.keep);
  }
  runApp(ProviderScope(overrides: [dbProvider.overrideWithValue(db)], child: const FarmApp()));
}

class FarmApp extends ConsumerWidget {
  const FarmApp({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final data = ref.watch(appProvider).value;
    return MaterialApp(
      title: 'Smart Farming',
      debugShowCheckedModeBanner: false,
      theme: appTheme(Brightness.light),
      darkTheme: appTheme(Brightness.dark),
      themeMode: {'light': ThemeMode.light, 'dark': ThemeMode.dark}[data?.theme] ?? ThemeMode.system,
      builder: (context, child) {
        final phone = MediaQuery.textScalerOf(context).scale(1);
        return MediaQuery(
            data: MediaQuery.of(context).copyWith(textScaler: TextScaler.linear((phone * (textSizes[data?.size] ?? 1)).clamp(0.8, 1.9))), child: child!);
      },
      locale: Locale(data?.lang ?? 'en'),
      supportedLocales: [for (final l in languages.keys) Locale(l)],
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      home: data == null
          ? const Scaffold(body: Center(child: CircularProgressIndicator()))
          : data.lang == null
              ? const LanguageScreen()
              : data.farmer == null
                  ? const ProfileScreen()
                  : const HomeScreen(),
    );
  }
}
