import 'package:sqflite/sqflite.dart';
import 'package:sqflite_common_ffi_web/sqflite_ffi_web.dart';

/// Browser build, used only for development and testing.
DatabaseFactory get platformFactory => databaseFactoryFfiWeb;
Future<String> dbPath() async => 'farm.db';
