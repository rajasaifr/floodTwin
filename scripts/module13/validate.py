"""Final local-demo artifact, API, source-label and secret-exposure checks."""
from __future__ import annotations
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from fastapi.testclient import TestClient
from backend.api.main import app

OUT = ROOT / 'results/module13'
OUT.mkdir(parents=True, exist_ok=True)
def read(path: str) -> dict:
    return json.loads((ROOT / path).read_text(encoding='utf-8'))
def require(condition: bool, description: str):
    if not condition: raise AssertionError(description)

def validate() -> dict:
    previous = read('results/module12/dashboard_performance.json')
    dev = read('results/module13/dev_performance_cold.json')
    prod = read('results/module13/browser_validation.json')
    module12 = read('results/module12/evaluation_summary.json')
    require(previous['status'] == dev['status'] == prod['status'] == 'PASS', 'Browser status')
    require(not prod['page_errors'] and not prod['unexpected_failed_api'], 'Production browser errors')
    require(prod['rendered_feature_count'] > 0 and prod['canvas_height_px'] > 400, 'Map canvas not visibly rendered')
    require(prod['guided_scenes'] == 7 and prod['synthetic_separate'] and prod['mobile_navigation'] and prod['offline_basemap_fallback'], 'Demo coverage')
    before = previous['timings_ms']['initial_dashboard_ms']
    after = dev['timings_ms']['initial_dashboard_ms']
    require(before > 0 and after > 0, 'Initial timings missing')
    shell_kb=round(next((ROOT/'frontend/dist/assets').glob('index-*.js')).stat().st_size/1000,2)
    compare = {'classification':'single_run_local_browser_comparison',
               'module12_old_layer_request_metric_ms':before,
               'module13_development_rendered_map_ms':after,
               'module13_production_rendered_map_ms':prod['timings_ms']['initial_dashboard_ms'],
               'direct_speedup_claim_supported':False,
               'reason':'Module 12 checked requested layers but its screenshot had a blank canvas; Module 13 requires visible rendered features. The end points differ.',
               'caution':'Each new timing is one local run; caching, tiles, server state and hardware affect elapsed time.',
               'module12_initial_js_kb':1625.77,
               'module13_initial_shell_js_kb':shell_kb,
               'initial_js_size_reduction_percent':round((1625.77-shell_kb)/1625.77*100,2)}
    (OUT/'performance_comparison.json').write_text(json.dumps(compare,indent=2)+'\n',encoding='utf-8')
    client=TestClient(app)
    paths=['/','/health','/dashboard/layers/study_area','/dashboard/layers/satellite_water',
           '/dashboard/synthetic/frames/difference/0','/dashboard/synthetic/comparison',
           '/impact/summary','/routing/status','/optimization/results/limited_resources','/commander/status']
    api={path:client.get(path).status_code for path in paths}
    require(all(code==200 for code in api.values()), f'API failures {api}')
    workers=list((ROOT/'frontend/dist/assets').glob('maplibre-gl-worker-*.mjs'))
    require(len(workers)==1,'MapLibre worker asset missing')
    worker_response=client.get(f'/assets/{workers[0].name}')
    require(worker_response.status_code==200 and worker_response.headers['content-type'].startswith('text/javascript'),'MapLibre worker MIME or delivery failed')
    require(client.get('/dashboard/synthetic/frames/difference/0').json()['classification']=='synthetic_technical_test_only','Synthetic label')
    require(module12['status']=='PASS' and len(module12['workflows'])==4,'Module 12 regression')
    require((ROOT/'.gitignore').read_text(encoding='utf-8').splitlines().count('.env')==1, 'Secret ignore rule')
    from dotenv import dotenv_values
    key=dotenv_values(ROOT/'.env').get('GEMINI_API_KEY') if (ROOT/'.env').is_file() else None
    public_files=[p for p in (ROOT/'frontend/dist').rglob('*') if p.is_file()]
    require(not key or all(key.encode() not in p.read_bytes() for p in public_files),'Gemini key leaked into built frontend')
    screenshots={p.name:p.stat().st_size for p in (OUT/'demo_screenshots').glob('*.png')}
    require(all(name in screenshots and screenshots[name]>10_000 for name in ('overview.png','routing.png','synthetic.png','mobile.png')),'Screenshots missing')
    api_latencies=[value for samples in prod['api_latencies_ms'].values() for value in samples]
    summary={'status':'PASS','module':13,'classification':'local_hackathon_research_demo',
             'checks':{'production_frontend_and_worker':'PASS','backend_api':'PASS','guided_demo':'PASS',
                       'mobile_and_browser':'PASS','synthetic_separation':'PASS','secret_scan':'PASS',
                       'performance_records':'PASS','module12_regression':'PASS'},
             'api_status_codes':api,'browser_timings_ms':prod['timings_ms'],
             'browser_api_requests_measured':len(api_latencies),
             'browser_api_latency_median_ms':round(statistics.median(api_latencies),3) if api_latencies else None,
             'performance_comparison':compare,'screenshot_files':screenshots,
             'blocked':['Historical Nowshera SFINCS reconstruction','Local satellite accuracy metrics','Verified road passability or actual rescue outcomes'],
             'public_deployment':'NOT_PERFORMED_requires_explicit_user_approval'}
    (OUT/'final_validation.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    return summary

if __name__=='__main__': print(json.dumps(validate(),indent=2))
