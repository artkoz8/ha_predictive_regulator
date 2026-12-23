"""Run every analysis script (a0..a10) with the same --data-dir/--config/--out-dir.

Usage: python3 run_all.py --data-dir DIR --out-dir DIR [--config FILE]
Stops at the first failing script and returns its exit code.
"""
import argparse
import os
import subprocess
import sys

SCRIPTS = (
    'a0_hourly_overview.py', 'a1_statistics.py', 'a2_valve_cycles.py', 'a3_derivatives_inertia.py',
    'a4_weather.py', 'a5_fireplace.py', 'a6_occupancy.py', 'a7_long_term_stats.py',
    'a8_mass_protection.py', 'a9_sensors.py', 'a10_review_checks.py',
)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--data-dir', required=True)
    ap.add_argument('--out-dir', required=True)
    ap.add_argument('--config')
    args = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    extra = ['--config', args.config] if args.config else []
    for s in SCRIPTS:
        cmd = [sys.executable, os.path.join(here, s), '--data-dir', args.data_dir, '--out-dir', args.out_dir] + extra
        rc = subprocess.call(cmd)
        if rc:
            print(f'{s} failed with exit code {rc}', file=sys.stderr)
            return rc
    return 0


if __name__ == '__main__':
    sys.exit(main())
