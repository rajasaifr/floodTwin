"""Summarize measured headless-browser interactions; do not extrapolate benchmarks."""
from __future__ import annotations
import json
import sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.module12.common import FIGURES, OUT, save

def evaluate():
    browser = json.loads((OUT / 'dashboard_performance.json').read_text(encoding='utf-8'))
    if browser['status'] != 'PASS' or browser['page_errors'] or not browser['map_rendered']:
        raise ValueError('Browser evaluation did not pass')
    unexpected = [entry for entry in browser['failed_api'] if not entry.startswith('503 ') or not entry.endswith('/commander/chat')]
    if unexpected: raise ValueError(f'Unexpected API failures: {unexpected}')
    durations = browser['timings_ms']
    if not durations or any(value < 0 for value in durations.values()): raise ValueError('Invalid measured durations')
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(list(durations), list(durations.values()))
    ax.invert_yaxis(); ax.set_xlabel('Measured elapsed milliseconds, one headless Edge run')
    ax.set_title('Dashboard interaction timings; initial load includes map and data')
    fig.tight_layout(); fig.savefig(FIGURES / 'system_response_times.png', dpi=150); plt.close(fig)
    output = {'status':'PASS', 'browser_runtime':browser['runtime'], 'sample_count_per_interaction':1,
              'timings_ms':durations, 'page_errors':[], 'unexpected_api_failures':[],
              'expected_mock_api_failure':'503 /commander/chat',
              'limitations':'Single local browser sample. Chat time is mocked UI latency, not Gemini latency.'}
    save('dashboard_evaluation.json', output)
    return output

if __name__ == '__main__': print(json.dumps(evaluate(), indent=2))
