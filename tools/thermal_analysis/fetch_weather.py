"""Download hourly weather from Open-Meteo and write the CSV files used by the analysis.

Two sources, both for the coordinates in the configuration ('weather' section):
  forecast  https://api.open-meteo.com/v1/forecast with past_days (model 'best match')
            -> files.weather_forecast
  archive   https://archive-api.open-meteo.com/v1/archive (reanalysis) from
            weather.archive_start to today -> files.weather_archive
Only HTTP GET requests are sent; nothing but the coordinates leaves the machine.
Rows later than --until (default: the current full hour, UTC) are dropped, so the files do
not contain forecast values for the future.

Offline mode: --from-json FORECAST.json ARCHIVE.json converts saved API responses instead of
downloading (either path may be '-' to skip that source).

Usage:
  python3 fetch_weather.py --data-dir DIR [--config FILE] [--until 2026-11-13T13:00:00Z]
         [--save-raw] [--dry-run] [--from-json FORECAST.json ARCHIVE.json] [--out-dir DIR]
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c

FORECAST_URL = 'https://api.open-meteo.com/v1/forecast'
ARCHIVE_URL = 'https://archive-api.open-meteo.com/v1/archive'


def build_urls(w, today):
    base = {
        'latitude': w['latitude'], 'longitude': w['longitude'], 'hourly': ','.join(w['hourly']),
        'wind_speed_unit': 'ms', 'timezone': 'GMT',
    }
    fc = dict(base, past_days=w.get('forecast_past_days', 21), forecast_days=1)
    ar = dict(base, start_date=w['archive_start'], end_date=today.isoformat())
    return (FORECAST_URL + '?' + urllib.parse.urlencode(fc), ARCHIVE_URL + '?' + urllib.parse.urlencode(ar))


def http_get_json(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'thermal-analysis/1.0'})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def to_csv(data, out_path, columns, label, tz, until):
    """Write one Open-Meteo hourly response as CSV. Returns the number of rows written."""
    h, units = data['hourly'], data['hourly_units']
    n = 0
    with open(out_path, 'w', newline='', encoding='utf-8') as f:
        wr = csv.writer(f)
        wr.writerow(['ts_utc', 'ts_local'] + [k + '[' + units[k] + ']' for k in columns] + ['source'])
        for i, t in enumerate(h['time']):
            x = dt.datetime.fromisoformat(t).replace(tzinfo=c.UTC)
            if until and x > until:
                continue
            wr.writerow([x.strftime('%Y-%m-%dT%H:%M:%SZ'), x.astimezone(tz).strftime('%Y-%m-%d %H:%M:%S%z')] +
                        [h[k][i] for k in columns] + [label])
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--data-dir', required=True)
    ap.add_argument('--config')
    ap.add_argument('--out-dir', help='where to write the CSV files (default: --data-dir)')
    ap.add_argument('--until', help='drop rows after this UTC time (default: current full hour)')
    ap.add_argument('--save-raw', action='store_true', help='also save the raw JSON responses under DATA_DIR/raw/')
    ap.add_argument('--dry-run', action='store_true', help='print the request URLs and exit')
    ap.add_argument('--from-json', nargs=2, metavar=('FORECAST', 'ARCHIVE'), help='convert saved responses, no download')
    args = ap.parse_args()
    with open(args.config or os.path.join(args.data_dir, 'analysis_config.json'), encoding='utf-8') as f:
        cfg = json.load(f)
    an = c.Analysis(cfg, args.data_dir)
    w = cfg['weather']
    now = dt.datetime.now(c.UTC).replace(minute=0, second=0, microsecond=0)
    until = dt.datetime.fromisoformat(args.until.replace('Z', '+00:00')) if args.until else now
    out_dir = args.out_dir or args.data_dir
    os.makedirs(out_dir, exist_ok=True)
    coords = f"lat {w['latitude']} lon {w['longitude']}"
    labels = {
        'forecast': f"open-meteo forecast API, past_days={w.get('forecast_past_days', 21)} (best match, analysis/forecast); {coords}",
        'archive': f'open-meteo archive API (ERA5/ERA5-Land/IFS); {coords}',
    }
    if args.from_json:
        sources = {'forecast': args.from_json[0], 'archive': args.from_json[1]}
    else:
        urls = dict(zip(('forecast', 'archive'), build_urls(w, now.date())))
        if args.dry_run:
            print('\n'.join(urls.values()))
            return
        sources = {}
        for k, url in urls.items():
            print(f'GET {url}', file=sys.stderr)
            sources[k] = http_get_json(url)
            if args.save_raw:
                os.makedirs(os.path.join(args.data_dir, 'raw'), exist_ok=True)
                with open(os.path.join(args.data_dir, 'raw', f'openmeteo_{k}.json'), 'w', encoding='utf-8') as f:
                    json.dump(sources[k], f)
    for k, src in sources.items():
        if src == '-':
            continue
        if isinstance(src, str):
            with open(src, encoding='utf-8') as f:
                src = json.load(f)
        out = os.path.join(out_dir, os.path.basename(cfg['files']['weather_' + k]))
        n = to_csv(src, out, w['hourly'], labels[k], an.tz, until)
        print(f'{k}: {n} rows -> {out} (grid point {src.get("latitude")}, {src.get("longitude")})', file=sys.stderr)


if __name__ == '__main__':
    main()
