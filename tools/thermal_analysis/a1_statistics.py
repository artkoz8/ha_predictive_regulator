"""Air temperature statistics per zone (there is no floor sensor).

Method: event series -> 1-min grid with linear interpolation (gaps > 60 min = missing).
Time-weighted statistics over grid minutes. Setpoint = climate attribute 'temperature'
(zero-order hold). 'Outside the band' = |T - setpoint| > control.band_c.
Periods (configuration 'periods'):
  before            the 'before' period (old configuration)
  full              the current regulator, start .. end of data
  full_no_fireplace 'full' minus the configured fireplace windows
Cross-check: recorder hourly statistics (STAT rows), mean of hourly means over 'full'.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c


def main(an):
    states, attrs, stats = an.history()
    t_end = an.t_end
    band, cold = an.band, an.cold_tolerance
    periods = {
        'before': ('BEFORE (' + an.cfg['periods']['before'].get('label', '') + ')', an.t_before0, an.t_before1, False),
        'full': ('FULL (current regulator)', an.t_full0, t_end, False),
        'full_no_fireplace': ('FULL without fireplace windows', an.t_full0, t_end, True),
    }
    print('End of data:', an.fmt(t_end, local=False))
    for z, e in an.zones.items():
        sp_series = an.setpoint_series(z)
        sp_vals = sorted(set(v for _, v in sp_series if v is not None))
        hv = sorted(set(a[2] for _, s, a in attrs[e['climate']] if len(a) > 2))
        print(f'\n=== {z} ===  setpoints in data: {sp_vals}; hvac_action in data: {hv}')
        Tser = c.numeric(states[e['temperature']])
        Hser = c.numeric(states[e['humidity']])
        for key, (name, a, b, excl) in periods.items():
            ts = c.grid(a, b, 60)
            T = c.interp_grid(Tser, ts)
            Hh = c.interp_grid(Hser, ts)
            keep = [i for i, t in enumerate(ts) if T[i] is not None and not (excl and an.in_fire(t))]
            vals = [T[i] for i in keep]
            sp = [c.step_value(sp_series, ts[i]) for i in keep]
            dev = [v - s for v, s in zip(vals, sp)]
            n = len(vals)
            out = sum(1 for d in dev if abs(d) > band)
            above = sum(1 for d in dev if d > band)
            below = sum(1 for d in dev if d < -band)
            below_on = sum(1 for d in dev if d <= -cold)  # thermostat ON threshold (cold tolerance)
            imin = min(range(n), key=lambda i: vals[i])
            imax = max(range(n), key=lambda i: vals[i])
            q = c.quantiles(vals)
            hum = [Hh[i] for i in keep if Hh[i] is not None]
            print(f'-- {name}: {an.fmt(a)} .. {an.fmt(b)}, coverage {n} min ({n/60:.1f} h of {(b-a)/3600:.1f} h)')
            print(f'   T: mean {c.mean(vals):.2f}  std {c.std(vals):.2f}  min {vals[imin]:.2f} ({an.fmt(ts[keep[imin]])})  max {vals[imax]:.2f} ({an.fmt(ts[keep[imax]])})')
            print('   T quantiles 5/25/50/75/95%: ' + ' '.join(f'{x:.2f}' for x in q))
            print(f'   deviation from setpoint: mean {c.mean(dev):+.2f}  mean |dev| {c.mean([abs(d) for d in dev]):.2f}')
            print(f'   outside +/-{band:g}: {out/n*100:.1f}% of time ({out/60:.1f} h); above +{band:g}: {above/n*100:.1f}%; below -{band:g}: {below/n*100:.1f}%')
            print(f'   minutes with T <= setpoint-{cold:g} (thermostat ON threshold): {below_on} min')
            print(f'   humidity: mean {c.mean(hum):.1f}%  min {min(hum):.1f}  max {max(hum):.1f}')
            m = f'a1.{z}.{key}.'
            an.metric(m + 'coverage_h', n / 60, 'grid coverage [h]')
            an.metric(m + 'mean_c', c.mean(vals), 'mean air temperature [degC]')
            an.metric(m + 'std_c', c.std(vals), 'std of air temperature [degC]')
            an.metric(m + 'mean_dev_c', c.mean(dev), 'mean deviation from setpoint [degC]')
            an.metric(m + 'out_of_band_pct', out / n * 100, 'time outside the band [%]')
            an.metric(m + 'out_of_band_h', out / 60, 'time outside the band [h]')
            an.metric(m + 'above_band_pct', above / n * 100, 'time above the band [%]')
            an.metric(m + 'below_band_pct', below / n * 100, 'time below the band [%]')
        st = [r for r in stats.get(e['temperature'], []) if an.t_full0 <= r[0] < t_end]
        if st:
            print(f'   STAT check (recorder hourly, FULL, {len(st)} h): mean of means {c.mean([r[1] for r in st]):.2f}, min {min(r[2] for r in st):.2f}, max {max(r[3] for r in st):.2f}')
    print('\nSTAT keys:', sorted(stats.keys()))


if __name__ == '__main__':
    c.run(__doc__, 'a1_statistics.txt', main)
