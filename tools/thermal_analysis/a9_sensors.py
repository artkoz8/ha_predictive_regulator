"""Sensor reporting step and resolution ('before' start .. end of data, numeric values only).

Interval between consecutive numeric records (s) and absolute change between records, plus
unavailable/unknown markers after the start of the 'before' period. HA records value
changes only, so intervals are intervals between changes, not between radio reports.
"""
import os
import sys
import collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as c


def main(an):
    states, attrs, stats = an.history()
    for z, e in an.zones.items():
        for k, key in (('temp', 'temperature'), ('hum', 'humidity')):
            r = c.numeric(states[e[key]])
            v = [(t, x) for t, x in r if x is not None and t >= an.t_before0]
            dts = [b[0] - a[0] for a, b in zip(v, v[1:])]
            dv = collections.Counter(round(abs(b[1] - a[1]), 3) for a, b in zip(v, v[1:]))
            bad = [an.fmt(t) for t, x in r if x is None and t >= an.t_before0]
            q = c.quantiles(dts)
            print(f'{z} {k}: n={len(v)} records; interval [s] q 5/25/50/75/95: ' + ' '.join(f'{x:.0f}' for x in q) +
                  f', max {max(dts)}; most frequent changes: {dv.most_common(5)}; smallest non-zero change: '
                  f'{min(d for d in dv if d > 0)}; unavailable/unknown: {bad or "none"}')
            an.metric(f'a9.{z}.{k}.records', len(v), 'numeric records in the analysed span')
            an.metric(f'a9.{z}.{k}.interval_median_s', q[2], 'median interval between records [s]')
            an.metric(f'a9.{z}.{k}.unavailable', len(bad), 'unavailable/unknown markers')


if __name__ == '__main__':
    c.run(__doc__, 'a9_sensors.txt', main)
