"""Module 11 bounded data and synthetic-scene API checks."""
from fastapi.testclient import TestClient

from backend.api.main import app
from backend.api import dashboard

client = TestClient(app)


def test_geographic_layers_are_bounded_and_wgs84():
    catalog = client.get('/dashboard/layers')
    assert catalog.status_code == 200
    assert catalog.json()['max_features_per_layer'] <= 5000
    for name in ('study_area', 'river', 'roads', 'facilities', 'satellite_water', 'unosat_20', 'exposed_roads'):
        response = client.get(f'/dashboard/layers/{name}')
        assert response.status_code == 200, (name, response.text)
        layer = response.json()
        assert layer['type'] == 'FeatureCollection'
        assert layer['metadata']['crs'] == 'EPSG:4326'
        assert len(layer['features']) <= dashboard.MAX_FEATURES
    assert client.get('/dashboard/layers/not_allowed').status_code == 404


def test_raster_overlay_and_metadata_alignment():
    metadata = client.get('/dashboard/rasters/satellite_mask/metadata')
    raster = client.get('/dashboard/rasters/satellite_mask.png')
    assert metadata.status_code == raster.status_code == 200
    west, south, east, north = metadata.json()['bounds']
    assert 70 < west < east < 73 and 33 < south < north < 35
    assert raster.headers['content-type'] == 'image/png'
    assert raster.content.startswith(b'\x89PNG')
    vv = client.get('/dashboard/rasters/satellite_vv/metadata')
    assert vv.status_code == 200
    assert vv.json()['classification'] == 'observed_sentinel1_rtc'
    assert 'converted to dB' in vv.json()['rendering']
    assert client.get('/dashboard/rasters/satellite_vv.png').content.startswith(b'\x89PNG')
    assert client.get('/dashboard/rasters/unknown.png').status_code == 404


def test_synthetic_solver_scene_is_separate_and_real_output():
    status = client.get('/dashboard/synthetic/status').json()
    assert status['smoke']['classification'] == 'synthetic_technical_test_only'
    frame = client.get('/dashboard/synthetic/frames/smoke/0')
    assert frame.status_code == 200
    data = frame.json()
    assert len(data['values']) == 12 and len(data['values'][0]) == 20
    assert data['crs'] == 'artificial_grid_not_georeferenced_for_nowshera'
    assert client.get('/dashboard/synthetic/frames/smoke/999').status_code == 422
    assert client.get('/dashboard/synthetic/frames/nowshera/0').status_code == 404
    barrier = client.get('/dashboard/synthetic/frames/barrier/1').json()
    baseline = client.get('/dashboard/synthetic/frames/baseline/1').json()
    difference = client.get('/dashboard/synthetic/frames/difference/1').json()
    assert abs(barrier['values'][5][10] - baseline['values'][5][10] - difference['values'][5][10]) < 0.001
    assert client.get('/dashboard/synthetic/barrier-config').json()['classification'] == 'synthetic_counterfactual_only'
    assert client.get('/dashboard/synthetic/comparison').json()['flood_area_change_m2'] == 0
