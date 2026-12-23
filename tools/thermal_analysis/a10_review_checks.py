"""Event-specific checks added after the cold review of the first analysis.

All times come from the 'review_checks' configuration section (local time unless an offset
is given); a missing subsection is skipped. For new data, update or remove the subsections.
 1) fireplace_onset: onset in the fireplace zone and lag of the occupancy zone, from RAW
    readings (several thresholds above a baseline) and from smoothed slopes (several
    windows/thresholds) -> the lag range depends on the definition.
    Baseline: fireplace zone = last reading at or before reference_time; occupancy zone =
    minimum reading up to occupancy_baseline_until.
 2) presence_window: presence sensor intervals in a window.
 3) Share of the fireplace windows in the time outside the band (full period).
 4) decay: time from the peak to each threshold and the implied single-exponential time
    constant tau = t / ln((Tpk - Tb)/(thr - Tb)) for a fixed T_base.
 5) noise: noise of a difference derivative at night (night window, listed nights):
    (T(t) - T(t - n min)) * 60/n on the 1-min grid.
 6) cause_window: occupancy-zone valve openings with their cause (mass protection vs
    periodic opening).
"""
import os
import sys
import datetime as dt
import math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c


def main(an):
    states, attrs, stats = an.history()
    rc = an.section('review_checks')
    t_end = an.t_end
    Z = an.zones
    fz, oz = an.roles['fireplace_zone'], an.roles['occupancy_zone']
    pair = [z for z in Z if z in (fz, oz)]
    P = an.parse_time

    # 1) onset
    fo = rc.get('fireplace_onset')
    if fo:
        print(f'1) Fireplace onset and lag of {oz}')
        a, b = P(fo['raw_window'][0]), P(fo['raw_window'][1])
        tref, tbase = P(fo['reference_time']), P(fo['occupancy_baseline_until'])
        raw = {}
        for z in pair:
            r = [(t, v) for t, v in c.numeric(states[Z[z]['temperature']]) if a <= t <= b and v is not None]
            raw[z] = r
            print(f'   raw {z}: ' + ', '.join(f'{an.fmt(t)[11:16]}:{dt.datetime.fromtimestamp(t, c.UTC).second:02d} {v:.2f}' for t, v in r))
        for dlt in fo['raw_thresholds_c']:
            on = {}
            for z, r in raw.items():
                if z == oz:
                    base = min(v for t, v in r if t <= tbase)
                    tmin = max(t for t, v in r if t <= tbase and v == base)
                else:
                    pre = [v for t, v in r if t <= tref]
                    base = pre[-1] if pre else r[0][1]
                    tmin = tref
                on[z] = next((t for t, v in r if t > tmin and v >= base + dlt), None)
            lag = (on[oz] - on[fz]) / 60 if None not in on.values() else None
            print(f'   raw, threshold +{dlt:.2f} °C above baseline: {fz} {an.fmt(on[fz])[11:16]}, {oz} {an.fmt(on[oz])[11:16]}, lag {c.fnum(lag, ".0f")} min')
        ts = c.grid(P(fo['slope_grid'][0]), P(fo['slope_grid'][1]), 60)
        for half in fo['slope_half_windows_min']:
            sl = {}
            for z in pair:
                T = c.interp_grid(c.numeric(states[Z[z]['temperature']]), ts)
                sl[z] = c.slope_centered(ts, T, half * 60)
            for thr in fo['slope_thresholds_c_per_h']:
                on = {z: next((ts[i] for i in range(len(ts)) if ts[i] >= tref and sl[z][i] is not None and sl[z][i] > thr), None) for z in pair}
                lag = (on[oz] - on[fz]) / 60 if None not in on.values() else None
                print(f'   slope window ±{half} min, threshold {thr} °C/h (both zones): {fz} {an.fmt(on[fz])[11:16]}, {oz} {an.fmt(on[oz])[11:16] if on[oz] else "-"}, lag {lag if lag is None else round(lag)} min')

    # 2) presence
    pw = rc.get('presence_window')
    if pw:
        a, b = P(pw[0]), P(pw[1])
        print(f'\n2) Presence sensors {an.fmt(a)[:16]} .. {an.fmt(b)[11:16]} local')
        for k in an.cfg.get('presence_sensors', {}).values():
            iv = c.onoff_intervals(states.get(k, []), a, b)
            print(f'   {k}: ' + '; '.join(f'{s} {an.fmt(x)[11:16]}-{an.fmt(y)[11:16]}' for x, y, s in iv))

    # 3) fireplace share
    print('\n3) Share of the fireplace windows in the time outside the band (FULL)')
    tsF = c.grid(an.t_full0, t_end, 60)
    for z in pair:
        T = c.interp_grid(c.numeric(states[Z[z]['temperature']]), tsF)
        sps = an.setpoint_series(z)
        tot = [t for t, v in zip(tsF, T) if v is not None]
        out = [t for t, v in zip(tsF, T) if v is not None and abs(v - c.step_value(sps, t)) > an.band]
        out_f = [t for t in out if an.in_fire(t)]
        print(f'   {z}: outside the band {len(out)/60:.1f} h of {len(tot)/60:.1f} h; in the fireplace windows {len(out_f)/60:.1f} h = '
              f'{len(out_f)/len(tot)*100:.0f} pp of the period and {(len(out_f)/len(out)*100 if out else 0):.0f}% of the time outside the band')
        an.metric(f'a10.{z}.fireplace_share_of_out_of_band_pct', len(out_f) / len(out) * 100 if out else None, 'share of out-of-band time inside the fireplace windows [%]')

    # 4) decay
    dc = rc.get('decay')
    if dc:
        Tb = dc['baseline_c']
        print(f'\n4) Decay after the fireplace: threshold times and single-exponential time constant (baseline {Tb} °C)')
        r = [(t, v) for t, v in c.numeric(states[Z[fz]['temperature']]) if v is not None and t >= P(dc['from'])]
        tpk, vpk = max(r[:dc['peak_search_readings']], key=lambda x: x[1])
        for thr in dc['thresholds_c']:
            t = next((t for t, v in r if t > tpk and v <= thr), None)
            if t is None:
                print(f'   threshold {thr}: not reached in data')
                continue
            hrs = (t - tpk) / 3600
            tau = hrs / math.log((vpk - Tb) / (thr - Tb))
            print(f'   threshold {thr}: {hrs:.1f} h after the peak ({vpk:.2f} at {an.fmt(tpk)[11:16]}); tau {tau:.1f} h')

    # 5) noise
    nz = rc.get('noise')
    if nz:
        nw0, nw1 = an.section('analysis')['night_window_local']
        n = nz['difference_min']
        print(f'\n5) Derivative from a {n}-min difference, nights {nw0}-{nw1} local, FULL without fireplace [°C/h]')
        for z in pair:
            vals = []
            for ds in nz['nights']:
                d = dt.date.fromisoformat(ds)
                g = c.grid(an.local_epoch_hm(d, nw0), an.local_epoch_hm(d, nw1), 60)
                T = c.interp_grid(c.numeric(states[Z[z]['temperature']]), g)
                vals += [(T[i] - T[i - n]) * 60 / n for i in range(n, len(g)) if T[i] is not None and T[i - n] is not None]
            q = c.quantiles(vals)
            print(f'   {z}: mean {c.mean(vals):+.3f}, std {c.std(vals):.3f}, q 5/50/95: {q[0]:+.3f} {q[2]:+.3f} {q[4]:+.3f} (n={len(vals)})')
            an.metric(f'a10.{z}.noise_std_c_per_h', c.std(vals), f'std of the {n}-min difference derivative at night [degC/h]')
        print('   (note: HA records value changes only; intervals in a9 are intervals between changes, not reports)')

    # 6) cause during a window
    cw = rc.get('cause_window')
    if cw:
        a, b = P(cw[0]), P(cw[1])
        print(f'\n6) {oz} {an.fmt(a)[:16]} .. {an.fmt(b)[:16]} local: valve openings and cause')
        on = [(x, y) for x, y, s in c.onoff_intervals(states[Z[oz]['valve']], a, b) if s == 'on']
        Tn = c.numeric(states[Z[oz]['temperature']])
        for x, y in on:
            cs = [k for k, key in (('mass', 'flag_mass_protection'), ('periodic', 'flag_periodic')) if c.step_value(states.get(Z[oz][key], []), x + 5) == 'on']
            print(f'   {an.fmt(x)[11:16]}-{an.fmt(y)[11:16]} cause {cs}, T {oz} {c.step_value(Tn, x):.2f}')


if __name__ == '__main__':
    c.run(__doc__, 'a10_review_checks.txt', main)
