"""Response to the weather.

Weather sources (model values for a grid point near the house, not on-site measurements):
  F = files.weather_forecast (Open-Meteo forecast API with past_days, 'best match')
  A = files.weather_archive  (Open-Meteo archive / reanalysis)
  M = the HA weather entity (weather_entity; attributes temperature, cloud_coverage, wind_speed)
Radiation = mean over the preceding hour (Open-Meteo convention), handled by common.wx_at.

Parts:
 1) Source agreement: outdoor temperature F vs A vs M, cloud cover F vs A vs M.
 2) Daily solar response per zone: daytime rise = max T(solar_day.from-to) - T(solar_day.base)
    vs the daily shortwave sum (Wh/m2, A and F). Days with a fireplace window are flagged
    but, as in the original analysis, they are NOT excluded from the correlations.
 3) Morning spike in the morning zone (morning_spike window): amplitude (max - value at
    base), max slope, max slope of the other zones, archive DNI and cloud cover in the
    configured hours, sun elevation/azimuth at the peak.
 4) Night window: cooling rate (LSQ slope) vs mean outdoor temperature, wind, valve share.
 5) Hourly multiple regression per zone (whole span; fireplace windows widened by the margin
    excluded):
      dT/dt[h] = b0 + b1*(Tin - Tout) + b2*SW[h] + b3*SW[h-1] + b4*valveON[h-1] + b5*valveON[h-2]
    with Tout, SW from A and alternatively F. Indicative only (small sample, collinearity,
    unmeasured gains).
 6) Valve ON share per full local day of the full period vs mean outdoor temperature (A).
"""
import os
import sys
import datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c


def main(an):
    states, attrs, stats = an.history()
    cfg = an.section('analysis')
    F = an.weather('forecast')
    A = an.weather('archive')
    t_end = an.t_end
    ts = c.grid(an.t_before0, t_end, 60)
    idx = {t: i for i, t in enumerate(ts)}
    Z = {}
    for z, e in an.zones.items():
        T = c.interp_grid(c.numeric(states[e['temperature']]), ts)
        Z[z] = (T, c.slope_centered(ts, T))
    all_days = an.local_days(ts[0], t_end)

    def fire_day(d):
        a, b = an.local_epoch(d, 0), an.local_epoch(d + dt.timedelta(days=1), 0)
        return any(a <= fa < b for fa, fb in an.fire_windows)

    # 1) source agreement
    M = [(t, a) for t, s, a in attrs[an.cfg['weather_entity']]]
    pairs = []
    for t, a in M:
        if not (an.t_before0 <= t <= t_end):
            continue
        try:
            mt = float(a[0])
        except ValueError:
            continue
        mc = float(a[3]) if a[3] else None
        mw = float(a[4]) if a[4] else None
        pairs.append((t, mt, c.wx_at(F, t, 'temperature_2m'), c.wx_at(A, t, 'temperature_2m'), mc,
                      c.wx_at(F, t, 'cloud_cover'), c.wx_at(A, t, 'cloud_cover'), mw, c.wx_at(F, t, 'wind_speed_10m')))
    print('1) Agreement of weather sources (time points of the HA weather entity in the span, n=%d)' % len(pairs))
    for key, nm, i, j in (('ha_forecast', 'T: met.no(HA) - OpenMeteo forecast', 1, 2), ('ha_archive', 'T: met.no(HA) - OpenMeteo archive', 1, 3), ('forecast_archive', 'T: forecast - archive', 2, 3)):
        d = [p[i] - p[j] for p in pairs if p[i] is not None and p[j] is not None]
        r, n = c.pearson([p[i] for p in pairs], [p[j] for p in pairs])
        print(f'   {nm}: mean difference {c.mean(d):+.2f} °C, mean |difference| {c.mean([abs(x) for x in d]):.2f}, max |d.| {max(abs(x) for x in d):.1f}, r={r:.3f}')
        an.metric(f'a4.source.tout_{key}.mean_abs_diff_c', c.mean([abs(x) for x in d]), 'mean |difference| of outdoor temperature [degC]')
    for nm, i, j in (('cloud cover met.no - forecast', 4, 5), ('cloud cover met.no - archive', 4, 6), ('cloud cover forecast - archive', 5, 6)):
        d = [p[i] - p[j] for p in pairs if p[i] is not None and p[j] is not None]
        r, n = c.pearson([p[i] for p in pairs], [p[j] for p in pairs])
        print(f'   {nm}: mean {c.mean(d):+.1f} pp, mean |d.| {c.mean([abs(x) for x in d]):.1f} pp, r={r:.2f} (n={n})')
    wd = [(p[7], p[8]) for p in pairs if p[7] is not None and p[8] is not None]
    print(f'   wind met.no (HA, km/h per HA?) vs forecast (m/s): means {c.mean([x for x, _ in wd]):.1f} vs {c.mean([y for _, y in wd]):.1f}; ratio of means {c.mean([x for x, _ in wd]) / c.mean([y for _, y in wd]):.2f}')

    # 2) daily solar response
    sd = cfg['solar_day']
    vz = an.roles['daytime_valve_zone']
    print(f'\n2) Daily temperature rise (max {sd["from"]}-{sd["to"]} local minus T at {sd["base"]} local) vs daily shortwave sum')
    rows = []
    zones = list(an.zones)
    for d in all_days:
        i0 = idx.get(an.local_epoch_hm(d, sd['base']))
        if i0 is None:
            continue
        d0 = an.local_epoch(d, 0)
        sumA = sum((A.get(d0 + 3600 * k, {}).get('shortwave_radiation') or 0) for k in range(1, 25))
        sumF = sum((F.get(d0 + 3600 * k, {}).get('shortwave_radiation') or 0) for k in range(1, 25))
        rec = [d, sumA, sumF]
        for z in zones:
            T, D = Z[z]
            seg = [T[idx[t]] for t in range(an.local_epoch_hm(d, sd['from']), an.local_epoch_hm(d, sd['to']), 60) if t in idx and T[idx[t]] is not None]
            if not seg or T[i0] is None:
                rec.append(None)
                continue
            rec.append(max(seg) - T[i0])
        von = c.on_fraction(states[an.zones[vz]['valve']], range(an.local_epoch_hm(d, sd['base']), an.local_epoch_hm(d, sd['to']), 600))
        rec.append(von)
        rows.append(rec)
        rises = ', '.join(f'{z} {c.fnum(r, "+.2f")}' for z, r in zip(zones, rec[3:3 + len(zones)]))
        print(f'   {d}: SW sum archive {sumA/1000:.2f} kWh/m2, forecast {sumF/1000:.2f}; rise {rises} °C; valve {vz} ON {von*100:.0f}% ({sd["base"]}-{sd["to"]})' +
              (f' [fireplace day, result up to {sd["to"]}]' if fire_day(d) else ''))
    for zi, z in enumerate(zones, start=3):
        sel = [r for r in rows if r[zi] is not None]
        rA, n = c.pearson([r[1] for r in sel], [r[zi] for r in sel])
        rF, _ = c.pearson([r[2] for r in sel], [r[zi] for r in sel])
        a0, b0 = c.linfit([r[1] / 1000 for r in sel], [r[zi] for r in sel])
        print(f'   {z}: r(rise, SW archive)={rA:.2f}, r(.., SW forecast)={rF:.2f}, n={n}; slope {b0:.2f} °C per kWh/m2 (archive)')
        an.metric(f'a4.{z}.solar_rise_r_archive', rA, 'r(daily rise, archive SW sum)')
        an.metric(f'a4.{z}.solar_rise_slope_c_per_kwh', b0, 'daily rise per kWh/m2 of archive SW [degC]')

    # 3) morning spike
    ms = cfg['morning_spike']
    mz = an.roles['morning_zone']
    others = [z for z in zones if z != mz]
    print(f'\n3) Morning spike in {mz} ({ms["base"]}-{ms["end"]} local)')
    T, D = Z[mz]
    mdays = [d for d in all_days if an.local_epoch_hm(d, ms['base']) in idx and an.local_epoch_hm(d, ms['other_zones_end']) in idx]
    amps = []
    for d in mdays:
        i0 = idx[an.local_epoch_hm(d, ms['base'])]
        win = [idx[t] for t in range(an.local_epoch_hm(d, ms['base']), an.local_epoch_hm(d, ms['end']), 60)]
        ipk = max(win, key=lambda i: T[i])
        dmax = max(D[i] for i in win if D[i] is not None)
        gwin = [idx[t] for t in range(an.local_epoch_hm(d, ms['base']), an.local_epoch_hm(d, ms['other_zones_end']), 60)]
        oth = '; '.join(f'{oz} max dT/dt {max(Z[oz][1][i] for i in gwin if Z[oz][1][i] is not None):+.2f}' for oz in others)
        el, az = an.sun_position(ts[ipk])
        hrs = ms['weather_hours_local']
        dni = [A.get(an.local_epoch(d, h) + 3600, {}).get('direct_normal_irradiance') for h in hrs]
        cc = [A.get(an.local_epoch(d, h), {}).get('cloud_cover') for h in hrs]
        hl = '/'.join(f'{h:02d}-{h+1:02d}' for h in hrs)
        amps.append(T[ipk] - T[i0])
        print(f'   {d}: amplitude {T[ipk]-T[i0]:+.2f} °C, peak {an.fmt(ts[ipk])[11:16]}, max dT/dt {dmax:+.2f} °C/h; {oth}; '
              f'sun at peak: elev. {el:.1f}°, azimuth {az:.0f}°; archive DNI {hl} local ' + '/'.join(c.fnum(x, '.0f') for x in dni) +
              ' W/m2, cloud ' + '/'.join(c.fnum(x, '.0f') for x in cc) + f'%; valve={c.step_value(states[an.zones[mz]["valve"]], ts[ipk])}')
    an.metric(f'a4.{mz}.morning_spike_mean_amplitude_c', c.mean(amps), 'mean morning spike amplitude [degC]')
    if mdays:
        pick = [mdays[0], mdays[len(mdays) // 2], mdays[-1]]
        print('   sunrise (elev. 0°) local: ' + ', '.join(
            f'{d} {an.fmt(next(t for t in range(an.local_epoch(d, 0), an.local_epoch(d, 12), 60) if an.sun_position(t)[0] > 0))[11:16]}' for d in pick))

    # 4) nights
    nw0, nw1 = cfg['night_window_local']
    print(f'\n4) Night {nw0}-{nw1} local: rate vs outdoor temperature (archive), wind, ON share')
    nr = {z: [] for z in Z}
    for d in all_days:
        a, b = an.local_epoch_hm(d, nw0), an.local_epoch_hm(d, nw1)
        if a < ts[0] or b > ts[-1]:
            continue
        tout = c.mean([c.wx_at(A, t, 'temperature_2m') for t in range(a, b, 600)])
        wind = c.mean([c.wx_at(A, t, 'wind_speed_10m') for t in range(a, b, 600)])
        line = f'   {d}: Tout {tout:+.1f} °C, wind {wind:.1f} m/s'
        for z, e in an.zones.items():
            T, D = Z[z]
            xs = [t for t in range(a, b, 60) if T[idx[t]] is not None]
            a0, b0 = c.linfit(xs, [T[idx[t]] for t in xs])
            tin = c.mean([T[idx[t]] for t in xs])
            von = c.on_fraction(states[e['valve']], xs)
            line += f' | {z}: {b0*3600:+.3f} °C/h, Tin-Tout {tin-tout:.1f}, ON {von*100:.0f}%'
            if not an.in_fire(a):
                nr[z].append((b0 * 3600, tin - tout, wind, von))
        print(line + (' [after fireplace]' if an.in_fire(a) else ''))
    for z in Z:
        r1, n = c.pearson([x[0] for x in nr[z]], [x[1] for x in nr[z]])
        r2, _ = c.pearson([x[0] for x in nr[z]], [x[2] for x in nr[z]])
        r3, _ = c.pearson([x[0] for x in nr[z]], [x[3] for x in nr[z]])
        print(f'   {z}: r(rate, Tin-Tout)={c.fnum(r1, "+.2f")}, r(rate, wind)={c.fnum(r2, "+.2f")}, r(rate, ON share)={c.fnum(r3, "+.2f")}; n={n} nights (without nights after fireplace)')
        an.metric(f'a4.{z}.night_r_rate_dT', r1, 'r(night rate, Tin-Tout)')
        an.metric(f'a4.{z}.night_mean_rate_c_per_h', c.mean([x[0] for x in nr[z]]), 'mean night rate [degC/h]')

    # 5) hourly regression
    print('\n5) Hourly regression of dT/dt (°C/h)')
    for src_name, S in (('archive', A), ('forecast', F)):
        for z, e in an.zones.items():
            T, D = Z[z]
            X, Y = [], []
            h0 = ts[0] - ts[0] % 3600 + 3 * 3600
            for hs in range(h0, t_end - 3600, 3600):
                if an.in_fire(hs, margin_before=True):
                    continue
                seg = [idx[t] for t in range(hs, hs + 3600, 60) if t in idx]
                dd = c.mean([D[i] for i in seg])
                tin = c.mean([T[i] for i in seg])
                tout = c.wx_at(S, hs + 1800, 'temperature_2m')
                sw0 = c.wx_at(S, hs + 1800, 'shortwave_radiation')
                sw1 = c.wx_at(S, hs - 1800, 'shortwave_radiation')
                v1 = c.on_fraction(states[e['valve']], range(hs - 3600, hs, 300))
                v2 = c.on_fraction(states[e['valve']], range(hs - 7200, hs - 3600, 300))
                if None in (dd, tin, tout, sw0, sw1):
                    continue
                X.append([1.0, tin - tout, sw0 / 100, sw1 / 100, v1, v2])
                Y.append(dd)
            beta, r2, n = c.lstsq(X, Y)
            print(f'   [{src_name}] {z}: n={n} h, R2={r2:.2f}; b0={beta[0]:+.3f}, b(Tin-Tout)={beta[1]:+.4f} 1/h, '
                  f'b(SW h)={beta[2]:+.3f} and b(SW h-1)={beta[3]:+.3f} °C/h per 100 W/m2, b(valve h-1)={beta[4]:+.3f}, b(valve h-2)={beta[5]:+.3f} °C/h per full hour ON')
            beta2, r22, _ = c.lstsq([x[:4] for x in X], Y)
            print(f'        without valve: R2={r22:.2f}; b(Tin-Tout)={beta2[1]:+.4f}, b(SW h)={beta2[2]:+.3f}, b(SW h-1)={beta2[3]:+.3f}')
            m = f'a4.{z}.regression_{src_name}.'
            for k, v in zip(('r2', 'b0', 'b_dT', 'b_sw_h', 'b_sw_h1', 'b_valve_h1', 'b_valve_h2'), [r2] + beta):
                an.metric(m + k, v, 'hourly regression of dT/dt')

    # 6) valve share per full local day vs Tout
    print('\n6) Valve ON share per local day vs mean Tout (archive), FULL')
    for d in all_days:
        a = an.local_epoch(d, 0)
        if a < an.t_full0 or a >= t_end:
            continue
        b = min(an.local_epoch(d + dt.timedelta(days=1), 0), t_end)
        tout = c.mean([c.wx_at(A, t, 'temperature_2m') for t in range(a, b, 600)])
        s = []
        for z, e in an.zones.items():
            von = c.on_fraction(states[e['valve']], range(a, b, 60))
            s.append(f'{z} {von*100:.0f}%')
        print(f'   {d} ({(b-a)/3600:.0f} h): Tout {tout:+.1f} °C; ' + ', '.join(s))


if __name__ == '__main__':
    c.run(__doc__, 'a4_weather.txt', main)
