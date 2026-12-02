from statistics import median


def robust_latency_outlier(latency_ms, history):
    """Median absolute deviation detector; needs 8 prior samples and is explainable."""
    samples = [float(value) for value in history if value is not None and float(value) >= 0]
    if len(samples) < 8:
        return {"anomaly": False, "baseline_ms": median(samples) if samples else None, "threshold_ms": None}
    baseline = median(samples)
    mad = median([abs(value - baseline) for value in samples])
    threshold = baseline + max(3.5 * mad, baseline * 0.75, 25)
    return {"anomaly": float(latency_ms) > threshold, "baseline_ms": round(baseline, 2),
            "threshold_ms": round(threshold, 2)}
