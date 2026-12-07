"""Recompute candidate routes on the saved Nowshera graph with measured latency."""
from __future__ import annotations
import json
import sys
import time
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.routing.service import get_engine
from scripts.module12.common import FIGURES, save


def evaluate() -> dict:
    original = json.loads((ROOT / 'data/processed/module7/route_experiments.json').read_text(encoding='utf-8'))
    start = time.perf_counter()
    engine = get_engine()
    graph_load_s = time.perf_counter() - start
    records = []
    for pair in original['pairs']:
        routes = {}
        for policy in ('normal', 'cautious', 'conservative'):
            started = time.perf_counter()
            route = engine.route(pair['origin']['coordinate'], pair['destination']['coordinate'], policy)
            elapsed_ms = (time.perf_counter() - started) * 1000
            saved = pair['comparison']['routes'][policy]
            if route['reachable'] != saved['reachable']:
                raise ValueError(f"Reachability changed for {pair['id']} {policy}")
            if route['reachable'] and abs(route['distance_km'] - saved['distance_km']) > 0.000001:
                raise ValueError(f"Route distance changed for {pair['id']} {policy}")
            routes[policy] = {key: route.get(key) for key in ('reachable', 'distance_km', 'estimated_time_min',
                'potentially_exposed_km', 'near_detected_water_km', 'unknown_coverage_km', 'reason')}
            routes[policy]['measured_compute_ms'] = round(elapsed_ms, 3)
        records.append({'pair_id': pair['id'], 'origin_osm_id': pair['origin']['osm_id'],
                        'destination_osm_id': pair['destination']['osm_id'], 'routes': routes})
    first = original['pairs'][0]
    started = time.perf_counter()
    alternatives = engine.alternatives(first['origin']['coordinate'], first['destination']['coordinate'], 'cautious', limit=3)
    alternative_ms = (time.perf_counter() - started) * 1000
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(8, 4.2))
    policies = ('normal', 'cautious', 'conservative')
    x = range(len(records))
    for offset, policy in enumerate(policies):
        values = [item['routes'][policy]['distance_km'] if item['routes'][policy]['reachable'] else 0 for item in records]
        ax.bar([index + (offset - 1) * .25 for index in x], values, .24, label=policy)
    ax.set_xticks(list(x), [item['pair_id'].replace('_', '\n') for item in records])
    ax.set(ylabel='Candidate route distance (km)', title='Mapped road-policy comparison; zero bar means unreachable')
    ax.legend(); fig.tight_layout(); fig.savefig(FIGURES / 'routing_policy_distances.png', dpi=150); plt.close(fig)
    return save_result(graph_load_s, engine.graph.number_of_nodes(), engine.graph.number_of_edges(), records, alternatives, alternative_ms)


def save_result(graph_load_s, nodes, edges, records, alternatives, alternative_ms):
    result = {'status': 'PASS', 'classification': 'candidate_routes_not_verified_safe',
              'graph_load_s': round(graph_load_s, 4), 'nodes': nodes, 'directed_edges': edges,
              'pairs': records, 'cautious_alternative_count': len(alternatives.get('routes', [])),
              'alternative_compute_ms': round(alternative_ms, 3),
              'diversity_rule': alternatives.get('diversity_rule'),
              'warning': 'Potential exposure comes from exploratory satellite-model water; speed and passability are unverified'}
    save('routing_evaluation.json', result)
    return result

if __name__ == '__main__':
    print(json.dumps(evaluate(), indent=2))
