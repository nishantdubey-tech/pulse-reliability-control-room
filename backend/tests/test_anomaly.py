from pulse_api.anomaly import robust_latency_outlier


def test_detector_waits_for_minimum_baseline():
    assert robust_latency_outlier(900, [100, 101, 99, 102])['anomaly'] is False


def test_detector_flags_large_latency_outlier():
    history = [100, 101, 99, 102, 100, 98, 101, 99, 103, 100]
    result = robust_latency_outlier(900, history)
    assert result['anomaly'] is True
    assert result['threshold_ms'] > result['baseline_ms']
