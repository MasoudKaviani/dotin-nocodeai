"""Input contract shared by the trainer and the offline desktop application."""
from itertools import combinations

CATEGORIES = {
    'city': ('Chicago', 'London', 'Los Angeles', 'New York', 'San Francisco'),
    'pickup_zone_type': ('Airport', 'Commercial', 'Downtown_Core', 'Residential', 'Suburban'),
    'dropoff_zone_type': ('Airport', 'Commercial', 'Downtown_Core', 'Residential', 'Suburban'),
    'traffic_congestion_level': ('Low', 'Moderate', 'High', 'Severe'),
    'weather_condition': ('Clear', 'Fog', 'Heavy_Rain', 'Rain', 'Snow'),
}
NUMERIC = ('trip_distance_km', 'estimated_traffic_signals', 'is_rush_hour', 'road_construction', 'toll_road')
FEATURES = tuple(CATEGORIES) + NUMERIC


def tree_features(trip):
    result = [float(trip[key]) for key in NUMERIC]
    for key, options in CATEGORIES.items():
        result.extend(float(trip[key] == option) for option in options)
    return result


def linear_features(trip, interactions=True):
    distance = float(trip['trip_distance_km'])
    signals = float(trip['estimated_traffic_signals'])
    flags = [(key, float(trip[key])) for key in NUMERIC[2:]]
    flags.extend((f'{key}={trip[key]}', 1.0) for key in CATEGORIES)
    features = {'distance': distance, 'signals': signals}
    for name, value in flags:
        features[name] = value
        features['distance*' + name] = distance * value
    if interactions:
        for (left, x), (right, y) in combinations(flags, 2):
            features[f'distance*{left}*{right}'] = distance * x * y
    return features
