"""Shared loaders and helpers for the thermal analysis of a zone heating regulator.

Standard library only. Every script in this directory imports this module and is started
through ``run()``, which parses the common command line:

    --data-dir DIR   directory with the input data and ``analysis_config.json``
    --config FILE    configuration file (default: DATA_DIR/analysis_config.json)
    --out-dir DIR    write the report (and a ``*.metrics.json`` file) there instead of stdout

Nothing about a particular installation lives in the code. Entity ids, zones, setpoint
tolerances, period boundaries, manually labelled events, weather coordinates and the time
zone all come from the configuration file (see README.md).

Conventions:
  * all times are epoch seconds UTC; "local" means the configured time zone;
  * temperature series are event series (HA records value changes only); they are put on a
    1-minute grid with linear interpolation, gaps longer than 60 min are left empty;
  * smoothed derivative = centered least-squares slope over +/-15 min, in degC/h.
"""
import argparse
import contextlib
import csv
import datetime as dt
import gzip
import json
import math
import os
import sys

UTC = dt.timezone.utc
BAD = ('unavailable', 'unknown', '')

# Method parameters (not installation facts).
GRID_STEP_S = 60
INTERP_MAX_GAP_S = 3600
SLOPE_HALF_WINDOW_S = 15 * 60


# ---------------------------------------------------------------------------------------
# Configuration and time handling
# ---------------------------------------------------------------------------------------

def _tzinfo(cfg_time):
    """tzinfo from the 'time' config section: IANA 'timezone' or fixed 'utc_offset_hours'."""
    if cfg_time.get('timezone'):
        from zoneinfo import ZoneInfo
        return ZoneInfo(cfg_time['timezone'])
    return dt.timezone(dt.timedelta(hours=float(cfg_time.get('utc_offset_hours', 0))))


class Analysis:
    """Configuration, time helpers and data loaders for one analysis run."""

    def __init__(self, cfg, data_dir):
        self.cfg = cfg
        self.data_dir = data_dir
        self.tz = _tzinfo(cfg.get('time', {}))
        self.zones = cfg['zones']
        self.roles = cfg.get('roles', {})
        self.control = cfg.get('control', {})
        self.band = float(self.control.get('band_c', 0.5))
        self.cold_tolerance = float(self.control.get('cold_tolerance_c', 0.1))
        p = cfg['periods']
        self.t_before0 = self.parse_time(p['before']['start'])
        self.t_before1 = self.parse_time(p['before']['end'])
        self.t_full0 = self.parse_time(p['full']['start'])
        self._t_full1 = self.parse_time(p['full']['end']) if p['full'].get('end') else None
        ev = cfg.get('events', {})
        self.fire_windows = [(self.parse_time(w['start']), self.parse_time(w['end']))
                             for w in ev.get('fireplace_windows', [])]
        self.fire_margin_s = int(float(ev.get('fireplace_exclusion_margin_before_h', 0)) * 3600)
        self._history = None
        self._weather = {}
        self.metrics = {}

    # --- paths -------------------------------------------------------------------------
    def path(self, key):
        return os.path.join(self.data_dir, self.cfg['files'][key])

    # --- time --------------------------------------------------------------------------
    def parse_time(self, s):
        """ISO time -> epoch. Strings without an offset ('2026-11-11 17:00') are local time."""
        d = dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
        if d.tzinfo is None:
            d = d.replace(tzinfo=self.tz)
        return int(d.timestamp())

    def to_local(self, t):
        return dt.datetime.fromtimestamp(t, UTC).astimezone(self.tz)

    def local_hour(self, t):
        return self.to_local(t).hour

    def local_date(self, t):
        return self.to_local(t).date()

    def local_epoch(self, day, h, m=0):
        """Epoch of local wall time h:m on date ``day``."""
        return int(dt.datetime(day.year, day.month, day.day, h, m, tzinfo=self.tz).timestamp())

    def local_epoch_hm(self, day, hm):
        h, m = (int(x) for x in hm.split(':'))
        return self.local_epoch(day, h, m)

    def local_days(self, t0, t1):
        """Local dates touched by [t0, t1], ascending."""
        d, last, out = self.local_date(t0), self.local_date(t1), []
        while d <= last:
            out.append(d)
            d += dt.timedelta(days=1)
        return out

    def fmt(self, t, local=True):
        if t is None:
            return '-'
        if local:
            return self.to_local(t).strftime('%Y-%m-%d %H:%M') + ' local'
        return dt.datetime.fromtimestamp(t, UTC).strftime('%Y-%m-%d %H:%M') + 'Z'

    # --- events ------------------------------------------------------------------------
    def in_fire(self, t, margin_before=False):
        """True when t lies in a configured fireplace window (optionally widened before)."""
        m = self.fire_margin_s if margin_before else 0
        return any(a - m <= t < b for a, b in self.fire_windows)

    # --- data --------------------------------------------------------------------------
    def history(self):
        if self._history is None:
            self._history = load_history(self.path('history'))
        return self._history

    @property
    def t_end(self):
        """End of the full period: configured, or the last reading of the first zone's sensor."""
        if self._t_full1 is not None:
            return self._t_full1
        states = self.history()[0]
        first = next(iter(self.zones.values()))
        return max(t for t, _ in states[first['temperature']])

    def weather(self, which):
        """which: 'forecast' or 'archive' (files.weather_forecast / files.weather_archive)."""
        if which not in self._weather:
            self._weather[which] = load_weather(self.path('weather_' + which))
        return self._weather[which]

    def setpoint_series(self, zone):
        """[(t, setpoint)] from the climate entity attribute 'temperature' (zero-order hold)."""
        attrs = self.history()[1]
        return [(t, float(a[0]) if a[0] else None) for t, s, a in attrs[self.zones[zone]['climate']]]

    def sun_position(self, t):
        w = self.cfg['weather']
        return sun_position(t, float(w['latitude']), float(w['longitude']))

    def section(self, name):
        return self.cfg.get(name, {})

    def metric(self, key, value, desc=''):
        """Record a key indicator for compare.py."""
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            value = None
        self.metrics[key] = {'value': value, 'desc': desc}


def run(doc, out_name, main):
    """Parse the common command line, run ``main(analysis)`` and route its output."""
    ap = argparse.ArgumentParser(description=(doc or '').strip().splitlines()[0] if doc else None)
    ap.add_argument('--data-dir', required=True, help='directory with the input data')
    ap.add_argument('--config', help='analysis config (default: DATA_DIR/analysis_config.json)')
    ap.add_argument('--out-dir', help='write %s and its metrics there instead of stdout' % out_name)
    args = ap.parse_args()
    cfg_path = args.config or os.path.join(args.data_dir, 'analysis_config.json')
    with open(cfg_path, encoding='utf-8') as f:
        cfg = json.load(f)
    an = Analysis(cfg, args.data_dir)
    if not args.out_dir:
        main(an)
        return
    os.makedirs(args.out_dir, exist_ok=True)
    out_path = os.path.join(args.out_dir, out_name)
    with open(out_path, 'w', encoding='utf-8') as f, contextlib.redirect_stdout(f):
        main(an)
    base = os.path.splitext(out_name)[0]
    with open(os.path.join(args.out_dir, base + '.metrics.json'), 'w', encoding='utf-8') as f:
        json.dump(an.metrics, f, indent=1, ensure_ascii=False, sort_keys=True)
    print('wrote', out_path, file=sys.stderr)


# ---------------------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------------------

def _open_text(path):
    if path.endswith('.gz'):
        return gzip.open(path, 'rt', encoding='utf-8')
    return open(path, encoding='utf-8')


def load_history(path):
    """Read the history export (plain text or .gz). Returns (states, attrs, stats).

    File format, one record per line:
      entity_id|epoch_utc|state
      entity_id|epoch_utc|state|a1,a2,...        (entities exported with attributes)
      STAT:entity_id|epoch_utc_hour_start|mean,min,max

    states[entity] = [(t, state_str)] sorted
    attrs[entity] = [(t, state_str, [attr fields])] for rows with attributes
    stats[entity] = [(t_hour_start, mean, min, max)]
    """
    states, attrs, stats = {}, {}, {}
    with _open_text(path) as f:
        for line in f:
            line = line.rstrip('\n')
            if not line:
                continue
            if line.startswith('STAT:'):
                ent, t, v = line[5:].split('|')
                vals = []
                for x in v.split(','):
                    try:
                        vals.append(float(x))
                    except ValueError:
                        vals.append(None)
                stats.setdefault(ent, []).append((int(t), *vals))
                continue
            parts = line.split('|')
            ent, t, s = parts[0], int(parts[1]), parts[2]
            states.setdefault(ent, []).append((t, s))
            if len(parts) > 3:
                attrs.setdefault(ent, []).append((t, s, parts[3].split(',')))
    for d in (states, attrs, stats):
        for k in d:
            d[k].sort(key=lambda x: x[0])
    return states, attrs, stats


NON_VALUE_COLUMNS = ('ts_utc', 'ts_local', 'zrodlo', 'source')


def load_weather(path):
    """Hourly weather CSV (fetch_weather.py format) keyed by UTC epoch of the hour."""
    out = {}
    with open(path, encoding='utf-8') as f:
        for row in csv.DictReader(f):
            t = int(dt.datetime.strptime(row['ts_utc'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=UTC).timestamp())
            rec = {}
            for k, v in row.items():
                if k in NON_VALUE_COLUMNS:
                    continue
                key = k.split('[')[0]
                try:
                    rec[key] = float(v)
                except (TypeError, ValueError):
                    rec[key] = None
            out[t] = rec
    return out


RAD_KEYS = ('shortwave_radiation', 'direct_radiation', 'diffuse_radiation', 'direct_normal_irradiance', 'precipitation')


def wx_at(wx, t, key):
    """Weather value valid at time t.

    Open-Meteo radiation and precipitation are means/sums over the PRECEDING hour, so the
    value for [h, h+1) is stored under h+1. Instantaneous variables are linearly
    interpolated between full hours.
    """
    h = t - t % 3600
    if key in RAD_KEYS:
        r = wx.get(h + 3600)
        return r.get(key) if r else None
    a, b = wx.get(h), wx.get(h + 3600)
    if not a or a.get(key) is None:
        return None
    if not b or b.get(key) is None:
        return a.get(key)
    f = (t - h) / 3600
    return a[key] + (b[key] - a[key]) * f


# ---------------------------------------------------------------------------------------
# Series helpers
# ---------------------------------------------------------------------------------------

def numeric(series):
    """[(t, float or None)]; None marks unavailable/unknown."""
    out = []
    for t, s in series:
        try:
            out.append((t, float(s)))
        except ValueError:
            out.append((t, None))
    return out


def step_value(series, t):
    """Last state at or before t (zero-order hold). series sorted [(t, v)]."""
    lo, hi = 0, len(series)
    while lo < hi:
        mid = (lo + hi) // 2
        if series[mid][0] <= t:
            lo = mid + 1
        else:
            hi = mid
    return series[lo - 1][1] if lo else None


def grid(t0, t1, step=GRID_STEP_S):
    return list(range(t0, t1 + 1, step))


def interp_grid(series, ts, max_gap=INTERP_MAX_GAP_S):
    """Linear interpolation of a numeric event series onto grid ts.

    Points separated by > max_gap seconds, or bounded by an unavailable marker,
    are not interpolated (value None).
    """
    pts = [(t, v) for t, v in series]
    out = []
    j = 0
    n = len(pts)
    for t in ts:
        while j + 1 < n and pts[j + 1][0] <= t:
            j += 1
        if n == 0 or pts[j][0] > t:
            out.append(None)
            continue
        t0, v0 = pts[j]
        if v0 is None:
            out.append(None)
            continue
        if j + 1 < n:
            t1, v1 = pts[j + 1]
            if v1 is None or t1 - t0 > max_gap:
                # hold the last value only for a short while if the next point is far
                out.append(v0 if t - t0 <= max_gap else None)
                continue
            out.append(v0 + (v1 - v0) * (t - t0) / (t1 - t0))
        else:
            out.append(v0 if t - t0 <= max_gap else None)
    return out


def slope_centered(ts, vs, half_window_s=SLOPE_HALF_WINDOW_S):
    """Least-squares slope (degC/h) in a centered window of +/- half_window_s.

    Requires >= 70% non-None samples in the window, else None.
    """
    step = ts[1] - ts[0]
    k = int(half_window_s // step)
    out = [None] * len(ts)
    for i in range(len(ts)):
        a, b = i - k, i + k
        if a < 0 or b >= len(ts):
            continue
        xs, ys = [], []
        for m in range(a, b + 1):
            if vs[m] is not None:
                xs.append(ts[m])
                ys.append(vs[m])
        if len(xs) < 0.7 * (2 * k + 1):
            continue
        mx = sum(xs) / len(xs)
        my = sum(ys) / len(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        if sxx == 0:
            continue
        sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
        out[i] = sxy / sxx * 3600.0
    return out


def onoff_intervals(series, t0, t1):
    """From a state series return [(start, end, state)] clipped to [t0, t1]."""
    out = []
    cur_t, cur_s = t0, step_value(series, t0)
    for t, s in series:
        if t <= t0:
            continue
        if t >= t1:
            break
        if s != cur_s:
            out.append((cur_t, t, cur_s))
            cur_t, cur_s = t, s
    out.append((cur_t, t1, cur_s))
    return out


def on_fraction(series, times):
    """Share of the given times at which a switch series is 'on'."""
    return mean([1.0 if step_value(series, t) == 'on' else 0.0 for t in times])


def abs_humidity(T, RH):
    """Absolute humidity in g/m3 (Magnus formula)."""
    if T is None or RH is None:
        return None
    return 6.112 * math.exp(17.67 * T / (T + 243.5)) * RH * 2.1674 / (273.15 + T)


# ---------------------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------------------

def quantiles(xs, qs=(0.05, 0.25, 0.5, 0.75, 0.95)):
    s = sorted(xs)
    if not s:
        return [None] * len(qs)
    res = []
    for q in qs:
        pos = q * (len(s) - 1)
        lo = int(math.floor(pos))
        hi = min(lo + 1, len(s) - 1)
        res.append(s[lo] + (s[hi] - s[lo]) * (pos - lo))
    return res


def median(xs):
    return quantiles(xs, (0.5,))[0]


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def std(xs):
    xs = [x for x in xs if x is not None]
    if len(xs) < 2:
        return None
    m = sum(xs) / len(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def pearson(xs, ys):
    pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    if len(pairs) < 3:
        return None, len(pairs)
    mx = sum(p[0] for p in pairs) / len(pairs)
    my = sum(p[1] for p in pairs) / len(pairs)
    sxx = sum((p[0] - mx) ** 2 for p in pairs)
    syy = sum((p[1] - my) ** 2 for p in pairs)
    sxy = sum((p[0] - mx) * (p[1] - my) for p in pairs)
    if sxx == 0 or syy == 0:
        return None, len(pairs)
    return sxy / math.sqrt(sxx * syy), len(pairs)


def linfit(xs, ys):
    """Return (a, b) for y = a + b*x."""
    pairs = [(x, y) for x, y in zip(xs, ys) if x is not None and y is not None]
    n = len(pairs)
    mx = sum(p[0] for p in pairs) / n
    my = sum(p[1] for p in pairs) / n
    sxx = sum((p[0] - mx) ** 2 for p in pairs)
    sxy = sum((p[0] - mx) * (p[1] - my) for p in pairs)
    b = sxy / sxx
    return my - b * mx, b


def lstsq(X, y):
    """Ordinary least squares via normal equations (small problems). Returns (beta, r2, n)."""
    rows = [(xr, yy) for xr, yy in zip(X, y) if yy is not None and all(v is not None for v in xr)]
    n = len(rows)
    p = len(rows[0][0])
    A = [[sum(r[0][i] * r[0][j] for r in rows) for j in range(p)] for i in range(p)]
    b = [sum(r[0][i] * r[1] for r in rows) for i in range(p)]
    # Gaussian elimination with partial pivoting
    M = [A[i] + [b[i]] for i in range(p)]
    for c in range(p):
        piv = max(range(c, p), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]
        for r in range(p):
            if r != c and M[c][c] != 0:
                f = M[r][c] / M[c][c]
                M[r] = [M[r][k] - f * M[c][k] for k in range(p + 1)]
    beta = [M[i][p] / M[i][i] for i in range(p)]
    ym = sum(r[1] for r in rows) / n
    ss_tot = sum((r[1] - ym) ** 2 for r in rows)
    ss_res = sum((r[1] - sum(bi * xi for bi, xi in zip(beta, r[0]))) ** 2 for r in rows)
    return beta, 1 - ss_res / ss_tot, n


def sun_position(t, lat, lon):
    """Approximate solar elevation and azimuth (deg), NOAA simplified formulas."""
    d = dt.datetime.fromtimestamp(t, UTC)
    doy = d.timetuple().tm_yday
    hour = d.hour + d.minute / 60 + d.second / 3600
    g = 2 * math.pi / 365 * (doy - 1 + (hour - 12) / 24)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                    - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    tst = hour * 60 + eqt + 4 * lon
    ha = math.radians(tst / 4 - 180)
    la = math.radians(lat)
    cosz = math.sin(la) * math.sin(decl) + math.cos(la) * math.cos(decl) * math.cos(ha)
    z = math.acos(max(-1, min(1, cosz)))
    elev = 90 - math.degrees(z)
    az = math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(la) - math.tan(decl) * math.cos(la))) + 180
    return elev, az % 360


def fnum(x, spec):
    """Format a number, or '-' when missing."""
    return '-' if x is None else format(x, spec)
