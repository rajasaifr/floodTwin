"""Measure geometric impact sensitivity to fixed model-score thresholds."""
from __future__ import annotations
import json
import sys
from pathlib import Path
import geopandas as gpd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from rasterio.features import shapes
from shapely.geometry import shape
from shapely.ops import unary_union
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from backend.impact.service import load_inventory, classify, mask_polygons, CRS
from scripts.module12.common import FIGURES, save


def evaluate() -> dict:
    prior = json.loads((ROOT / 'data/processed/module6/impact_summary.json').read_text(encoding='utf-8'))
    focus = gpd.read_file(ROOT / 'data/study_area.geojson').to_crs(CRS).geometry.union_all()
    source = ROOT / 'data/processed/module2'
    roads = load_inventory(source / 'roads_epsg32642.geojson', focus, kind='road')
    buildings = load_inventory(source / 'buildings_epsg32642.geojson', focus, kind='building')
    facilities = load_inventory(source / 'critical_facilities_epsg32642.geojson', focus, kind='facility')
    _, footprint, _ = mask_polygons(ROOT / 'data/processed/module5/flood_mask.tif')
    with rasterio.open(ROOT / 'data/processed/module5/flood_probability.tif') as ds:
        values = ds.read(1)
        valid = (ds.dataset_mask() > 0) & np.isfinite(values)
        area = abs(ds.transform.a * ds.transform.e)
        sensitivity = []
        for threshold in (0.15, 0.25, 0.35):
            wet = valid & (values >= threshold)
            water = unary_union([shape(geometry) for geometry, value in shapes(
                wet.astype('uint8'), mask=wet, transform=ds.transform) if value == 1])
            edge_zone = water.buffer(0.001)
            direct_m = sum(row.geometry.intersection(edge_zone).length for row in roads.itertuples())
            exact_m = sum(row.geometry.intersection(water).length for row in roads.itertuples())
            building_count = sum(classify(row.geometry, water, footprint) == 'intersecting_detected_water'
                                 for row in buildings.itertuples())
            facility_count = sum(classify(row.geometry, water, footprint) == 'intersecting_detected_water'
                                 for row in facilities.itertuples())
            sensitivity.append({'score_threshold': threshold, 'detected_pixels': int(wet.sum()),
                'detected_area_km2': float(wet.sum() * area / 1e6),
                'direct_road_km_with_1mm_edge_buffer': round(direct_m / 1000, 6),
                'direct_road_km_exact_polygon': round(exact_m / 1000, 6),
                'pixel_edge_buffer_effect_m': round(direct_m - exact_m, 5),
                'intersecting_buildings': building_count, 'intersecting_facilities': facility_count})
    middle = sensitivity[1]
    if abs(middle['direct_road_km_with_1mm_edge_buffer'] - prior['roads_length_km_by_class']['intersecting_detected_water']) > 0.001:
        raise ValueError('0.25-threshold road length differs from Module 6 by more than 1 metre')
    if middle['intersecting_buildings'] != prior['buildings_by_class']['intersecting_detected_water']:
        raise ValueError('0.25-threshold building count differs from Module 6')
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, ax1 = plt.subplots(figsize=(7, 4))
    x = [item['score_threshold'] for item in sensitivity]
    ax1.plot(x, [item['direct_road_km_with_1mm_edge_buffer'] for item in sensitivity], 'o-', color='#c05a41')
    ax1.set(xlabel='Uncalibrated model-score threshold', ylabel='Intersecting mapped road length (km)')
    ax2 = ax1.twinx()
    ax2.plot(x, [item['detected_area_km2'] for item in sensitivity], 's--', color='#247ea9')
    ax2.set_ylabel('Detected-water pixel area (km2)')
    ax1.set_title('Exploratory impact sensitivity; not accuracy tuning')
    fig.tight_layout(); fig.savefig(FIGURES / 'impact_threshold_sensitivity.png', dpi=150); plt.close(fig)
    result = {'status': 'PASS', 'classification': 'exploratory_satellite_model_exposure',
              'road_ways': len(roads), 'mapped_buildings': len(buildings), 'mapped_facilities': len(facilities),
              'sensitivity': sensitivity, 'original_module6_direct_road_km': prior['roads_length_km_by_class']['intersecting_detected_water'],
              'original_module6_near_road_km': prior['roads_length_km_by_class']['near_detected_water'],
              'original_building_intersected_area_m2': prior['building_intersected_area_m2'],
              'near_distance_m': prior['near_distance_m'],
              'warning': 'Thresholds are fixed sensitivity probes, not fitted to UNOSAT; OSM is incomplete and pixel edges are approximate'}
    save('impact_evaluation.json', result)
    return result

if __name__ == '__main__':
    print(json.dumps(evaluate(), indent=2))
