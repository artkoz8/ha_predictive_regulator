"""Longer context from the recorder hourly statistics (STAT rows).

Part 3 compares days that end before periods.full.start (whatever control mode the
configuration labels as the earlier period) with the weather, so the result describes the
weather dependence under that earlier mode only. Stale sensor readings are detected by a
proxy: hours with min == max (no change within the hour); local days with >= stale_hours_per_day such hours are flagged and excluded.

 1) Stale days per zone.
 2) Fireplace-like scan: hours where hourly max - previous hourly mean >= jump_c and the
    archive shortwave over that hour < shortwave_below_w_m2.
 3) Daily mean indoor T (days before the full period, fresh readings, 24 hourly rows) vs
    daily mean outdoor T and daily shortwave sum (archive): Pearson r and OLS
    T_in = b0 + b1*Tout + b2*SWsum (needs at least min_days days).
"""
import os
import sys
import collections
import datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c


def main(an):
    states, attrs, stats = an.history()
    cfg = an.section('analysis')['long_term']
    A = an.weather('archive')
    for z, e in an.zones.items():
        S = [r for r in stats.get(e['temperature'], []) if r[1] is not None]
        byday = collections.defaultdict(list)
        for r in S:
            byday[an.local_date(r[0])].append(r)
        flat = {d: sum(1 for r in v if abs(r[3] - r[2]) < 1e-9) for d, v in byday.items()}
        stale = {d for d, n in flat.items() if n >= cfg['stale_hours_per_day']}
        print(f'=== {z} ===')
        print(f'1) days with >= {cfg["stale_hours_per_day"]} hours without change (stale readings): ' + ', '.join(str(d) for d in sorted(stale)))
        an.metric(f'a7.{z}.stale_days', len(stale), 'days with stale readings')
        # 2) scan
        hits = []
        for p, r in zip(S, S[1:]):
            if r[0] - p[0] != 3600 or an.local_date(r[0]) in stale:
                continue
            swv = A.get(r[0] + 3600, {}).get('shortwave_radiation')
            if r[3] - p[1] >= cfg['jump_c'] and (swv is None or swv < cfg['shortwave_below_w_m2']):
                hits.append((r[0], r[3] - p[1], swv))
        print(f'2) hours with max - previous hour mean >= {cfg["jump_c"]:.1f} °C without sun: ' + ('; '.join(f'{an.fmt(t)} +{d:.2f} (SW {s})' for t, d, s in hits) or 'none'))
        an.metric(f'a7.{z}.jump_hours', len(hits), 'hours with a non-solar jump')
        # 3) daily
        rows = []
        for d, v in sorted(byday.items()):
            if d in stale or len(v) < 24:
                continue
            d0 = an.local_epoch(d, 0)
            if an.local_epoch(d + dt.timedelta(days=1), 0) > an.t_full0:
                continue
            tout = [A.get(d0 + 3600 * k, {}).get('temperature_2m') for k in range(24)]
            sw = [A.get(d0 + 3600 * (k + 1), {}).get('shortwave_radiation') for k in range(24)]
            if None in tout or None in sw:
                continue
            rows.append((d, c.mean([r[1] for r in v]), c.mean(tout), sum(sw) / 1000))
        if len(rows) >= cfg['min_days']:
            r1, n = c.pearson([x[1] for x in rows], [x[2] for x in rows])
            r2, _ = c.pearson([x[1] for x in rows], [x[3] for x in rows])
            beta, r2m, n2 = c.lstsq([[1.0, x[2], x[3]] for x in rows], [x[1] for x in rows])
            print(f'3) days before the full period with fresh readings: n={n} ({rows[0][0]} .. {rows[-1][0]})')
            for x in rows:
                print(f'   {x[0]}: Tin {x[1]:.2f}, Tout {x[2]:+.1f}, SW {x[3]:.2f} kWh/m2')
            print(f'   r(Tin, Tout)={r1:+.2f}; r(Tin, SW)={r2:+.2f}; OLS Tin = {beta[0]:.2f} {beta[1]:+.3f}*Tout {beta[2]:+.3f}*SW[kWh/m2], R2={r2m:.2f}')
            an.metric(f'a7.{z}.r_tin_tout', r1, 'r(daily Tin, Tout)')
        else:
            print(f'3) too few days ({len(rows)})')
        an.metric(f'a7.{z}.days_used', len(rows), 'days usable for the daily regression')


if __name__ == '__main__':
    c.run(__doc__, 'a7_long_term_stats.txt', main)
