"""Floor mass protection detail: conditions at mass-protection and periodic activations, and
heat delivered while already above the band (full period).

For each activation of the mass-protection and periodic-opening flags: air temperature minus
setpoint at start, last value of the HA derivative sensors (15 min, 3 h) before start.
Share of valve-ON minutes with T - setpoint > +band. Setpoint = climate attribute
'temperature' at that time.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c


def main(an):
    states, attrs, stats = an.history()
    t_end = an.t_end
    band = an.band
    for z, e in an.zones.items():
        Tser = c.numeric(states[e['temperature']])
        sps = an.setpoint_series(z)
        d15 = c.numeric(states[e['derivative_15min']])
        d3 = c.numeric(states[e['derivative_3h']])
        print(f'=== {z} ===')
        for name, fk in (('mass', 'flag_mass_protection'), ('periodic', 'flag_periodic')):
            acts = [a for a, b, s in c.onoff_intervals(states.get(e[fk], []), an.t_full0, t_end) if s == 'on']
            if not acts:
                print(f'  {name}: no activations')
                continue
            dev = [c.step_value(Tser, a) - c.step_value(sps, a) for a in acts]
            v15 = [c.step_value(d15, a) for a in acts]
            v3 = [c.step_value(d3, a) for a in acts]
            print(f'  {name}: n={len(acts)}; T - setpoint at activation: min {min(dev):+.2f}, median {c.median(dev):+.2f}, max {max(dev):+.2f}; '
                  f'derivative 15 min median {c.median([x for x in v15 if x is not None]):.0f} m°C/h, 3 h median {c.median([x for x in v3 if x is not None]):.0f} m°C/h')
            an.metric(f'a8.{z}.{name}.activations', len(acts), 'flag activations')
            an.metric(f'a8.{z}.{name}.dev_median_c', c.median(dev), 'median T - setpoint at activation [degC]')
        iv = [(a, b) for a, b, s in c.onoff_intervals(states[e['valve']], an.t_full0, t_end) if s == 'on']
        mins = [t for a, b in iv for t in range(a, b, 60)]
        devs = [c.step_value(Tser, t) - c.step_value(sps, t) for t in mins]
        hot = sum(1 for d in devs if d > band)
        inband = sum(1 for d in devs if abs(d) <= band)
        print(f'  valve ON minutes: {len(mins)}; with T > setpoint+{band:g}: {hot} ({hot/len(mins)*100:.0f}%); within +/-{band:g}: {inband} ({inband/len(mins)*100:.0f}%); below -{band:g}: {len(mins)-hot-inband}')
        an.metric(f'a8.{z}.valve_on_minutes', len(mins), 'valve ON minutes')
        an.metric(f'a8.{z}.valve_on_above_band_pct', hot / len(mins) * 100, 'share of valve ON minutes above the band [%]')


if __name__ == '__main__':
    c.run(__doc__, 'a8_mass_protection.txt', main)
