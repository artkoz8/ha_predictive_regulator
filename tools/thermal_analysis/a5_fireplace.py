"""Fireplace (or other non-solar heat source) event: detection and impact.

Detection is data driven over the whole span from the start of the 'before' period:
candidate warming episodes where the smoothed slope (30-min LSQ) of the fireplace zone
exceeds fireplace_detection.slope_above_c_per_h while the forecast shortwave radiation for
that hour is below shortwave_below_w_m2 (no sun). Minutes closer than merge_gap_min are
merged. For the main (longest) episode: onset (first minute of the run with slope >
onset_slope_c_per_h before the episode), peak T and time, max slope, humidity change
(relative and absolute), response of the other zone (occupancy_zone), decay (time constant
from a log-linear fit of T - T_base, T_base = median T of the fireplace zone in the
configured baseline_window after the event), time back under each recovery threshold,
valve behaviour during the event.

The fireplace windows in 'events' (used by other scripts to exclude the event) are manual
labels; this script reports the detected times so the labels can be set.
"""
import os
import sys
import math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c


def main(an):
    states, attrs, stats = an.history()
    cfg = an.section('analysis')['fireplace_detection']
    wx = an.weather('forecast')
    t_end = an.t_end
    ts = c.grid(an.t_before0, t_end, 60)
    idx = {t: i for i, t in enumerate(ts)}
    Z = an.zones
    fz = an.roles['fireplace_zone']
    oz = an.roles['occupancy_zone']
    ser = {}
    for z, e in Z.items():
        T = c.interp_grid(c.numeric(states[e['temperature']]), ts)
        H = c.interp_grid(c.numeric(states[e['humidity']]), ts)
        ser[z] = (T, H, c.slope_centered(ts, T))

    def sw(t):
        return c.wx_at(wx, t, 'shortwave_radiation')

    thr, swmax = cfg['slope_above_c_per_h'], cfg['shortwave_below_w_m2']
    Td, Hd, Dd = ser[fz]
    cand = [i for i, t in enumerate(ts) if Dd[i] is not None and Dd[i] > thr and (sw(ts[i]) or 0) < swmax]
    episodes = []
    for i in cand:
        if episodes and ts[i] - episodes[-1][1] <= cfg['merge_gap_min'] * 60:
            episodes[-1][1] = ts[i]
        else:
            episodes.append([ts[i], ts[i]])
    print(f'Candidates ({fz} dT/dt > {thr:.1f} °C/h with SW < {swmax} W/m2):')
    for a, b in episodes:
        print(f'  {an.fmt(a)} .. {an.fmt(b)}  ({(b-a)/60:.0f} min), max dT/dt {max(Dd[idx[t]] for t in range(a, b + 1, 60)):.2f} °C/h')
    an.metric(f'a5.{fz}.candidate_episodes', len(episodes), 'detected non-solar warming episodes')
    sunny = [Dd[i] for i, t in enumerate(ts) if Dd[i] is not None and (sw(t) or 0) >= cfg['sunny_shortwave_from_w_m2']]
    if sunny:
        print(f'For comparison, max dT/dt of {fz} with SW >= {cfg["sunny_shortwave_from_w_m2"]} W/m2: {max(sunny):.2f} °C/h; q95: {c.quantiles(sunny, (0.95,))[0]:.2f}')
    Tg, Hg, Dg = ser[oz]
    othr = cfg['other_zone_slope_c_per_h']
    cg = [i for i, t in enumerate(ts) if Dg[i] is not None and Dg[i] > othr and (sw(t) or 0) < swmax]
    print(f'{oz}: minutes with dT/dt > {othr} °C/h with SW < {swmax}: {len(cg)}; first/last: {an.fmt(ts[cg[0]]) if cg else "-"} / {an.fmt(ts[cg[-1]]) if cg else "-"}')
    if not episodes:
        print('\nNo candidate episode: nothing more to report.')
        return

    a, b = episodes[0] if len(episodes) == 1 else max(episodes, key=lambda x: x[1] - x[0])
    k = idx[a]
    while k > 0 and Dd[k] is not None and Dd[k] > cfg['onset_slope_c_per_h']:
        k -= 1
    onset = ts[k]
    win = range(idx[onset], min(len(ts), idx[onset] + 12 * 60))
    ipk = max(win, key=lambda i: Td[i] if Td[i] is not None else -99)
    imaxd = max(win, key=lambda i: Dd[i] if Dd[i] is not None else -99)
    print(f'\nMain event: start of rise (dT/dt > {cfg["onset_slope_c_per_h"]}) {an.fmt(onset)}; T at start {Td[idx[onset]]:.2f} °C')
    print(f'  peak T {Td[ipk]:.2f} °C at {an.fmt(ts[ipk])} (+{Td[ipk]-Td[idx[onset]]:.2f} °C, {(ts[ipk]-onset)/3600:.1f} h from start)')
    print(f'  max dT/dt {Dd[imaxd]:.2f} °C/h at {an.fmt(ts[imaxd])}')
    an.metric(f'a5.{fz}.onset', an.fmt(onset), 'main event onset (local)')
    an.metric(f'a5.{fz}.peak_c', Td[ipk], 'main event peak temperature [degC]')
    an.metric(f'a5.{fz}.rise_c', Td[ipk] - Td[idx[onset]], 'main event rise [degC]')
    an.metric(f'a5.{fz}.max_slope_c_per_h', Dd[imaxd], 'main event max dT/dt [degC/h]')
    vz = {z: Z[z]['valve'] for z in Z}
    print(f'  course every 30 min (T {fz}, dT/dt, RH, AH g/m3 | T {oz}, dT/dt, RH):')
    for t in range(onset - 3600, onset + 20 * 3600, 1800):
        i = idx.get(t)
        if i is None:
            continue
        valves = ' '.join(f'{z}={c.step_value(states[v], t)}' for z, v in vz.items())
        print(f'   {an.fmt(t)}  {Td[i]:.2f} {Dd[i] if Dd[i] is not None else float("nan"):+.2f} {Hd[i]:.1f} {c.abs_humidity(Td[i], Hd[i]):.2f} | '
              f'{Tg[i]:.2f} {Dg[i] if Dg[i] is not None else float("nan"):+.2f} {Hg[i]:.1f}  {valves}')
    i0 = idx[onset]
    print(f'  relative humidity {fz}: start {Hd[i0]:.1f}% -> at peak {Hd[ipk]:.1f}%  (change {Hd[ipk]-Hd[i0]:+.1f} pp)')
    print(f'  absolute humidity {fz}: start {c.abs_humidity(Td[i0], Hd[i0]):.2f} -> at peak {c.abs_humidity(Td[ipk], Hd[ipk]):.2f} g/m3')
    rthr = cfg['other_zone_response_c_per_h']
    gi = [i for i in range(i0, min(len(ts), i0 + 8 * 60)) if Dg[i] is not None and Dg[i] > rthr]
    igpk = max(range(i0, min(len(ts), i0 + 12 * 60)), key=lambda i: Tg[i] if Tg[i] is not None else -99)
    print(f'  {oz}: first dT/dt > {rthr} °C/h at {an.fmt(ts[gi[0]])} ({(ts[gi[0]]-onset)/60:.0f} min after the start in {fz})' if gi else f'  {oz}: no dT/dt > {rthr}')
    print(f'  {oz}: T start {Tg[i0]:.2f} -> peak {Tg[igpk]:.2f} at {an.fmt(ts[igpk])} (+{Tg[igpk]-Tg[i0]:.2f} °C)')
    an.metric(f'a5.{oz}.rise_c', Tg[igpk] - Tg[i0], 'other zone rise during the main event [degC]')
    # decay
    bw = cfg.get('baseline_window')
    if bw:
        b0t, b1t = an.parse_time(bw['start']), an.parse_time(bw['end'])
        T_base = c.median([Td[idx[t]] for t in range(b0t, b1t, 60) if t in idx and Td[idx[t]] is not None])
        xs, ys = [], []
        for i in range(ipk, ipk + 14 * 60):
            if i < len(ts) and Td[i] is not None and Td[i] - T_base > 0.2:
                xs.append(ts[i])
                ys.append(math.log(Td[i] - T_base))
        a0, b0 = c.linfit(xs, ys)
        print(f'  decay: T_base {T_base:.2f} °C; time constant from the fit of log(T-T_base) after the peak: {-1/b0/3600:.1f} h (fit over {len(xs)} min)')
        an.metric(f'a5.{fz}.decay_time_constant_h', -1 / b0 / 3600, 'decay time constant [h]')
    else:
        print('  decay: baseline_window not configured, skipped')
    for th in cfg['recovery_thresholds_c']:
        j = next((i for i in range(ipk, len(ts)) if Td[i] is not None and Td[i] <= th), None)
        print(f'  back below {th} °C: {an.fmt(ts[j])} ({(ts[j]-ts[ipk])/3600:.1f} h after the peak)' if j else f'  back below {th}: not in data')
        an.metric(f'a5.{fz}.hours_to_{th}', (ts[j] - ts[ipk]) / 3600 if j else None, f'hours from peak back below {th} degC')
    after = [Td[i] for i in range(ipk, len(ts)) if Td[i] is not None]
    sp = c.step_value(an.setpoint_series(fz), ts[ipk])
    print(f'  min T {fz} after the peak until end of data: {min(after):.2f} °C (setpoint {sp:g}; thermostat ON threshold {sp - an.cold_tolerance:g})')
    for z in Z:
        iv = c.onoff_intervals(states[Z[z]['valve']], onset - 3 * 3600, onset + 22 * 3600)
        print(f'  valve {z}: ' + '; '.join(f'{s} {an.fmt(x)[11:16]}-{an.fmt(y)[11:16]}' for x, y, s in iv))
    off = Z[fz].get('periodic_opening_max_above_setpoint_c')
    if off is not None:
        print(f'  Note: the periodic opening in {fz} requires T <= setpoint + {off:g} = {sp + off:g} °C '
              f'({an.cfg["files"].get("regulator_config", "regulator configuration")}).')


if __name__ == '__main__':
    c.run(__doc__, 'a5_fireplace.txt', main)
