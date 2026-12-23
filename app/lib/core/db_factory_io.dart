import 'package:sqflite/sqflite.dart';

DatabaseFactory get platformFactory => databaseFactory;
Future<String> dbPath() async => '${await getDatabasesPath()}/farm.db';
