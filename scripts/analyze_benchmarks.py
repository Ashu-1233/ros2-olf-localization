#!/usr/bin/env python3
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def load_rows(csv_path: Path):
    if not csv_path.exists():
        return []
    with csv_path.open('r', newline='') as f:
        return list(csv.DictReader(f))


def main() -> None:
    ws_root = Path.home() / 'olf_ws'
    csv_root = ws_root / 'benchmarks/csv'
    out_dir = ws_root / 'benchmarks/summary'
    out_dir.mkdir(parents=True, exist_ok=True)

    scenario_dirs = sorted([p for p in csv_root.iterdir() if p.is_dir()])
    if not scenario_dirs:
        print('No benchmark CSVs found under benchmarks/csv/. Run run_benchmarks.py first.')
        return

    summary_rows = []
    fig, axes = plt.subplots(len(scenario_dirs), 2, figsize=(12, 3.6 * len(scenario_dirs)), squeeze=False)

    for idx, sdir in enumerate(scenario_dirs):
        name = sdir.name
        gas_rows = load_rows(sdir / 'gas_reading.csv')
        status_rows = load_rows(sdir / 'search_status.csv')

        gas_t = np.array([float(r['t_sec']) for r in gas_rows]) if gas_rows else np.array([])
        conc = np.array([float(r['concentration']) for r in gas_rows]) if gas_rows else np.array([])
        det = np.array([int(r['detected']) for r in gas_rows]) if gas_rows else np.array([])

        st_t = np.array([float(r['t_sec']) for r in status_rows]) if status_rows else np.array([])
        dist = np.array([float(r['distance_to_source']) for r in status_rows]) if status_rows else np.array([])
        wall_frac = float(status_rows[-1]['wall_residence_fraction']) if status_rows else 0.0
        tumbles = int(status_rows[-1]['tumble_count']) if status_rows else 0
        traps = int(status_rows[-1]['trap_events']) if status_rows else 0
        found = bool(int(status_rows[-1]['source_found'])) if status_rows else False

        det_rate = float(det.mean() * 100.0) if det.size else 0.0
        peak_conc = float(conc.max()) if conc.size else 0.0
        min_dist = float(dist.min()) if dist.size else float('nan')

        summary_rows.append({
            'scenario': name,
            'detection_rate_pct': f'{det_rate:.1f}',
            'peak_concentration': f'{peak_conc:.3f}',
            'min_distance_m': f'{min_dist:.2f}',
            'wall_residence_frac': f'{wall_frac:.3f}',
            'tumble_count': tumbles,
            'trap_events': traps,
            'source_found': int(found),
        })

        ax_gas = axes[idx, 0]
        if gas_t.size:
            ax_gas.plot(gas_t, conc, color='#0f766e', linewidth=1.8, label='Concentration')
            ax_gas.fill_between(gas_t, 0, conc, where=det > 0, color='#14b8a6', alpha=0.25, label='Detected')
        ax_gas.set_title(f'{name} — Plume Concentration', fontweight='bold', color='#111827')
        ax_gas.set_xlabel('Time (s)')
        ax_gas.set_ylabel('Conc.')
        ax_gas.grid(True, alpha=0.3)
        ax_gas.legend(loc='upper right', fontsize=8)

        ax_dist = axes[idx, 1]
        if st_t.size:
            ax_dist.plot(st_t, dist, color='#b45309', linewidth=1.8, label='Distance to Source')
        ax_dist.set_title(f'{name} — Distance & Tumbles ({tumbles})', fontweight='bold', color='#111827')
        ax_dist.set_xlabel('Time (s)')
        ax_dist.set_ylabel('Distance (m)')
        ax_dist.grid(True, alpha=0.3)

    summary_csv = out_dir / 'summary_metrics.csv'
    with summary_csv.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
        writer.writeheader()
        writer.writerows(summary_rows)

    plt.tight_layout()
    plot_path = out_dir / 'zeroth_review_benchmarks.png'
    plt.savefig(plot_path, dpi=220)
    plt.close(fig)

    print('\nScenario | Det% | PeakConc | MinDist(m) | WallFrac | Tumbles | Traps | Found')
    print('-' * 82)
    for r in summary_rows:
        print(
            f"{r['scenario']:<8} | {r['detection_rate_pct']:>4} | {r['peak_concentration']:>8} | "
            f"{r['min_distance_m']:>10} | {r['wall_residence_frac']:>8} | {r['tumble_count']:>7} | "
            f"{r['trap_events']:>5} | {r['source_found']:>5}"
        )
    print(f'\nSaved summary CSV: {summary_csv}')
    print(f'Saved plot:        {plot_path}')


if __name__ == '__main__':
    main()
