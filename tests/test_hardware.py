import numpy as np
import pytest

from benshmark.classify import ClassifyConfig, Observation
from benshmark.config import Protocol
from benshmark.hardware import (
    NeuralEmulator,
    PowerSource,
    Recorder,
    Waveform,
)
from benshmark.runner import Run
from benshmark.storage import RunStore, run_condition_b_resumable
from examples.fake_rig import FakePowerSource, FakeNeuralEmulator, FakeRecorder, FakeRig  # noqa: E402


def test_fake_power_source_safe_state_default():
    ps = FakePowerSource()
    assert not ps.get_output_state()
    ps.enable_output()
    assert ps.get_output_state()
    ps.disable_output()
    assert not ps.get_output_state()


def test_fake_power_source_current_limit():
    ps = FakePowerSource()
    ps.set_current_limit_a(5e-3)
    assert ps.get_current_limit_a() == pytest.approx(5e-3)


def test_fake_power_source_voltage():
    ps = FakePowerSource()
    ps.set_voltage_v(3.7)
    assert ps.get_voltage_v() == pytest.approx(3.7)


def test_fake_emulator_event_times():
    em = FakeNeuralEmulator()
    em.event_times = [0.25, 0.75, 1.0]
    assert em.get_event_times_s() == [0.25, 0.75, 1.0]


def test_fake_recorder_sample_rate():
    rec = FakeRecorder()
    rec.set_sample_rate_hz(200000.0)
    assert rec.get_sample_rate_hz() == pytest.approx(200000.0)


def test_fake_rig_output_disabled_on_exception():
    rig = FakeRig()
    # A run that raises inside execute should leave output disabled
    rig.power_source.enable_output()
    assert rig.power_source.get_output_state()
    # Force an exception by passing a run that triggers bad math
    try:
        rig.execute(Run(0, 1, float("nan"), float("nan"), 0), "B")
    except Exception:
        pass
    assert not rig.power_source.get_output_state(), "output must be disabled after exception"


def test_fake_rig_enforces_current_limit():
    rig = FakeRig(current_limit_a=2e-3)
    assert rig.power_source.get_current_limit_a() == pytest.approx(2e-3)


def test_fake_rig_condition_a_no_output():
    rig = FakeRig()
    obs = rig.execute(Run(0, 1, 0.1, 1.0, 0), "A")
    assert not rig.power_source.get_output_state()


def test_fake_rig_returns_observation():
    rig = FakeRig()
    obs = rig.execute(Run(0, 1, 0.1, 0.5, 0), "B")
    assert isinstance(obs, Observation)
    assert obs.fs > 0
    assert isinstance(obs.load_current, np.ndarray)
    assert isinstance(obs.true_event_times, list)


def test_fake_rig_with_resumable_store(tmp_path):
    store = RunStore(tmp_path / "runs")
    p = Protocol(stage1_reps=1, boundary_reps=2, max_runs_per_duration=20)
    cfg = ClassifyConfig(
        max_latency_s=0.01, ref_phase_width_s=200e-6, ref_amplitude_a=1e-3,
        threshold_a=1e-4, pulse_gap_s=100e-6,
    )
    results, outcomes = run_condition_b_resumable(FakeRig(), p, cfg, store)
    assert len(results) > 0
    assert len(outcomes) == len(p.durations_s)
    records = store.records()
    assert len(records) == len(results)


def test_abc_interfaces_cannot_be_instantiated():
    with pytest.raises(TypeError):
        PowerSource()
    with pytest.raises(TypeError):
        NeuralEmulator()
    with pytest.raises(TypeError):
        Recorder()


def test_waveform_dataclass():
    w = Waveform(time_s=np.array([0.0, 0.001]), voltage_v=np.array([1.0, 2.0]))
    assert np.array_equal(w.time_s, np.array([0.0, 0.001]))
    assert np.array_equal(w.voltage_v, np.array([1.0, 2.0]))
