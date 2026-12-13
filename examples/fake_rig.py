"""Fake hardware drivers and FakeRig for tests — no real instrument access."""

from __future__ import annotations

from typing import Any
import numpy as np

from benshmark.classify import Observation
from benshmark.hardware import NeuralEmulator, PowerSource, Recorder, Waveform
from benshmark.runner import Rig, Run


class FakePowerSource(PowerSource):
    def __init__(self) -> None:
        self.voltage_v = 0.0
        self.current_limit_a = 1.0
        self.output_enabled = False
        self.waveform: Waveform | None = None

    def set_voltage_v(self, voltage_v: float) -> None:
        self.voltage_v = voltage_v

    def get_voltage_v(self) -> float:
        return self.voltage_v

    def set_current_limit_a(self, current_limit_a: float) -> None:
        self.current_limit_a = current_limit_a

    def get_current_limit_a(self) -> float:
        return self.current_limit_a

    def enable_output(self) -> None:
        self.output_enabled = True

    def disable_output(self) -> None:
        self.output_enabled = False

    def get_output_state(self) -> bool:
        return self.output_enabled

    def load_waveform(self, waveform: Waveform) -> None:
        self.waveform = waveform

    def start_waveform(self) -> None:
        pass

    def stop_waveform(self) -> None:
        pass


class FakeNeuralEmulator(NeuralEmulator):
    def __init__(self, fs_hz: float = 100000.0) -> None:
        self.fs_hz = fs_hz
        self.samples: Any = None
        self.event_times: list[float] = []

    def load_replay(self, samples: Any, fs_hz: float) -> None:
        self.samples = samples
        self.fs_hz = fs_hz

    def start_replay(self) -> None:
        pass

    def stop_replay(self) -> None:
        pass

    def emit_sync_marker(self) -> None:
        pass

    def get_event_times_s(self) -> list[float]:
        return list(self.event_times)


class FakeRecorder(Recorder):
    def __init__(self, fs_hz: float = 100000.0) -> None:
        self.fs_hz = fs_hz
        self.armed_channels: list[str] = []
        self.capture: Any = None

    def set_sample_rate_hz(self, rate_hz: float) -> None:
        self.fs_hz = rate_hz

    def get_sample_rate_hz(self) -> float:
        return self.fs_hz

    def arm(self, channels: list[str], duration_s: float) -> None:
        self.armed_channels = list(channels)

    def start(self) -> None:
        pass

    def wait_until_done(self, timeout_s: float) -> Any:
        if self.capture is None:
            n = int(self.fs_hz * timeout_s)
            return type(
                "Capture",
                (),
                {"channels": {"current": np.zeros(n)}, "time_s": np.arange(n) / self.fs_hz, "metadata": {}},
            )()
        return self.capture

    def abort(self) -> None:
        pass


class FakeRig(Rig):
    """Fake Rig composing fake drivers. Safe-state default: output disabled.

    On any exception, output is disabled (safe state). Enforces a software
    current limit from the fake power source.
    """

    def __init__(
        self,
        power_source: PowerSource | None = None,
        emulator: NeuralEmulator | None = None,
        recorder: Recorder | None = None,
        current_limit_a: float = 1.0,
        fs_hz: float = 100000.0,
    ) -> None:
        self.power_source = power_source or FakePowerSource()
        self.emulator = emulator or FakeNeuralEmulator(fs_hz=fs_hz)
        self.recorder = recorder or FakeRecorder(fs_hz=fs_hz)
        self.current_limit_a = current_limit_a
        self.fs_hz = fs_hz
        self.power_source.set_current_limit_a(current_limit_a)
        self.power_source.disable_output()

    def execute(self, run: Run, condition: str) -> Observation:
        """Run one disturbance cell against fake hardware."""
        try:
            self.power_source.disable_output()  # safe-state default
            self.power_source.set_voltage_v(1.0 * run.depth)  # depth = fraction of nominal
            self.power_source.enable_output()

            d = run.duration_s
            t_end = 0.5 + d + 0.5
            n = int(t_end * self.fs_hz)
            current = np.zeros(n)
            events = [0.25, 0.5 + d / 2, 0.5 + d + 0.25]
            window = (0.5, 0.5 + d) if condition != "A" else None
            failed = condition != "A" and run.depth < 0.5  # invented threshold for fake

            self._add_pulse(current, events[0] + 0.001, width=200e-6, amp=1e-3)
            if not failed:
                self._add_pulse(current, events[1] + 0.001, width=200e-6, amp=1e-3)
            elif d <= 0.1:
                self._add_pulse(current, events[1] + 0.001, width=100e-6, amp=-1e-3)
            if not (failed and d >= 1.0):
                self._add_pulse(current, events[2] + 0.001, width=200e-6, amp=1e-3)

            self.power_source.disable_output()  # return to safe state
            return Observation(self.fs_hz, current, events, window)
        except Exception:
            self.power_source.disable_output()  # safe state on any exception
            raise

    @staticmethod
    def _add_pulse(current: np.ndarray, t0: float, width: float, amp: float, fs_hz: float = 100000.0) -> None:
        a = int(t0 * fs_hz)
        w = int(width * fs_hz)
        if 0 <= a < len(current):
            current[a : a + w] = amp
