"""Audit cached real Sentinel-1 inference and descriptive UNOSAT overlap."""
from __future__ import annotations
import json
import sys
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import rasterio
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from scripts.module12.common import FIGURES, save


def evaluate() -> dict:
    root = ROOT / 'data/processed/module5'
    metadata = json.loads((root / 'inference_metadata.json').read_text(encoding='utf-8'))
    reference_metadata = json.loads((root / 'reference_metadata.json').read_text(encoding='utf-8'))
    prior = json.loads((root / 'evaluation.json').read_text(encoding='utf-8'))
    with rasterio.open(root / 'flood_probability.tif') as score, rasterio.open(root / 'flood_mask.tif') as mask, rasterio.open(root / 'reference_flood.tif') as reference:
        if not (score.crs == mask.crs == reference.crs and score.transform == mask.transform == reference.transform and score.shape == mask.shape == reference.shape):
            raise ValueError('Satellite prediction and reference grids do not align')
        probabilities = score.read(1)
        detected = mask.read(1)
        ref = reference.read(1)
        valid = (score.dataset_mask() > 0) & (mask.dataset_mask() > 0)
        if not np.isfinite(probabilities[valid]).all() or not ((probabilities[valid] >= 0) & (probabilities[valid] <= 1)).all():
            raise ValueError('Model score values outside [0,1]')
        wet = valid & (detected == 1)
        if not np.array_equal(wet, valid & (probabilities >= metadata['outputs']['threshold'])):
            raise ValueError('Mask is not the documented threshold of the model score')
        common_positive = wet & (ref == 1)
        area = abs(score.transform.a * score.transform.e)
        measured = {'valid_pixels': int(valid.sum()), 'detected_pixels': int(wet.sum()),
                    'detected_area_m2': float(wet.sum() * area),
                    'positive_unosat_overlap_m2': float(common_positive.sum() * area),
                    'grid_shape': list(score.shape), 'pixel_area_m2': area,
                    'crs': str(score.crs), 'threshold': metadata['outputs']['threshold']}
        if measured['detected_area_m2'] != prior['predicted_water_area_m2'] or measured['positive_unosat_overlap_m2'] != prior['descriptive_overlap_area_m2']:
            raise ValueError('Recomputed satellite counts differ from cached evaluation')
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7, 4))
    labels = ['Radiance detected', 'UNOSAT flood polygons', 'Descriptive overlap']
    values = [measured['detected_area_m2'] / 1e6, prior['reference_flood_area_m2'] / 1e6,
              measured['positive_unosat_overlap_m2'] / 1e6]
    bars = ax.bar(labels, values, color=['#1986ad', '#8657b3', '#548995'])
    ax.bar_label(bars, fmt='%.3f')
    ax.set(ylabel='Area (km2)', title='20 Aug 2025 map areas; overlap is not accuracy')
    fig.tight_layout(); fig.savefig(FIGURES / 'satellite_descriptive_areas.png', dpi=150); plt.close(fig)
    result = {'status': 'PASS', 'classification': 'exploratory_pretrained_satellite_detection_RTC_domain_shift',
              'source_scene': metadata['source_scene'], 'satellite_acquisition_utc': metadata['acquisition_utc'],
              'unosat_acquisition_utc': reference_metadata['optical_acquisition_utc'],
              'recorded_inference_device': metadata['device'],
              'recorded_inference_seconds': metadata['inference_seconds'],
              'model_revision': metadata['model_revision'], 'checkpoint_sha256': metadata['checkpoint_sha256'],
              'measurements': measured, 'reference_flood_area_m2': prior['reference_flood_area_m2'],
              'local_accuracy_metrics': 'BLOCKED: no matching confirmed-dry UNOSAT analysis coverage and acquisition times differ',
              'iou': None, 'precision': None, 'recall': None, 'f1': None,
              'warning': 'Detected area can include permanent water; RTC gamma0 differs from the model training domain'}
    save('satellite_evaluation.json', result)
    return result

if __name__ == '__main__':
    print(json.dumps(evaluate(), indent=2))
