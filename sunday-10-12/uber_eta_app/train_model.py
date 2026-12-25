"""Train, select, calibrate, and evaluate a portable ETA model."""
import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from catboost import CatBoostRegressor
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

from eta_features import FEATURES, linear_features, tree_features

HERE = Path(__file__).resolve().parent
TARGET = 'actual_trip_duration_min'
SEED = 42


def metrics(actual, predicted):
    error = np.abs(actual - predicted)
    return {
        'mae': float(mean_absolute_error(actual, predicted)),
        'rmse': float(np.sqrt(mean_squared_error(actual, predicted))),
        'r2': float(r2_score(actual, predicted)),
        'mape_pct': float(np.mean(error / actual) * 100),
        'within_3_min_pct': float(np.mean(error <= 3) * 100),
        'within_5_min_pct': float(np.mean(error <= 5) * 100),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--csv', type=Path, default=HERE.parent / 'uber_trips_eta_regression.csv')
    args = parser.parse_args()
    df = pd.read_csv(args.csv)
    df = df.drop_duplicates(subset='trip_id').dropna(subset=[*FEATURES, TARGET]).reset_index(drop=True)
    records = df[list(FEATURES)].to_dict('records')
    y = df[TARGET].to_numpy(dtype=float)
    if np.any(y <= 0):
        raise ValueError('Trip durations must be positive')
    train, holdout = train_test_split(np.arange(len(y)), test_size=0.30, random_state=SEED)
    val, rest = train_test_split(holdout, test_size=2 / 3, random_state=SEED)
    calibration, test = train_test_split(rest, test_size=0.5, random_state=SEED)

    candidates = []
    distance = df[['trip_distance_km']].to_numpy()
    baseline = LinearRegression().fit(distance[train], y[train])
    candidates.append(('Distance-only linear baseline', baseline.predict(distance[val]), None, None))

    # Interaction features allow different minutes/km by traffic, city, and weather.
    vectorizer = DictVectorizer(sparse=True)
    dictionaries = [linear_features(r) for r in records]
    vectorizer.fit([dictionaries[i] for i in train])
    design = vectorizer.transform(dictionaries)
    for alpha in (1.0, 10.0, 100.0):
        model = Ridge(alpha=alpha, solver='lsqr', tol=1e-8).fit(design[train], y[train])
        name = f'Ridge with route interactions (alpha={alpha:g})'
        candidates.append((name, model.predict(design[val]), model, 'ridge'))

    # A nonlinear alternative, with early stopping using the validation set only.
    tree = np.array([tree_features(r) for r in records])
    for depth in (5, 7):
        model = CatBoostRegressor(iterations=1800, learning_rate=0.055, depth=depth,
                                  loss_function='RMSE', eval_metric='MAE', random_seed=SEED,
                                  thread_count=4, verbose=False, allow_writing_files=False)
        model.fit(tree[train], y[train], eval_set=(tree[val], y[val]), early_stopping_rounds=100)
        candidates.append((f'CatBoost (depth={depth})', model.predict(tree[val]), model, 'catboost'))

    evaluations = [{'model': name, **metrics(y[val], pred.clip(min=0))} for name, pred, _, _ in candidates]
    for evaluation in evaluations:
        print(evaluation, flush=True)
    # The baseline is included as a comparison; it is also eligible if it wins.
    best_index = min(range(len(candidates)), key=lambda i: evaluations[i]['mae'])
    name, _, best, kind = candidates[best_index]
    if kind == 'ridge':
        predict = lambda idx: np.maximum(0, best.predict(design[idx]))
        portable = {
            'kind': kind, 'intercept': float(best.intercept_),
            'weights': dict(zip(vectorizer.get_feature_names_out(), map(float, best.coef_))),
        }
    elif kind == 'catboost':
        predict = lambda idx: np.maximum(0, best.predict(tree[idx]))
        best.save_model(str(HERE / 'portable_catboost.py'), format='python')
        portable = {'kind': kind}
    else:
        predict = lambda idx: np.maximum(0, baseline.predict(distance[idx]))
        portable = {'kind': 'distance', 'intercept': float(baseline.intercept_), 'weight': float(baseline.coef_[0])}

    # Split conformal prediction interval, fitted on data excluded from selection.
    calibration_pred = predict(calibration)
    residuals = np.abs(y[calibration] - calibration_pred) / np.maximum(5, calibration_pred)
    rank = min(len(residuals), math.ceil((len(residuals) + 1) * 0.90))
    radius = float(np.sort(residuals)[rank - 1])
    predictions = predict(test)
    half_width = radius * np.maximum(5, predictions)
    covered = np.abs(y[test] - predictions) <= half_width

    report = {
        'source': args.csv.name, 'n': len(df), 'seed': SEED,
        'split': {key: len(idx) for key, idx in [('train', train), ('validation', val), ('calibration', calibration), ('test', test)]},
        'model': name, 'features': list(FEATURES), 'validation': evaluations,
        'test': metrics(y[test], predictions),
        'baseline_test': metrics(y[test], baseline.predict(distance[test])),
        'interval': {'nominal_pct': 90, 'radius': radius, 'test_coverage_pct': float(np.mean(covered) * 100)},
        'ranges': {'trip_distance_km': [float(df.trip_distance_km.min()), float(df.trip_distance_km.max())],
                   'estimated_traffic_signals': [int(df.estimated_traffic_signals.min()), int(df.estimated_traffic_signals.max())]},
    }
    (HERE / 'model.json').write_text(json.dumps({**portable, 'report': report}, indent=2), encoding='utf-8')
    (HERE / 'evaluation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    samples = pd.DataFrame({'trip_id': df.iloc[test].trip_id.to_numpy(), 'actual_min': y[test], 'predicted_min': predictions,
                            'lower_min': np.maximum(0, predictions-half_width), 'upper_min': predictions+half_width})
    samples.to_csv(HERE / 'test_predictions.csv', index=False, float_format='%.5f')
    print(json.dumps(report, indent=2), flush=True)


if __name__ == '__main__':
    main()
