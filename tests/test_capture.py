import json
from pathlib import Path

import numpy as np
import pytest

from benshmark.capture import (
    CaptureLoader,
    CaptureSpec,
    ChannelSpec,
    TimeBaseSpec,
    load_spec,
)


def _write_json(tmp_path, data):
    p = Path(tmp_path) / "capture.json"
    p.write_text(json.dumps(data))
    return str(p)


def _spec(channels, rate=1000.0, container="json"):
    return CaptureSpec(
        container=container,
        channels=channels,
        sample_rate_hz=rate,
        time_base=TimeBaseSpec(mode="relative", trigger_channel=None),
    )


def test_load_spec_valid(tmp_path):
    data = {
        "container": "json",
        "sample_rate_hz": 1000.0,
        "time_base": {"mode": "relative", "trigger_channel": "sync"},
        "channels": [
            {"name": "current", "quantity": "current", "unit": "A", "scale": 1e-3},
            {"name": "voltage", "quantity": "voltage", "unit": "V", "scale": 1.0},
        ],
        "metadata_fields": ["run_id"],
    }
    p = Path(tmp_path) / "spec.yaml"
    import yaml

    p.write_text(yaml.safe_dump(data))
    spec = load_spec(str(p))
    assert spec.container == "json"
    assert spec.sample_rate_hz == 1000.0
    assert spec.time_base.trigger_channel == "sync"
    assert len(spec.channels) == 2
    assert spec.channels[0].name == "current"
    assert spec.channels[0].unit == "A"
    assert spec.channels[0].scale == 1e-3


def test_load_spec_missing_container_raises(tmp_path):
    p = Path(tmp_path) / "bad.yaml"
    import yaml

    p.write_text(yaml.safe_dump({"channels": [], "sample_rate_hz": 1000.0}))
    with pytest.raises(ValueError, match="missing required field 'container'"):
        load_spec(str(p))


def test_loader_json_valid(tmp_path):
    spec = _spec(
        [
            ChannelSpec("current", "current", "A", 1e-3),
            ChannelSpec("voltage", "voltage", "V", 1.0),
        ],
        rate=1000.0,
    )
    data = {
        "current": [1.0, 2.0, 3.0],
        "voltage": [3.7, 3.7, 3.7],
        "time_s": [0.0, 0.001, 0.002],
        "metadata": {"run_id": 0},
    }
    path = _write_json(tmp_path, data)
    loader = CaptureLoader(spec)
    result = loader.load(path)
    assert np.array_equal(result["current"], np.array([1e-3, 2e-3, 3e-3]))
    assert np.array_equal(result["voltage"], np.array([3.7, 3.7, 3.7]))
    assert np.array_equal(result["time_s"], np.array([0.0, 0.001, 0.002]))
    assert result["metadata"]["run_id"] == 0


def test_loader_json_scale_applied(tmp_path):
    spec = _spec(
        [ChannelSpec("current", "current", "A", 0.001)],
        rate=1000.0,
    )
    path = _write_json(tmp_path, {"current": [1000, 2000]})
    result = CaptureLoader(spec).load(path)
    assert np.array_equal(result["current"], np.array([1.0, 2.0]))


def test_loader_json_missing_channel_raises(tmp_path):
    spec = _spec(
        [ChannelSpec("current", "current", "A"), ChannelSpec("voltage", "voltage", "V")],
    )
    path = _write_json(tmp_path, {"current": [1.0, 2.0]})
    with pytest.raises(ValueError, match="missing channels"):
        CaptureLoader(spec).load(path)


def test_loader_json_undeclared_channel_raises(tmp_path):
    spec = _spec([ChannelSpec("current", "current", "A")])
    path = _write_json(tmp_path, {"current": [1.0], "voltage": [3.7]})
    with pytest.raises(ValueError, match="undeclared channels"):
        CaptureLoader(spec).load(path)


def test_loader_json_sample_rate_mismatch_raises(tmp_path):
    spec = _spec([ChannelSpec("current", "current", "A")], rate=1000.0)
    path = _write_json(tmp_path, {"current": [1.0, 2.0], "time_s": [0.0, 0.01]})  # 100 Hz
    with pytest.raises(ValueError, match="Sample rate mismatch"):
        CaptureLoader(spec).load(path)


def test_loader_json_time_derived_from_rate(tmp_path):
    spec = _spec([ChannelSpec("current", "current", "A")], rate=1000.0)
    path = _write_json(tmp_path, {"current": [1.0, 2.0, 3.0]})
    result = CaptureLoader(spec).load(path)
    assert np.array_equal(result["time_s"], np.array([0.0, 0.001, 0.002]))


def test_loader_from_spec_file(tmp_path):
    import yaml

    spec_data = {
        "container": "json",
        "sample_rate_hz": 10000.0,
        "channels": [{"name": "ch1", "quantity": "voltage", "unit": "V"}],
    }
    p = Path(tmp_path) / "spec.yaml"
    p.write_text(yaml.safe_dump(spec_data))
    loader = CaptureLoader.from_spec_file(str(p))
    assert loader.spec.sample_rate_hz == 10000.0
    assert loader.spec.channels[0].name == "ch1"
