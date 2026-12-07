"""Independently check cached hypothetical assignments and compare the greedy baseline."""
from __future__ import annotations
import json
import sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.optimization.models import Scenario
from backend.optimization.solver import verify_assignments, summarize
from scripts.module12.common import FIGURES, save


def evaluate() -> dict:
    stored = json.loads((ROOT / 'data/processed/module8/optimization_results.json').read_text(encoding='utf-8'))['results']
    matrices = json.loads((ROOT / 'data/processed/module8/travel_cost_matrices.json').read_text(encoding='utf-8'))['matrices']
    records = []
    for scenario_id, result in stored.items():
        scenario = Scenario.model_validate(result['assumptions'])
        matrix = matrices[scenario_id]['matrix']
        opt, greedy = result['optimization'], result['greedy_baseline']
        for item in (opt, greedy):
            verify_assignments(scenario, matrix, item['assignments'])
            if summarize(scenario, matrix, item['assignments']) != item['metrics']:
                raise ValueError(f'Saved assignment metrics changed: {scenario_id}')
        if opt['solver_status'] != 'OPTIMAL' or opt['stage1_status'] != 'OPTIMAL' or opt['stage2_status'] != 'OPTIMAL':
            raise ValueError(f'Unproven optimizer status: {scenario_id}')
        if opt['objective_value']['weighted_demand_served'] != opt['metrics']['weighted_demand_served']:
            raise ValueError(f'Objective inconsistent: {scenario_id}')
        records.append({'scenario_id': scenario_id, 'policy': scenario.routing_policy,
                        'team_count': len(scenario.teams), 'destination_count': len(scenario.destinations),
                        'solver_status': opt['solver_status'], 'solver_runtime_s': opt['solver_runtime_s'],
                        'assignments': [{key: assignment[key] for key in ('team_id', 'destination_id', 'units', 'route_id')}
                                        for assignment in opt['assignments']],
                        'optimized': opt['metrics'], 'greedy': greedy['metrics']})
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 4.4))
    x = list(range(len(records)))
    ax.bar([i-.18 for i in x], [r['optimized']['weighted_demand_served'] for r in records], .35, label='CP-SAT')
    ax.bar([i+.18 for i in x], [r['greedy']['weighted_demand_served'] for r in records], .35, label='Greedy')
    ax.set_xticks(x, [r['scenario_id'].replace('_','\n') for r in records]); ax.set_ylabel('Priority-weighted abstract demand served')
    ax.set_title('Hypothetical rescue assignments; no actual dispatch'); ax.legend()
    fig.tight_layout(); fig.savefig(FIGURES / 'optimization_baseline_comparison.png', dpi=150); plt.close(fig)
    output = {'status': 'PASS', 'classification': 'hypothetical_operational_experiments', 'independent_constraint_checks': True,
              'scenarios': records, 'warning': 'Demand, teams, and priorities are artificial; routes are candidates only.'}
    save('optimization_evaluation.json', output)
    return output

if __name__ == '__main__':
    print(json.dumps(evaluate(), indent=2))
