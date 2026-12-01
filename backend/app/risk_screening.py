"""Transparent weather-anomaly screening; not a crop-risk prediction model.

The function compares a current observation with a supplied local historical
baseline. It deliberately reports statistical anomalies, not crop damage,
yield loss, or a probability of risk.
"""
from statistics import mean, stdev
from math import isfinite


def _valid_values(records, field):
    values = []
    for record in records:
        value = record.get(field)
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if isfinite(number):
            values.append(number)
    return values


def screen_weather_anomalies(current, historical, minimum_samples=5):
    """Compare rainfall and temperature with local historical observations.

    Historical records should represent the same farm or a defensible nearby
    reference, comparable season and measurement period. The caller is
    responsible for ensuring comparability and permissions.
    """
    if minimum_samples < 5:
        raise ValueError("minimum_samples must be at least 5.")
    metrics = {
        "rainfall_mm": "rainfall",
        "temperature_c": "temperature",
    }
    results = {}
    flags = []
    for field, label in metrics.items():
        baseline = _valid_values(historical, field)
        try:
            current_value = float(current.get(field))
        except (TypeError, ValueError):
            current_value = None
        if current_value is not None and not isfinite(current_value):
            current_value = None

        if current_value is None or len(baseline) < minimum_samples:
            results[label] = {
                "status": "insufficient_data",
                "current_value": current_value,
                "baseline_samples": len(baseline),
                "z_score": None,
            }
            continue

        deviation = stdev(baseline)
        if deviation == 0:
            results[label] = {
                "status": "constant_baseline",
                "current_value": current_value,
                "baseline_samples": len(baseline),
                "baseline_mean": mean(baseline),
                "baseline_stddev": 0.0,
                "z_score": None,
            }
            continue

        z_score = (current_value - mean(baseline)) / deviation
        anomalous = abs(z_score) >= 2.0
        results[label] = {
            "status": "statistical_anomaly" if anomalous else "within_baseline_range",
            "current_value": current_value,
            "baseline_samples": len(baseline),
            "baseline_mean": mean(baseline),
            "baseline_stddev": deviation,
            "z_score": round(z_score, 4),
        }
        if anomalous:
            flags.append(f"{label}_anomaly")

    enough_data = all(item["status"] != "insufficient_data" for item in results.values())
    return {
        "status": "screening_complete" if enough_data else "insufficient_data",
        "screening_type": "historical_weather_anomaly",
        "risk_level": "insufficient_data",
        "flags": flags,
        "metrics": results,
        "prediction_enabled": False,
        "limitations": [
            "A statistical weather anomaly is not proof of crop damage or agricultural loss.",
            "No crop-specific thresholds, causal model, or validated risk probability is applied.",
            "Historical observations must be comparable in location, season, and measurement period.",
            "Expert review and representative labeled outcomes are required before operational risk decisions.",
        ],
    }
