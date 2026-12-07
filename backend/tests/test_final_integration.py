"""The local production site must serve its own compiled map worker and API."""
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from backend.api.main import app, FRONTEND_DIST


def test_local_production_frontend_and_map_worker():
    if not (FRONTEND_DIST / 'index.html').is_file():
        pytest.skip('Run npm.cmd run build to test the local production frontend')
    client = TestClient(app)
    index = client.get('/')
    assert index.status_code == 200
    assert 'assets/' in index.text
    workers = list((FRONTEND_DIST / 'assets').glob('maplibre-gl-worker-*.mjs'))
    assert len(workers) == 1
    worker = client.get(f'/assets/{workers[0].name}')
    assert worker.status_code == 200 and len(worker.content) > 100_000
    assert worker.headers['content-type'].startswith('text/javascript')
    assert client.get('/health').json() == {'status': 'ok', 'project': 'FloodTwin', 'module': 0}
    assert client.get('/dashboard/synthetic/frames/difference/0').json()['classification'] == 'synthetic_technical_test_only'
