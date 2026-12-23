"""Derivatives, heating/cooling rates and response delay (inertia).

Smoothing: temperature event series -> 1-min linear interpolation -> centered
least-squares slope over +/-15 min (30-min window) => dT/dt in degC/h.

1) Valve-opening epoch average (full period; fireplace windows widened by the configured
   margin and, for the night variant, daylight excluded): for each valve ON start t_on,
   dT(lag) = T(t_on+lag) - T(t_on) and slope(t_on+lag) over the configured lags. Mean over
   events. Per event: lag of the T minimum after t_on (0..90 min), lag of the T maximum
   (0..150 min) and the lag at which the slope first exceeds its value at t_on + 0.05 degC/h
   (onset of a measurable response).
2) Night-window mean slope per night per zone (whole span: 'before' and 'full').
3) Slope distributions with the valve ON vs OFF (full period, night hours, no fireplace).
4) Comparison with the HA derivative sensors (15 min and 3 h windows, m degC/h), share of
   readings below the mass-protection thresholds.
"""
import os
import sys
import collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c


def main(an):
    states, attrs, stats = an.history()
    cfg = an.section('analysis')
    t_end = an.t_end
    t0 = an.t_before0
    ts = c.grid(t0, t_end, 60)
    idx_of = {t: i for i, t in enumerate(ts)}
    nh = cfg['night_hours_local']
    nw0, nw1 = cfg['night_window_local']
    lag0, lag1, lagstep = cfg['valve_epoch_lags_min']
    settled = cfg['valve_off_settled_min']

    def is_night(t):
        h = an.local_hour(t)
        return h >= nh['from'] or h < nh['to']

    for z, e in an.zones.items():
        T = c.interp_grid(c.numeric(states[e['temperature']]), ts)
        D = c.slope_centered(ts, T)
        vser = states[e['valve']]
        print(f'\n=== {z} ===')
        # 1) epoch average
        on_starts = [a for a, b, s in c.onoff_intervals(vser, an.t_full0, t_end) if s == 'on' and a > an.t_full0]
        lags = list(range(lag0, lag1 + 1, lagstep))
        for key, label, filt in (('night', f'night ({nh["from"]:02d}-{nh["to"]:02d} local)', is_night), ('day', 'whole day', lambda t: True)):
            ev = [a for a in on_starts if filt(a) and filt(a + lag1 * 60) and not an.in_fire(a, margin_before=True)
                  and a - a % 60 in idx_of and a + lag1 * 60 <= t_end]
            if not ev:
                continue
            rowsT, rowsD = collections.defaultdict(list), collections.defaultdict(list)
            mins, maxs, onsets = [], [], []
            for a in ev:
                i0 = idx_of[a - a % 60]
                if T[i0] is None:
                    continue
                for L in lags:
                    j = i0 + L
                    if 0 <= j < len(ts) and T[j] is not None:
                        rowsT[L].append(T[j] - T[i0])
                    if 0 <= j < len(ts) and D[j] is not None:
                        rowsD[L].append(D[j])
                seg = [(k, T[i0 + k]) for k in range(0, 91) if i0 + k < len(ts) and T[i0 + k] is not None]
                if seg:
                    mins.append(min(seg, key=lambda x: x[1])[0])
                seg2 = [(k, T[i0 + k]) for k in range(0, lag1 + 1) if i0 + k < len(ts) and T[i0 + k] is not None]
                if seg2:
                    maxs.append(max(seg2, key=lambda x: x[1])[0])
                if D[i0] is not None:
                    for k in range(0, lag1 + 1):
                        if i0 + k < len(ts) and D[i0 + k] is not None and D[i0 + k] > D[i0] + 0.05:
                            onsets.append(k)
                            break
            print(f'-- epoch around valve opening, {label}: n={len(ev)} openings')
            print('   lag[min]  mean_dT[°C]  mean_dT/dt[°C/h]  se_dT/dt  n')
            for L in lags:
                if rowsT[L]:
                    se = c.std(rowsD[L]) / len(rowsD[L]) ** 0.5 if len(rowsD[L]) > 1 else float('nan')
                    print(f'   {L:+5d}    {c.mean(rowsT[L]):+.3f}     {c.mean(rowsD[L]) if rowsD[L] else float("nan"):+.3f}         {se:.3f}          {len(rowsT[L])}')
            qm, qx, qo = (c.quantiles(v, (0.25, 0.5, 0.75)) for v in (mins, maxs, onsets))
            print('   lag of T minimum after opening [min] q 25/50/75: ' + ' '.join(f'{x:.0f}' for x in qm) + f' (n={len(mins)})')
            print(f'   lag of T maximum (0-{lag1} min) [min] q 25/50/75: ' + ' '.join(f'{x:.0f}' for x in qx) + f' (n={len(maxs)})')
            print('   lag of response onset (dT/dt > value at opening + 0.05 °C/h) [min] q 25/50/75: ' +
                  ' '.join(f'{x:.0f}' for x in qo) + f' (n={len(onsets)})')
            m = f'a3.{z}.epoch_{key}.'
            an.metric(m + 'openings', len(ev), 'openings in the epoch average')
            an.metric(m + 'lag_min_median_min', qm[1], 'median lag of the T minimum after opening [min]')
            an.metric(m + 'lag_max_median_min', qx[1], 'median lag of the T maximum after opening [min]')
            an.metric(m + 'lag_onset_median_min', qo[1], 'median lag of response onset [min]')

        # 2) nightly mean slope in the night window
        print(f'-- mean rate in the night window {nw0}-{nw1} local [°C/h] (LSQ slope of the whole window), valve ON share:')
        for d in sorted(set(an.local_date(t) for t in ts)):
            a = an.local_epoch_hm(d, nw0)
            b = an.local_epoch_hm(d, nw1)
            if a < ts[0] or b > ts[-1]:
                continue
            xs = [t for t in range(a, b, 60) if T[idx_of[t]] is not None]
            ys = [T[idx_of[t]] for t in xs]
            if len(xs) < cfg['night_min_minutes']:
                continue
            a0, b0 = c.linfit(xs, ys)
            von = c.on_fraction(vser, xs)
            fire = ' (after fireplace)' if an.in_fire(a) else ''
            print(f'   {d}: {b0*3600:+.3f} °C/h, T {ys[0]:.2f}->{ys[-1]:.2f}, valve ON {von*100:.0f}%{fire}')
            an.metric(f'a3.{z}.night_rate.{d}', b0 * 3600, 'night-window mean rate [degC/h]')

        # 3) slope distributions ON vs OFF (full, night, no fireplace)
        on_s, off_s, off_late = [], [], []
        for i, t in enumerate(ts):
            if t < an.t_full0 or not is_night(t) or an.in_fire(t, margin_before=True) or D[i] is None:
                continue
            st = c.step_value(vser, t)
            if st == 'on':
                on_s.append(D[i])
            elif st == 'off':
                off_s.append(D[i])
                last = max((tt for tt, ss in vser if tt <= t), default=None)
                if last is not None and t - last >= settled * 60:
                    off_late.append(D[i])
        for key, nm, arr in (('on', 'valve ON', on_s), ('off', 'valve OFF', off_s), ('off_settled', f'valve OFF >={settled} min', off_late)):
            if arr:
                q = c.quantiles(arr)
                print(f'-- dT/dt {nm} (FULL, night, no fireplace) [°C/h] q 5/25/50/75/95: ' + ' '.join(f'{x:+.3f}' for x in q) + f'  mean {c.mean(arr):+.3f} (n={len(arr)} min)')
                an.metric(f'a3.{z}.night_slope_{key}.median', q[2], f'median dT/dt at night, {nm} [degC/h]')
                an.metric(f'a3.{z}.night_slope_{key}.mean', c.mean(arr), f'mean dT/dt at night, {nm} [degC/h]')
        allD = [D[i] for i, t in enumerate(ts) if t >= an.t_full0 and D[i] is not None and not an.in_fire(t)]
        allB = [D[i] for i, t in enumerate(ts) if an.t_before0 <= t < an.t_before1 and D[i] is not None]
        print('-- dT/dt whole day FULL without fireplace q 5/50/95: ' + ' '.join(f'{x:+.3f}' for x in c.quantiles(allD, (0.05, 0.5, 0.95))) + f'; max {max(allD):+.2f}, min {min(allD):+.2f}')
        print('-- dT/dt whole day BEFORE q 5/50/95: ' + ' '.join(f'{x:+.3f}' for x in c.quantiles(allB, (0.05, 0.5, 0.95))) + f'; max {max(allB):+.2f}, min {min(allB):+.2f}')
        # 4) HA derivative sensors
        hd = [v for t, v in c.numeric(states[e['derivative_15min']]) if v is not None and t >= an.t_full0]
        print('-- HA derivative sensor 15 min (FULL) [m°C/h] q 5/50/95: ' + ' '.join(f'{x:.0f}' for x in c.quantiles(hd, (0.05, 0.5, 0.95))) + f' (n={len(hd)} readings)')
        hd3 = [v for t, v in c.numeric(states[e['derivative_3h']]) if v is not None and t >= an.t_full0]
        print('-- HA derivative sensor 3 h (FULL) [m°C/h] q 5/50/95: ' + ' '.join(f'{x:.0f}' for x in c.quantiles(hd3, (0.05, 0.5, 0.95))) + f' (n={len(hd3)})')
        th15 = e['mass_protection_derivative_15min_below']
        th3 = e['mass_protection_derivative_3h_below']
        frac = sum(1 for v in hd if v < th15) / len(hd)
        frac3 = sum(1 for v in hd3 if v < th3) / len(hd3)
        print(f'-- share of 15 min derivative readings < {th15} m°C/h: {frac*100:.0f}%; of 3 h derivative < {th3} m°C/h: {frac3*100:.0f}% (mass protection thresholds)')
        an.metric(f'a3.{z}.der15_below_threshold_pct', frac * 100, 'share of 15-min derivative readings below the mass-protection threshold [%]')
        an.metric(f'a3.{z}.der3h_below_threshold_pct', frac3 * 100, 'share of 3-h derivative readings below the mass-protection threshold [%]')


if __name__ == '__main__':
    c.run(__doc__, 'a3_derivatives_inertia.txt', main)
