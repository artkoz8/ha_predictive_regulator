"""Occupancy and appliance signatures (mainly in the occupancy zone).

Indirect evidence only, unless direct presence/power signals are configured and present:
 a) Warming episodes in the occupancy zone not explained by sun or heating: smoothed slope
    (30-min LSQ) > episode_slope_above_c_per_h for >= episode_min_minutes consecutive
    minutes, archive shortwave (hour mean) < shortwave_below_w_m2, outside the fireplace
    windows, whole span. For each: start/end local time, mean slope, rise, slope of the
    reference zone at the same time, occupancy-zone valve ON minutes in the previous
    120 min, presence sensor counts, absolute humidity change, weekday.
 b) Excess absolute humidity occupancy zone - reference zone (g/m3) by local hour (people
    emit water vapour; a building-wide change cancels out in the difference).
 c) Occupancy zone minus reference zone slope by local hour, overcast hours only.
 d) Airing-like events: relative humidity falls by >= airing_rh_drop_pp within
    airing_window_min in a zone together with a temperature fall (slope below
    airing_slope_below_c_per_h).
 e) House activity proxy: presence sensor 'on' events by local hour.
 f) Other configured signals (light, power plug, presence in the occupancy zone).
"""
import os
import sys
import collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c


def main(an):
    states, attrs, stats = an.history()
    cfg = an.section('analysis')['occupancy']
    A = an.weather('archive')
    t_end = an.t_end
    ts = c.grid(an.t_before0, t_end, 60)
    idx = {t: i for i, t in enumerate(ts)}
    oz, rz = an.roles['occupancy_zone'], an.roles['reference_zone']
    S = {}
    for z, e in an.zones.items():
        T = c.interp_grid(c.numeric(states[e['temperature']]), ts)
        H = c.interp_grid(c.numeric(states[e['humidity']]), ts)
        S[z] = (T, H, c.slope_centered(ts, T))
    Tg, Hg, Dg = S[oz]
    Td, Hd, Dd = S[rz]
    AHg = [c.abs_humidity(a, b) for a, b in zip(Tg, Hg)]
    AHd = [c.abs_humidity(a, b) for a, b in zip(Td, Hd)]
    pirs = an.cfg.get('presence_sensors', {})
    pir_on = {k: [t for t, s in states.get(v, []) if s == 'on'] for k, v in pirs.items()}
    sw = [c.wx_at(A, t, 'shortwave_radiation') for t in ts]
    L1 = states[an.zones[oz]['valve']]
    sl, mn, swmax = cfg['episode_slope_above_c_per_h'], cfg['episode_min_minutes'], cfg['shortwave_below_w_m2']

    def valve_on_minutes(t0, t1):
        return sum(1 for t in range(t0, t1, 60) if c.step_value(L1, t) == 'on')

    # a) episodes
    print(f'a) Warming episodes in {oz} without sun and outside the fireplace windows (dT/dt > +{sl} °C/h for >= {mn} min, SW < {swmax} W/m2)')
    mask = [Dg[i] is not None and Dg[i] > sl and (sw[i] is not None and sw[i] < swmax) and not an.in_fire(t)
            for i, t in enumerate(ts)]
    eps = []
    i = 0
    while i < len(ts):
        if mask[i]:
            j = i
            while j + 1 < len(ts) and mask[j + 1]:
                j += 1
            if j - i + 1 >= mn:
                eps.append((i, j))
            i = j + 1
        else:
            i += 1
    print(f'   start local       end    min  mean_dT/dt  rise  {rz}_dT/dt  valve_ON_min_120_before  presence({"/".join(pirs)})  dAH_{oz}  dAH_{rz}  weekday')
    for a, b in eps:
        ta, tb = ts[a], ts[b]
        pc = [sum(1 for t in pir_on[k] if ta - 600 <= t <= tb) for k in pirs]
        wd = an.to_local(ta).strftime('%a')
        print(f'   {an.fmt(ta)[:16]}  {an.fmt(tb)[11:16]}  {b-a+1:4d}  {c.mean(Dg[a:b+1]):+.2f}     {Tg[b]-Tg[a]:+.2f}   {c.mean([x for x in Dd[a:b+1] if x is not None]):+.2f}       '
              f'{valve_on_minutes(ta-7200, ta):3d}                        {pc}          {AHg[b]-AHg[a]:+.2f}    {AHd[b]-AHd[a]:+.2f}   {wd}')
    print(f'   number of episodes: {len(eps)}; local start hours: {sorted(an.local_hour(ts[a]) for a, b in eps)}')
    an.metric(f'a6.{oz}.warming_episodes', len(eps), 'warming episodes without sun/heating/fireplace')
    an.metric(f'a6.{oz}.warming_episode_minutes', sum(b - a + 1 for a, b in eps), 'total minutes of those episodes')

    # b) excess AH by local hour
    print(f'\nb) Excess absolute humidity {oz} - {rz} [g/m3] by local hour (whole span, without fireplace windows)')
    byh = collections.defaultdict(list)
    for i, t in enumerate(ts):
        if an.in_fire(t) or AHg[i] is None or AHd[i] is None:
            continue
        byh[an.local_hour(t)].append(AHg[i] - AHd[i])
    for h in range(24):
        print(f'   {h:02d}: {c.fnum(c.mean(byh[h]), "+.3f")}  (n={len(byh[h])} min)')
    h1, h2, h3 = cfg['humidity_excess_change_hours_local']
    print(f'   change of the AH excess {h1:02d}:00 -> {h2:02d}:00 local and {h2:02d}:00 -> {h3:02d}:00 local per day:')
    for d in an.local_days(ts[0], ts[-1]):
        vals = []
        for h in (h1, h2, h3):
            i = idx.get(an.local_epoch(d, h))
            vals.append(AHg[i] - AHd[i] if i is not None and AHg[i] is not None and AHd[i] is not None else None)
        if None not in vals:
            print(f'     {d}: {vals[1]-vals[0]:+.3f}, {vals[2]-vals[1]:+.3f}')

    # c) slope difference by hour, overcast
    print(f'\nc) dT/dt {oz} - dT/dt {rz} [°C/h] by local hour, only SW < {swmax} W/m2, without fireplace; and {oz} alone')
    byh = collections.defaultdict(list)
    byg = collections.defaultdict(list)
    for i, t in enumerate(ts):
        if an.in_fire(t) or Dg[i] is None or Dd[i] is None or sw[i] is None or sw[i] >= swmax:
            continue
        byh[an.local_hour(t)].append(Dg[i] - Dd[i])
        byg[an.local_hour(t)].append(Dg[i])
    for h in range(24):
        if byh[h]:
            print(f'   {h:02d}: difference {c.mean(byh[h]):+.3f}, {oz} {c.mean(byg[h]):+.3f}  (n={len(byh[h])} min)')

    # d) airing-like events
    drop, wmin, dsl = cfg['airing_rh_drop_pp'], cfg['airing_window_min'], cfg['airing_slope_below_c_per_h']
    print(f'\nd) Airing-like events (RH falls >= {drop:g} pp in {wmin} min and dT/dt < {dsl} °C/h)')
    for z, (T, H, D) in S.items():
        ev = []
        for i in range(wmin, len(ts)):
            if H[i] is None or H[i - wmin] is None or D[i] is None:
                continue
            if H[i] - H[i - wmin] <= -drop and D[i] < dsl:
                if not ev or ts[i] - ev[-1][1] > 3600:
                    ev.append([ts[i - wmin], ts[i], H[i] - H[i - wmin], D[i]])
                else:
                    ev[-1][1] = ts[i]
                    ev[-1][2] = min(ev[-1][2], H[i] - H[i - wmin])
                    ev[-1][3] = min(ev[-1][3], D[i])
        print(f'   {z}: {len(ev)} events')
        an.metric(f'a6.{z}.airing_events', len(ev), 'airing-like events')
        for a, b, dh, dd in ev:
            print(f'     {an.fmt(a)[:16]}-{an.fmt(b)[11:16]}  RH min. change {dh:+.1f} pp/{wmin} min, min dT/dt {dd:+.2f} °C/h')

    # e) presence activity by hour
    print('\ne) Presence sensor activity (on events) by local hour, whole span')
    for k in pirs:
        cnt = collections.Counter(an.local_hour(t) for t in pir_on[k] if an.t_before0 <= t <= t_end)
        print(f'   {k}: ' + ' '.join(f'{h:02d}:{cnt[h]}' for h in range(24)))
        an.metric(f'a6.presence.{k}.events', sum(cnt.values()), 'presence on events')

    # f) other signals
    osig = an.cfg.get('other_signals', {})
    parts = []
    if osig.get('occupancy_zone_light'):
        parts.append(f'{oz} light states in export: {sorted(set(s for t, s in states.get(osig["occupancy_zone_light"], [])))}')
    if osig.get('power_plug'):
        p = osig['power_plug']
        smax = [r[3] for r in stats.get(p, []) if r[3] is not None]
        parts.append(f'power plug values: {sorted(set(s for t, s in states.get(p, [])))}; STAT max power: {max(smax) if smax else "-"}')
    if osig.get('occupancy_zone_presence'):
        pr = [(an.fmt(t), s) for t, s in states.get(osig['occupancy_zone_presence'], [])][:5]
        parts.append(f'{oz} presence sensor in export: {pr or "no rows"}')
    print('\nf) Other signals: ' + '; '.join(parts) if parts else '\nf) Other signals: none configured')


if __name__ == '__main__':
    c.run(__doc__, 'a6_occupancy.txt', main)
