"""One bounded live Gemini test per remaining tool, plus a two-turn API conversation."""
from __future__ import annotations
import json
import os
import sys
import time
from pathlib import Path
from google.genai import types
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.commander.models import ChatRequest
from backend.commander.providers.gemini import GeminiProvider
from backend.commander.service import CommanderService, INSTRUCTIONS
from backend.commander.tools import dispatch, schemas
from backend.commander.verification import grounded_answer, verify_tool_result

CASES = [
    ('get_project_status', 'Get project status.', {}),
    ('get_satellite_observations', 'Get satellite observation metadata.', {}),
    ('get_flood_simulations', 'List permitted simulations.', {}),
    ('compare_barrier_scenarios', 'Compare the saved artificial barrier scenarios.', {}),
    ('calculate_emergency_route', 'Calculate a cautious route from n11434275884 to n4273483395.', {'origin_location_id': 'n11434275884', 'destination_location_id': 'n4273483395', 'policy': 'cautious'}),
    ('optimize_rescue_resources', 'Read the normal_conditions hypothetical optimization.', {'scenario_id': 'normal_conditions'}),
    ('compare_response_scenarios', 'Compare saved response scenarios.', {}),
    ('verify_result', 'Verify the recent analyze_flood_impact result.', {'tool_name': 'analyze_flood_impact'}),
]

def run():
    config = CommanderService.configuration()
    if config['provider'] != 'gemini' or not config['configured']:
        return {'status': 'BLOCKED', 'reason': 'Gemini credentials unavailable', 'tools': []}
    key = os.environ['GEMINI_API_KEY']
    output = ROOT / 'results/module11/live_gemini_tools.json'
    previous = json.loads(output.read_text(encoding='utf-8')) if output.is_file() else {}
    passed = {item['tool']: item for item in previous.get('tools', []) if item['status'] == 'PASS'}
    records = []
    for name, prompt, expected in CASES:
        if name in passed:
            records.append(passed[name])
            continue
        start = time.monotonic()
        record = {'tool': name, 'status': 'FAIL'}
        try:
            provider = GeminiProvider(key, config['model'], 75, prompt, INSTRUCTIONS, schemas())
            provider.config.max_output_tokens = 400
            provider.config.tool_config = types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode='ANY', allowed_function_names=[name]))
            first = provider.generate()
            if len(first.calls) != 1 or first.calls[0].name != name:
                raise ValueError('Wrong function selection')
            call = first.calls[0]
            if call.arguments != expected:
                raise ValueError('Tool arguments do not match the requested allowlisted data')
            recent = {'analyze_flood_impact': dispatch('analyze_flood_impact', {})} if name == 'verify_result' else None
            packet = dispatch(name, call.arguments, recent)
            verify_tool_result(packet)
            provider.submit_result(call, packet)
            provider.config.tool_config = types.ToolConfig(function_calling_config=types.FunctionCallingConfig(mode='NONE'))
            final = provider.generate()
            if final.calls or not final.text.strip():
                raise ValueError('No final explanation')
            answer, accepted = grounded_answer(final.text, [packet])
            if not answer or not packet['warnings'] or not packet['source_id']:
                raise ValueError('Missing verified evidence or warnings')
            record.update(status='PASS', arguments_valid=True, source_id=packet['source_id'], classification=packet['classification'], warnings_preserved=True, final_explanation=True, model_wording_accepted=accepted)
        except Exception as exc:
            record.update(error_type=type(exc).__name__, provider_status=getattr(exc, 'status_code', None))
        record['elapsed_seconds'] = round(time.monotonic() - start, 3)
        records.append(record)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({'status': 'RUNNING', 'model': config['model'], 'tools': records}, indent=2) + '\n', encoding='utf-8')
        print(f"{name}: {record['status']} ({record['elapsed_seconds']} s)", flush=True)
    multi = {'status': 'FAIL'}
    start = time.monotonic()
    try:
        os.environ['GEMINI_TIMEOUT_SECONDS'] = '75'
        service = CommanderService()
        first = service.chat(ChatRequest(message='Which roads intersect AI-detected floodwater?'))
        second = service.chat(ChatRequest(message='What is the main uncertainty in that answer?', conversation_id=first['conversation_id']))
        if first['conversation_id'] != second['conversation_id'] or not first['evidence'] or not second['evidence'] or not second['warnings']:
            raise ValueError('Conversation did not preserve evidence or ID')
        if first['tool_calls'][0]['name'] != 'analyze_flood_impact':
            raise ValueError('Road-exposure question selected an unrelated tool')
        multi = {'status': 'PASS', 'turns': 2, 'conversation_continued': True, 'evidence_preserved': True,
                 'first_tool': first['tool_calls'][0]['name'], 'second_tools': [item['name'] for item in second['tool_calls']]}
    except Exception as exc:
        multi = {'status': 'FAIL', 'error_type': type(exc).__name__, 'provider_status': getattr(exc, 'status_code', None)}
    multi['elapsed_seconds'] = round(time.monotonic() - start, 3)
    return {'status': 'PASS' if all(item['status'] == 'PASS' for item in records) and multi['status'] == 'PASS' else 'FAIL',
            'model': config['model'], 'tools': records, 'multi_turn': multi,
            'scope': 'one live read-only call per remaining tool; no operational action'}

if __name__ == '__main__':
    outcome = run()
    output = ROOT / 'results/module11/live_gemini_tools.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(outcome, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps(outcome, indent=2, ensure_ascii=False))
    raise SystemExit(0 if outcome['status'] == 'PASS' else 1)
