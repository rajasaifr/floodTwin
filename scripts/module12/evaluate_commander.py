"""Audit recorded live Gemini evidence and offline adversarial results without API calls."""
from __future__ import annotations
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.module12.common import save

def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))

def evaluate():
    smoke = load('results/module10/live_gemini_smoke.json')
    live = load('results/module11/live_gemini_tools.json')
    adversarial = load('results/module10/adversarial_results.json')
    tools = live['tools']
    if len(tools) != 8 or not all(item['status'] == 'PASS' and item['arguments_valid'] and
                                  item['source_id'] and item['warnings_preserved'] and item['final_explanation']
                                  for item in tools):
        raise ValueError('Recorded eight-tool verification incomplete')
    if smoke['status'] != 'PASS' or smoke['verified_road_intersection_km'] != 0.475133 or not smoke['evidence'] or not smoke['warnings']:
        raise ValueError('Initial live tool result missing verified impact evidence')
    if adversarial['failed'] or adversarial['passed'] != adversarial['total']:
        raise ValueError('Offline adversarial suite did not fully pass')
    if live['multi_turn']['status'] != 'PASS' or not live['multi_turn']['evidence_preserved']:
        raise ValueError('Recorded multi-turn continuity not established')
    output = {'status': 'PASS', 'classification': 'audit_of_recorded_live_and_mocked_tests',
              'live_tool_roundtrips': 1 + len(tools), 'forced_tool_roundtrips': len(tools),
              'natural_tool_selection_samples': 1, 'multi_turn_recorded': True,
              'offline_adversarial_cases_passed': adversarial['passed'],
              'verified_road_intersection_km': smoke['verified_road_intersection_km'],
              'model': live['model'], 'api_calls_in_this_evaluation': 0,
              'limitation': 'Recorded successes do not prove unrestricted natural-language factuality or all-tool selection accuracy.'}
    save('commander_evaluation.json', output)
    return output

if __name__ == '__main__':
    print(json.dumps(evaluate(), indent=2))
