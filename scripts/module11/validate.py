"""Recheck cached Module 11 API artifacts and saved verification results without live API calls."""
from __future__ import annotations
import json
import sys
from pathlib import Path
from fastapi.testclient import TestClient
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.api.main import app


def validate() -> dict:
    checks = {}
    client = TestClient(app)
    for path in ('/health', '/dashboard/layers/study_area', '/dashboard/layers/river',
                 '/dashboard/layers/satellite_water', '/dashboard/layers/exposed_roads',
                 '/dashboard/rasters/satellite_vv.png', '/dashboard/rasters/satellite_mask.png',
                 '/dashboard/rasters/satellite_probability.png', '/dashboard/synthetic/frames/smoke/0',
                 '/dashboard/synthetic/frames/baseline/0', '/dashboard/synthetic/frames/barrier/0',
                 '/dashboard/synthetic/frames/difference/0', '/dashboard/synthetic/comparison',
                 '/impact/summary', '/routing/status', '/optimization/status', '/commander/status'):
        result = client.get(path)
        checks[path] = 'PASS' if result.status_code == 200 else f'FAIL HTTP {result.status_code}'
    browser = json.loads((ROOT / 'results/module11/browser_test_results.json').read_text(encoding='utf-8'))
    checks['browser_interactions'] = 'PASS' if browser.get('status') == 'PASS' and not browser['checks']['pageErrors'] and not browser['checks']['failedApi'] else 'FAIL'
    gemini = json.loads((ROOT / 'results/module11/live_gemini_tools.json').read_text(encoding='utf-8'))
    checks['gemini_remaining_eight'] = 'PASS' if len(gemini['tools']) == 8 and all(item['status'] == 'PASS' for item in gemini['tools']) else 'FAIL'
    checks['gemini_multi_turn'] = gemini['multi_turn']['status']
    impact_live = json.loads((ROOT / 'results/module10/live_gemini_smoke.json').read_text(encoding='utf-8'))
    checks['gemini_impact'] = impact_live['status']
    docs = ['MODULE11_DASHBOARD_ARCHITECTURE.md', 'MODULE11_USER_GUIDE.md', 'MODULE11_INTEGRATION_TESTS.md', 'MODULE11_KNOWN_LIMITATIONS.md']
    checks['documentation'] = 'PASS' if all((ROOT / 'docs' / name).is_file() for name in docs) else 'FAIL'
    bundle = ROOT / 'frontend/dist'
    checks['frontend_bundle'] = 'PASS' if (bundle / 'index.html').is_file() and not any(
        b'GEMINI_API_KEY' in p.read_bytes() or b'OPENAI_API_KEY' in p.read_bytes() for p in bundle.rglob('*.js')) else 'FAIL'
    return {'module': 11, 'status': 'PASS' if all(value == 'PASS' for value in checks.values()) else 'FAIL', 'checks': checks,
            'scientific_gaps': ['historical_SFINCS_reconstruction_blocked', 'local_satellite_accuracy_blocked']}

if __name__ == '__main__':
    result = validate()
    destination = ROOT / 'results/module11/validation.json'
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['status'] == 'PASS' else 1)
