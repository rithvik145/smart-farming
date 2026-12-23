import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:geolocator/geolocator.dart';
import 'package:latlong2/latlong.dart';

import '../core/app_state.dart';
import '../core/ui.dart';
import 'field.dart';

const soilIcons = {'black': Icons.square, 'red': Icons.landscape, 'loamy': Icons.grass, 'clay': Icons.layers, 'sandy': Icons.grain, 'unknown': Icons.help_outline};
const waterIcons = {'rainfed': Icons.cloudy_snowing, 'borewell': Icons.water, 'canal': Icons.waves, 'drip': Icons.water_drop};
const seasonIcons = {'kharif': Icons.umbrella, 'rabi': Icons.ac_unit, 'zaid': Icons.wb_sunny};

String seasonNow(DateTime d) => d.month >= 6 && d.month <= 9 ? 'kharif' : d.month >= 3 && d.month <= 5 ? 'zaid' : 'rabi';

class PlotForm extends ConsumerStatefulWidget {
  const PlotForm({super.key});
  @override
  ConsumerState<PlotForm> createState() => _PlotFormState();
}

class _PlotFormState extends ConsumerState<PlotForm> {
  final _name = TextEditingController(), _area = TextEditingController();
  String _unit = 'acres', _soil = 'unknown', _water = 'rainfed', _season = seasonNow(DateTime.now());
  LatLng? _at;
  bool _locating = false, _badName = false, _badArea = false;

  @override
  void dispose() {
    _name.dispose();
    _area.dispose();
    super.dispose();
  }

  Future<void> _gps() async {
    setState(() => _locating = true);
    try {
      var p = await Geolocator.checkPermission();
      if (p == LocationPermission.denied) p = await Geolocator.requestPermission();
      if (p == LocationPermission.denied || p == LocationPermission.deniedForever) throw Exception();
      final pos = await Geolocator.getCurrentPosition(locationSettings: const LocationSettings(timeLimit: Duration(seconds: 25)));
      if (mounted) setState(() => _at = LatLng(pos.latitude, pos.longitude));
    } catch (_) {
      if (mounted) context.toast(ref.read(appProvider).requireValue.t('gps_failed'));
    }
    if (mounted) setState(() => _locating = false);
  }

  Future<void> _save() async {
    final d = ref.read(appProvider).requireValue;
    final raw = double.tryParse(_area.text.trim().replaceAll(',', '.'));
    final acres = raw == null ? null : raw * (_unit == 'acres' ? 1 : 2.471);
    setState(() {
      _badName = _name.text.trim().isEmpty;
      _badArea = acres == null || acres <= 0 || acres > 1000;
    });
    if (_badName || _badArea) return context.toast(d.t(_badName ? 'need_name' : 'bad_number'));
    if (_at == null) return context.toast(d.t('need_location'));
    final before = {for (final p in d.plots) p['id']};
    await ref.read(appProvider.notifier).savePlot({
      'name': _name.text.trim(), 'lat': _at!.latitude, 'lon': _at!.longitude, 'area_acres': acres,
      'soil_type': _soil, 'water': _water, 'season': _season,
    });
    final added = ref.read(appProvider).requireValue.plots.firstWhere((p) => !before.contains(p['id']));
    if (mounted) Navigator.of(context).pushReplacement(MaterialPageRoute<void>(builder: (_) => FieldScreen(added['id'])));
  }

  @override
  Widget build(BuildContext context) {
    final d = ref.watch(appProvider).requireValue;
    return Scaffold(
      appBar: AppBar(title: Text(d.t('add_field'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        TextField(controller: _name, maxLength: 80, style: const TextStyle(fontSize: 20), decoration: InputDecoration(labelText: d.t('field_name'), counterText: '', errorText: _badName ? d.t('need_name') : null)),
        Padding(padding: const EdgeInsets.only(top: 20, bottom: 8), child: Text(d.t('location'), style: context.text.titleMedium)),
        Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Expanded(child: BigTile(icon: _locating ? Icons.hourglass_top : Icons.my_location, label: d.t('use_gps'), onTap: _locating ? null : _gps)),
          const SizedBox(width: 8),
          Expanded(
            child: BigTile(
                icon: Icons.map,
                label: d.t('pick_map'),
                onTap: () async {
                  final p = await context.go<LatLng>(MapPicker(start: _at));
                  if (p != null && mounted) setState(() => _at = p);
                }),
          ),
        ]),
        if (_at != null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Row(children: [
              Icon(Icons.check_circle, color: context.leaf),
              const SizedBox(width: 8),
              Text('${_at!.latitude.toStringAsFixed(4)}, ${_at!.longitude.toStringAsFixed(4)}'),
            ]),
          ),
        const SizedBox(height: 20),
        Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Expanded(child: TextField(controller: _area, style: const TextStyle(fontSize: 20), keyboardType: const TextInputType.numberWithOptions(decimal: true), decoration: InputDecoration(labelText: d.t('area'), errorText: _badArea ? d.t('bad_number') : null))),
          const SizedBox(width: 12),
          DropdownMenu<String>(
            initialSelection: _unit,
            onSelected: (v) => _unit = v ?? _unit,
            dropdownMenuEntries: [for (final u in ['acres', 'hectares']) DropdownMenuEntry(value: u, label: d.t(u))],
          ),
        ]),
        ChoiceGrid(title: d.t('water_source'), options: waterIcons, value: _water, columns: 2, label: (k) => d.t('water.$k'), onPick: (v) => setState(() => _water = v)),
        ChoiceGrid(title: d.t('season'), options: seasonIcons, value: _season, label: (k) => d.t('season.$k'), onPick: (v) => setState(() => _season = v)),
        ChoiceGrid(title: d.t('soil_type'), options: soilIcons, value: _soil, label: (k) => d.t('soil.$k'), onPick: (v) => setState(() => _soil = v)),
        const SizedBox(height: 24),
        FilledButton.icon(onPressed: _save, icon: const Icon(Icons.check), label: Text(d.t('save'))),
      ]),
    );
  }
}

class MapPicker extends ConsumerStatefulWidget {
  const MapPicker({super.key, this.start});
  final LatLng? start;
  @override
  ConsumerState<MapPicker> createState() => _MapPickerState();
}

class _MapPickerState extends ConsumerState<MapPicker> {
  late LatLng _centre = widget.start ?? const LatLng(17.4, 78.5);
  @override
  Widget build(BuildContext context) {
    final d = ref.watch(appProvider).requireValue;
    return Scaffold(
      appBar: AppBar(title: Text(d.t('pick_map'))),
      body: Column(children: [
        Padding(padding: const EdgeInsets.all(12), child: Text(d.t('map_help'), style: context.text.bodyLarge)),
        Expanded(
          child: Stack(alignment: Alignment.center, children: [
            FlutterMap(
              options: MapOptions(initialCenter: _centre, initialZoom: widget.start == null ? 7 : 16, onPositionChanged: (c, _) => _centre = c.center),
              children: [
                TileLayer(urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png', userAgentPackageName: 'app.smartfarming'),
                const SimpleAttributionWidget(source: Text('OpenStreetMap contributors')),
              ],
            ),
            IgnorePointer(child: Padding(padding: const EdgeInsets.only(bottom: 48), child: Icon(Icons.location_pin, size: 52, color: context.red))),
          ]),
        ),
        Padding(padding: const EdgeInsets.all(16), child: FilledButton(onPressed: () => Navigator.pop(context, _centre), child: Text(d.t('save')))),
      ]),
    );
  }
}
