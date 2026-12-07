"""Real SFINCS runs on an artificial grid; never a Nowshera forecast."""
from __future__ import annotations
import json
import sys
import time
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import xarray as xr
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.simulation.interventions.service import DEFAULT_BARRIER, SOURCE, _run_one, prepare_scenario_pair, compare_flood_outputs
from backend.simulation.service import SimulationService
from scripts.module12.common import OUT, FIGURES, save


def checked_output(directory: Path) -> dict:
    path = directory / 'sfincs_map.nc'
    if not path.is_file():
        raise FileNotFoundError(path)
    with xr.open_dataset(path) as ds:
        if int(ds['crs'].item()) != 32642 or int(ds['status'].values[0]) != 0:
            raise ValueError('SFINCS output has invalid CRS or status')
        depth = ds['h'].values
        if not np.isfinite(depth).all() or np.nanmin(depth) < -1e-6 or ds.sizes.get('time') != 7:
            raise ValueError('SFINCS output is unstable or incomplete')
        result = {'runtime_reported_s': float(ds['total_runtime'].values[0]),
                  'max_depth_m': float(np.nanmax(ds['hmax'].values)),
                  'map_time_steps': int(ds.sizes['time']), 'active_cells': int((ds['msk'].values == 1).sum())}
    log = (directory / 'sfincs.log').read_text(encoding='utf-8', errors='replace')
    if 'Simulation finished' not in log or any(word in log.lower() for word in ('instability', 'stopdepth exceeded')):
        raise ValueError('Solver log indicates incomplete or unstable run')
    return result


def run_case(source: Path, output: Path, solver: Path) -> dict:
    cache = output / 'evaluation_runtime.json'
    if output.exists() and cache.is_file():
        result = json.loads(cache.read_text(encoding='utf-8'))
        return {**result, **checked_output(output), 'reused_cached_run': True}
    if output.exists():
        raise ValueError(f'Incomplete previous solver output at {output}')
    started = time.perf_counter()
    run = _run_one(source, output, solver)
    elapsed = time.perf_counter() - started
    result = {'wall_runtime_s': round(elapsed, 4), 'solver_revision': run['solver_revision'],
              'map_sha256': run['map_sha256'], 'reused_cached_run': False}
    cache.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    return {**result, **checked_output(output)}


def evaluate() -> dict:
    solver = SimulationService()._solver()
    marker = json.loads((ROOT / 'results/module4/latest_job.json').read_text(encoding='utf-8'))['job_id']
    reference = ROOT / 'results/module4' / marker
    saved_baseline = reference / 'baseline'
    saved_barrier = reference / 'barrier'
    baseline_info = checked_output(saved_baseline)
    barrier_info = checked_output(saved_barrier)
    cache = OUT / 'cache/solver'
    cache.mkdir(parents=True, exist_ok=True)
    repeated = cache / 'baseline_repeat'
    repeated_info = run_case(SOURCE, repeated, solver)
    with xr.open_dataset(saved_baseline / 'sfincs_map.nc') as original, xr.open_dataset(repeated / 'sfincs_map.nc') as replay:
        repeat_difference = float(np.nanmax(np.abs(original['h'].values - replay['h'].values)))
    if repeat_difference > 1e-6:
        raise ValueError(f'Baseline replay differs by {repeat_difference} m')
    records = []
    baseline_pair, original_arrays = compare_flood_outputs(saved_baseline, saved_barrier)
    records.append({'crest_m': DEFAULT_BARRIER['crest_elevation_m'], 'source': 'module4_saved',
                    'barrier_runtime_reported_s': barrier_info['runtime_reported_s'],
                    'flood_area_change_m2': baseline_pair['flood_area_change_m2'],
                    'maximum_depth_increase_m': baseline_pair['maximum_depth_increase_m'],
                    'maximum_depth_decrease_m': baseline_pair['maximum_depth_decrease_m'],
                    'increased_depth_area_m2': baseline_pair['increased_depth_area_m2'],
                    'decreased_depth_area_m2': baseline_pair['decreased_depth_area_m2'],
                    'max_abs_difference_m': baseline_pair['maximum_absolute_difference_m']})
    for crest in (0.05, 0.10, 0.20, 0.50):
        name = f'crest_{int(crest * 100):02d}cm'
        pair = cache / name
        inputs = pair / 'inputs'
        outputs = pair / 'barrier'
        config = {**DEFAULT_BARRIER, 'crest_elevation_m': crest}
        if not inputs.exists():
            prepare_scenario_pair(config, inputs)
        info = run_case(inputs / 'barrier', outputs, solver)
        summary, _ = compare_flood_outputs(repeated, outputs)
        records.append({'crest_m': crest, 'source': 'module12_new_synthetic_run',
                        'barrier_wall_runtime_s': info['wall_runtime_s'],
                        'barrier_runtime_reported_s': info['runtime_reported_s'],
                        'flood_area_change_m2': summary['flood_area_change_m2'],
                        'maximum_depth_increase_m': summary['maximum_depth_increase_m'],
                        'maximum_depth_decrease_m': summary['maximum_depth_decrease_m'],
                        'increased_depth_area_m2': summary['increased_depth_area_m2'],
                        'decreased_depth_area_m2': summary['decreased_depth_area_m2'],
                        'max_abs_difference_m': summary['maximum_absolute_difference_m'],
                        'reused_cached_run': info['reused_cached_run']})
    records.sort(key=lambda item: item['crest_m'])
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
    axes[0].plot([x['crest_m'] for x in records], [x['max_abs_difference_m'] for x in records], 'o-', color='#1679b5')
    axes[0].set(xlabel='Artificial weir crest (m)', ylabel='Max absolute depth change (m)', title='Depth sensitivity')
    axes[1].plot([x['crest_m'] for x in records], [x['flood_area_change_m2'] for x in records], 'o-', color='#b45b2e')
    axes[1].set(xlabel='Artificial weir crest (m)', ylabel='Flooded area change (m2)', title='Area sensitivity at 0.05 m')
    fig.suptitle('SFINCS synthetic grid only')
    fig.tight_layout(); fig.savefig(FIGURES / 'simulation_sensitivity.png', dpi=150); plt.close(fig)
    delta = np.where(original_arrays['valid'], original_arrays['difference'], np.nan)
    limit = max(0.01, float(np.nanmax(np.abs(delta))))
    fig, ax = plt.subplots(figsize=(7, 4))
    image = ax.imshow(delta, origin='lower', cmap='RdBu_r', vmin=-limit, vmax=limit, interpolation='nearest')
    ax.set(title='Saved barrier minus baseline: artificial grid', xlabel='Grid column', ylabel='Grid row')
    fig.colorbar(image, ax=ax, label='Max depth difference (m)')
    fig.tight_layout(); fig.savefig(FIGURES / 'barrier_depth_difference.png', dpi=150); plt.close(fig)
    result = {'status': 'PASS', 'classification': 'synthetic_technical_evaluation_only',
              'reference_module4_job': marker, 'baseline_original': baseline_info,
              'baseline_repeat': repeated_info, 'baseline_repeat_max_abs_depth_difference_m': repeat_difference,
              'crest_sensitivity': records, 'flood_threshold_m': 0.05, 'change_tolerance_m': 0.01,
              'mass_balance_closure': 'BLOCKED: no complete volume and boundary-flux budget in saved NetCDF files',
              'warning': 'Artificial grid, bed, forcing, datum and year 2000 times; no historical Nowshera inference'}
    save('simulation_evaluation.json', result)
    return result

if __name__ == '__main__':
    print(json.dumps(evaluate(), indent=2))
