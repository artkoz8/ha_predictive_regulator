"""Valve cycles and the flag behind each opening (full period only).

For each valve ON interval, the cause is the set of control flags that were 'on' at
(start + 5 s) or turned on within 60 s before the start:
  request  = thermostat output flag   (zone key flag_request)
  mass     = floor mass protection    (zone key flag_mass_protection)
  periodic = opening after a long OFF (zone key flag_periodic)
  manual   = manual open flag         (zone key flag_manual)
Flag ON intervals are summarised separately (count, durations; mass protection in detail).
"""
import os
import sys
import collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c

FLAGS = (('request', 'flag_request'), ('mass', 'flag_mass_protection'), ('periodic', 'flag_periodic'), ('manual', 'flag_manual'))


def main(an):
    states, attrs, stats = an.history()
    t0 = an.t_full0
    t_end = an.t_end
    days = (t_end - t0) / 86400
    print(f'Period: {an.fmt(t0)} .. {an.fmt(t_end)} ({days:.2f} days)')

    for z, e in an.zones.items():
        print(f'\n=== {z} ({e["valve"]}) ===')
        iv = c.onoff_intervals(states[e['valve']], t0, t_end)
        on = [(a, b) for a, b, s in iv if s == 'on']
        off = [(a, b) for a, b, s in iv if s == 'off']
        other = [(a, b, s) for a, b, s in iv if s not in ('on', 'off')]
        on_t = sum(b - a for a, b in on)
        print(f'switchings (state changes): {len(iv)-1}; openings: {len(on)}; per day: {len(on)/days:.1f} openings')
        print(f'ON time share: {on_t/(t_end-t0)*100:.1f}%  (ON {on_t/3600:.1f} h of {(t_end-t0)/3600:.1f} h); other states: {other}')
        full_on = [(b - a) / 60 for a, b in on if b < t_end and a > t0]
        full_off = [(b - a) / 60 for a, b in off if b < t_end and a > t0]
        if full_on:
            print('ON length [min] quantiles 5/25/50/75/95: ' + ' '.join(f'{x:.1f}' for x in c.quantiles(full_on)) + f'  (n={len(full_on)}, min {min(full_on):.1f}, max {max(full_on):.1f})')
        if full_off:
            print('OFF length [min] quantiles 5/25/50/75/95: ' + ' '.join(f'{x:.1f}' for x in c.quantiles(full_off)) + f'  (n={len(full_off)}, min {min(full_off):.1f}, max {max(full_off):.1f})')
        longest = sorted(off, key=lambda x: x[0] - x[1])[:3]
        print('longest OFF: ' + '; '.join(f'{an.fmt(a)} .. {an.fmt(b)} ({(b-a)/3600:.1f} h)' for a, b in longest))
        m = f'a2.{z}.'
        an.metric(m + 'openings', len(on), 'valve openings')
        an.metric(m + 'openings_per_day', len(on) / days, 'valve openings per day')
        an.metric(m + 'on_share_pct', on_t / (t_end - t0) * 100, 'valve ON time share [%]')
        an.metric(m + 'on_median_min', c.median(full_on), 'median ON length [min]')
        an.metric(m + 'off_median_min', c.median(full_off), 'median OFF length [min]')

        flags = {k: states.get(e[key], []) for k, key in FLAGS}
        cause = collections.Counter()
        cause_dur = collections.defaultdict(list)
        for a, b in on:
            cs = []
            for k, ser in flags.items():
                if c.step_value(ser, a + 5) == 'on' or any(s == 'on' and a - 60 <= t <= a + 5 for t, s in ser):
                    cs.append(k)
            key = '+'.join(cs) if cs else 'no flag (e.g. start/other)'
            cause[key] += 1
            cause_dur[key].append((b - a) / 60)
        for k, n in cause.most_common():
            print(f'  opening cause {k}: {n} times, median ON {c.median(cause_dur[k]):.1f} min')
            an.metric(m + 'cause.' + k.split(' ')[0], n, 'openings by cause')

        for k, ser in flags.items():
            fiv = [(a, b) for a, b, s in c.onoff_intervals(ser, t0, t_end) if s == 'on']
            if not ser:
                print(f'  flag {k}: no data')
                continue
            durs = [(b - a) / 60 for a, b in fiv]
            tot = sum(b - a for a, b in fiv)
            print(f'  flag {k}: {len(fiv)} activations, total {tot/3600:.2f} h ({tot/(t_end-t0)*100:.1f}%), lengths [min]: ' +
                  (' '.join(f'{x:.0f}' for x in sorted(set(round(d) for d in durs))) if durs else '-'))
            an.metric(m + f'flag.{k}.count', len(fiv), 'flag activations')
            an.metric(m + f'flag.{k}.hours', tot / 3600, 'flag ON time [h]')
            if k == 'mass' and fiv:
                gaps = [(b2[0] - b1[1]) / 60 for b1, b2 in zip(fiv, fiv[1:])]
                per_day = collections.Counter(an.local_date(a) for a, b in fiv)
                print('     gaps between activations [min] q 5/25/50/75/95: ' + (' '.join(f'{x:.0f}' for x in c.quantiles(gaps)) if gaps else '-'))
                print(f'     activations per local day: {dict(sorted((str(k2), v) for k2, v in per_day.items()))}')
                print(f'     first/last: {an.fmt(fiv[0][0])} / {an.fmt(fiv[-1][0])}')
                print(f'     local hours of activations: {sorted(collections.Counter(an.local_hour(a) for a, b in fiv).items())}')
        # per local day duty
        per = collections.defaultdict(float)
        for a, b in on:
            t = a
            while t < b:
                nxt = min(b, t + 60)
                per[an.local_date(t)] += nxt - t
                t = nxt
        dd = collections.defaultdict(float)
        for t in range(t0, t_end, 60):
            dd[an.local_date(t)] += 60
        print('  ON share per local day: ' + '; '.join(f'{d}: {per[d]/dd[d]*100:.0f}% of {dd[d]/3600:.1f} h' for d in sorted(dd)))


if __name__ == '__main__':
    c.run(__doc__, 'a2_valve_cycles.txt', main)
