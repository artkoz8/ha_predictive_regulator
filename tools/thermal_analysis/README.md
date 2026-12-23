# thermal_analysis

Repeatable analysis of how the current zone regulator (thermostat + valve automations in Home
Assistant) keeps the room temperatures: statistics, valve cycles, inertia, weather and solar
gains, a fireplace event, occupancy signatures and floor mass protection.

Standard library Python only. Nothing about a particular installation is in the code: entity
ids, zones, tolerances, period boundaries, manually labelled events, weather coordinates and
the time zone come from `analysis_config.json` in the data directory.

## Data directory

| file | content | produced by |
|---|---|---|
| `analysis_config.json` | configuration (below) | by hand |
| history (`files.history`, e.g. `historia_ha.txt.gz`) | HA state history and hourly statistics, plain text or gzip | `export_history.js` |
| `files.weather_forecast` (e.g. `pogoda.csv`) | Open-Meteo forecast API with `past_days`, hourly, UTC | `fetch_weather.py` |
| `files.weather_archive` (e.g. `pogoda_archive.csv`) | Open-Meteo archive (reanalysis), hourly, UTC | `fetch_weather.py` |

History format, one record per line:

```
entity_id|epoch_utc|state
entity_id|epoch_utc|state|a1,a2,...          (attribute entities; order = export.attributes)
STAT:statistic_id|epoch_utc_hour_start|mean,min,max
```

For climate entities attribute 1 (`temperature`) is the setpoint; for the weather entity
attribute 1 is the outdoor temperature, attribute 4 cloud cover, attribute 5 wind speed.

## Repeating the analysis on new data

1. Copy the previous data directory (or create a new one) with `analysis_config.json`.
2. Set `export.start`/`export.statistics_start` (and `export.end`, or `null` for now).
3. History: open Home Assistant in the browser, paste the `export` object from
   `analysis_config.json` into `CONFIG` at the top of `export_history.js`, paste the whole
   file into the developer tools console. The browser saves `export.file_name`; move it into
   the data directory. The script only reads (two WebSocket queries over the existing session).
4. Weather (needs internet, GET only):
   `python3 fetch_weather.py --data-dir DATA` (check the URLs first with `--dry-run`).
5. Update the manual labels in `analysis_config.json`: `periods`, `events.fireplace_windows`
   (use the times detected by `a5_fireplace.py`), `analysis.fireplace_detection.baseline_window`
   and the `review_checks` section (event-specific; remove subsections that do not apply).
6. Run all scripts and compare with the earlier results:

```
python3 run_all.py --data-dir DATA --out-dir RESULTS
python3 compare.py OLD_RESULTS RESULTS --out RESULTS/comparison.md
```

In this repository tests and scripts run in Docker, not on the host, for example:

```
cd <repo>
WORKDIR_HOST=$PWD docker compose -f docker-compose.yaml run --rm ha-env \
  python3 tools/thermal_analysis/run_all.py \
  --data-dir docs/analizy/2026-11-13-praca-obecnego-regulatora/dane \
  --out-dir docs/analizy/2026-11-13-praca-obecnego-regulatora/wyniki
```

## Scripts

All analysis scripts take `--data-dir DIR`, optional `--config FILE` (default
`DIR/analysis_config.json`) and optional `--out-dir DIR`. Without `--out-dir` the report goes
to stdout; with it the report is written to `OUT/<name>.txt` together with
`OUT/<name>.metrics.json` (key indicators for `compare.py`).

| script | what it computes |
|---|---|
| `a0_hourly_overview.py` | hourly table: T, RH, smoothed dT/dt, valve share per zone, outdoor weather (TSV) |
| `a1_statistics.py` | temperature statistics per zone and period, time outside the setpoint band |
| `a2_valve_cycles.py` | valve ON/OFF intervals, cause flag of each opening, mass-protection activations |
| `a3_derivatives_inertia.py` | rates of heating/cooling, response delay after a valve opening, night rates |
| `a4_weather.py` | weather source agreement, solar gains, morning spike, night cooling, hourly regression |
| `a5_fireplace.py` | detection of a non-solar warming event and its course and decay |
| `a6_occupancy.py` | warming episodes without sun/heating, humidity excess, airing, presence activity |
| `a7_long_term_stats.py` | stale readings, non-solar jumps and daily regression from hourly statistics |
| `a8_mass_protection.py` | conditions at mass-protection and periodic openings, heat delivered above the band |
| `a9_sensors.py` | sensor recording intervals and resolution |
| `a10_review_checks.py` | event-specific checks driven by `review_checks` |
| `run_all.py` | runs a0..a10 |
| `compare.py` | Markdown table of key indicators: old run vs new run, with differences |
| `fetch_weather.py` | downloads (or converts saved) Open-Meteo responses into the weather CSV files |
| `export_history.js` | browser console snippet exporting the history file from Home Assistant |
| `common.py` | loaders, time handling, interpolation, smoothing, statistics |

Method summary: event series are put on a 1-minute grid with linear interpolation (gaps over
60 min stay empty); the smoothed derivative is a centered least-squares slope over +/-15 min
in degC/h; weather radiation is the mean over the preceding hour (Open-Meteo convention).

## Configuration (`analysis_config.json`)

| key | meaning |
|---|---|
| `files` | names of the history file, the two weather CSV files and the regulator configuration extract |
| `time.timezone` | IANA time zone for local times (or `time.utc_offset_hours` for a fixed offset) |
| `weather` | latitude/longitude (rounded locality coordinates), `forecast_past_days`, `archive_start`, hourly variables |
| `periods.before` / `periods.full` | comparison period and the period of the current regulator (`full.end: null` = end of data) |
| `control` | `band_c` (comfort band around the setpoint), `cold_tolerance_c` (thermostat ON threshold) |
| `zones.<name>` | entity ids per zone (temperature, humidity, valve, climate, derivative sensors, control flags) and mass-protection thresholds |
| `roles` | which zone plays which part: `fireplace_zone`, `occupancy_zone`, `reference_zone`, `morning_zone`, `daytime_valve_zone` |
| `weather_entity`, `presence_sensors`, `other_signals` | further entity ids |
| `events.fireplace_windows` | manually labelled fireplace windows excluded from the statistics; `fireplace_exclusion_margin_before_h` widens them where a lagged effect matters |
| `analysis` | method parameters per topic (night hours, windows, detection thresholds) |
| `review_checks` | event-specific checks for `a10_review_checks.py` |
| `export` | parameters for `export_history.js` |

Times without an offset (`"2026-11-11 17:00"`) are local; times with `Z` are UTC.

## Notes

- Local time uses the configured time zone. The first version of these scripts used a fixed
  UTC+1; with `time.timezone` October times (summer time) are shown one hour later than in
  that version. All other numbers are the same.
- `a4_weather.py` part 2 flags fireplace days but keeps them in the correlations, as the
  original analysis did.
- `export_history.js` writes whole seconds rounded down and statistics rounded to 3 decimals.
