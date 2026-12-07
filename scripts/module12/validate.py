"""Cross-module evidence checks and machine-readable Module 12 report."""
from __future__ import annotations
import csv
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from fastapi.testclient import TestClient
from scripts.module12.common import OUT, FIGURES, read, save

def check(condition, message):
    if not condition: raise ValueError(message)

def validate():
    parts = {key:read(f'{key}_evaluation.json') for key in
             ('simulation','satellite','impact','routing','optimization','commander','dashboard')}
    for key, record in parts.items(): check(record['status'] == 'PASS', f'{key} evaluation failed')
    sim, sat, impact, routing, opt, commander, dashboard = (parts[key] for key in parts)
    check(sim['classification'].startswith('synthetic') and sim['baseline_repeat_max_abs_depth_difference_m'] == 0, 'SFINCS repeat')
    check(sat['iou'] is None and sat['f1'] is None and 'BLOCKED' in sat['local_accuracy_metrics'], 'Invalid accuracy claim')
    check(sat['measurements']['detected_pixels'] * sat['measurements']['pixel_area_m2'] == sat['measurements']['detected_area_m2'], 'Area mismatch')
    check(any(abs(row['direct_road_km_with_1mm_edge_buffer'] - impact['original_module6_direct_road_km']) < 1e-9
              for row in impact['sensitivity'] if row['score_threshold'] == .25), 'Module 6 road mismatch')
    check(routing['nodes'] > 0 and routing['directed_edges'] > 0 and routing['pairs'], 'Route graph missing')
    check(all(item['solver_status'] == 'OPTIMAL' for item in opt['scenarios']), 'Unproven solver status')
    check(commander['live_tool_roundtrips'] == 9 and commander['api_calls_in_this_evaluation'] == 0, 'Commander record')
    check(not dashboard['page_errors'] and not dashboard['unexpected_api_failures'], 'Browser errors')
    client = TestClient(__import__('backend.api.main', fromlist=['app']).app)
    urls = ['/health','/satellite/status','/impact/summary','/routing/network',
            '/optimization/status','/commander/status','/dashboard/synthetic/status']
    api = {url: client.get(url).status_code for url in urls}
    check(all(code == 200 for code in api.values()), f'API check failed {api}')
    figures = ['simulation_sensitivity.png','barrier_depth_difference.png','satellite_descriptive_areas.png',
               'impact_threshold_sensitivity.png','routing_policy_distances.png',
               'optimization_baseline_comparison.png','system_response_times.png']
    check(all((FIGURES / name).is_file() and (FIGURES / name).stat().st_size > 1000 for name in figures), 'Figure missing')
    workflows = {
        'satellite_intelligence': {'status':'PASS', 'stages':['dated_raster_and_model_scores','mask_and_positive_overlap','impact_overlay','dashboard_api'],
                                   'limits':['formal_accuracy_BLOCKED','damage_unverified']},
        'emergency_response': {'status':'PASS','stages':['exploratory_road_exposure','candidate_route','hypothetical_assignment','recorded_live_grounded_commander'],
                               'limits':['closures_unverified','real_demand_unavailable']},
        'flood_intervention': {'status':'PASS','stages':['synthetic_SFINCS_repeat','synthetic_weir_sensitivity','comparison','separate_dashboard_view'],
                               'limits':['historical_reconstruction_BLOCKED','mass_balance_closure_BLOCKED']},
        'ai_commander': {'status':'PASS','stages':['recorded_natural_question','validated_read_only_tool','grounded_number','evidence_and_warnings'],
                         'limits':['broad_natural_language_reliability_unproven']}}
    save('workflow_results.json', {'classification':'integration_evaluation_with_blocked_science', 'api_status_codes':api,'workflows':workflows})
    rows=[]
    for key,value in dashboard['timings_ms'].items(): rows.append({'component':f'dashboard:{key}','value':value,'unit':'ms','method':'single_headless_edge_run'})
    for pair in routing['pairs']:
        for policy,route in pair['routes'].items(): rows.append({'component':f"routing:{pair['pair_id']}:{policy}", 'value':route['measured_compute_ms'],'unit':'ms','method':'recomputed_cached_graph'})
    for scenario in opt['scenarios']: rows.append({'component':f"solver:{scenario['scenario_id']}", 'value':scenario['solver_runtime_s'],'unit':'s','method':'recorded_CP_SAT_two_stage'})
    rows.append({'component':'satellite:inference','value':sat['recorded_inference_seconds'],'unit':'s','method':'recorded_cuda_run'})
    with (OUT/'performance_metrics.csv').open('w',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=('component','value','unit','method'));writer.writeheader();writer.writerows(rows)
    summary={'status':'PASS','module':12,'component_evaluations':{key:value['status'] for key,value in parts.items()},
             'workflows':{key:value['status'] for key,value in workflows.items()},'api_status_codes':api,
             'figure_count':len(figures),'performance_records':len(rows),
             'blocked': ['Historical SFINCS reconstruction and conservation closure: boundary, stage datum, bathymetry and full flux budget missing',
                         'Local satellite IoU/precision/recall/F1: confirmed negative reference coverage and matched acquisition unavailable',
                         'Operational route safety, damage and real rescue outcomes unverified'],
             'classification':'research_prototype_no_operational_forecast'}
    save('evaluation_summary.json',summary)
    return summary

if __name__=='__main__': print(json.dumps(validate(),indent=2))
