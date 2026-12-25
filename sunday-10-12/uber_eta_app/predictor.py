"""Dependency-free inference for the exported ETA model."""
import json
import math
from pathlib import Path
import sys

from eta_features import CATEGORIES, NUMERIC, linear_features, tree_features


def load_model():
    base = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
    return json.loads((base / 'model.json').read_text(encoding='utf-8'))


def estimate(trip, model, elapsed=0.0):
    for key, options in CATEGORIES.items():
        if trip[key] not in options:
            raise ValueError(f'Unsupported category: {key}')
    for key in NUMERIC:
        if not math.isfinite(float(trip[key])):
            raise ValueError(f'Invalid number: {key}')
    if trip['trip_distance_km'] <= 0 or trip['estimated_traffic_signals'] < 0:
        raise ValueError('Distance must be positive and signal count nonnegative')
    if any(trip[key] not in (0, 1) for key in NUMERIC[2:]):
        raise ValueError('Flags must be 0 or 1')
    if not math.isfinite(elapsed) or elapsed < 0:
        raise ValueError('Elapsed time must be nonnegative')

    if model['kind'] == 'ridge':
        features = linear_features(trip)
        duration = model['intercept'] + sum(model['weights'].get(k, 0) * v for k, v in features.items())
    elif model['kind'] == 'catboost':
        from portable_catboost import apply_catboost_model
        duration = apply_catboost_model(tree_features(trip))
    elif model['kind'] == 'distance':
        duration = model['intercept'] + model['weight'] * trip['trip_distance_km']
    else:
        raise ValueError('Unknown model type')

    duration = max(0.0, duration)
    radius = model['report']['interval']['radius'] * max(5, duration)
    return {
        'total': duration, 'remaining': max(0.0, duration - elapsed),
        'lower': max(0.0, duration - radius - elapsed),
        'upper': max(0.0, duration + radius - elapsed),
    }
