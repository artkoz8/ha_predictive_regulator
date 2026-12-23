"""Hourly overview table (exploration aid; also evidence for event timing).

Per local hour from the start of the 'before' period to the end of data: air temperature
(mean of the 1-min linear grid), humidity, smoothed dT/dt (30-min centered LSQ slope, mean
over the hour) and valve ON fraction for every zone, plus forecast weather (outdoor
temperature, shortwave radiation, cloud cover, wind).
Output: TSV.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c


def main(an):
    states, attrs, stats = an.history()
    wx = an.weather('forecast')
    t0 = an.t_before0
    t1 = an.t_end
    ts = c.grid(t0, t1, 60)
    cols = {}
    for z, e in an.zones.items():
        T = c.interp_grid(c.numeric(states[e['temperature']]), ts)
        H = c.interp_grid(c.numeric(states[e['humidity']]), ts)
        D = c.slope_centered(ts, T)
        V = [1.0 if c.step_value(states[e['valve']], t) == 'on' else 0.0 for t in ts]
        cols[z] = (T, H, D, V)

    head = ['time_local']
    for z in an.zones:
        head += [f'T_{z}', f'RH_{z}', f'dTdt_{z}', f'valve_{z}']
    print('\t'.join(head + ['Tout', 'SW', 'cloud', 'wind']))
    h0 = t0 - t0 % 3600
    for hs in range(h0, t1, 3600):
        idx = [i for i, t in enumerate(ts) if hs <= t < hs + 3600]
        if not idx:
            continue
        row = [an.fmt(hs)[:16]]
        for z in an.zones:
            T, H, D, V = cols[z]
            for arr, f in ((T, '%.2f'), (H, '%.1f'), (D, '%+.2f'), (V, '%.2f')):
                m = c.mean([arr[i] for i in idx])
                row.append(f % m if m is not None else '-')
        for k, f in (('temperature_2m', '%.1f'), ('shortwave_radiation', '%.0f'), ('cloud_cover', '%.0f'), ('wind_speed_10m', '%.1f')):
            v = c.wx_at(wx, hs + 1800, k)  # radiation: mean over this hour; others: value at mid-hour
            row.append(f % v if v is not None else '-')
        print('\t'.join(row))


if __name__ == '__main__':
    c.run(__doc__, 'a0_hourly_overview.tsv', main)
