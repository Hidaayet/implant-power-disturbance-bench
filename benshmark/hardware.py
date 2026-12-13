"""Abstract driver interfaces for the hardware boundary.

All instrument access lives behind these interfaces. Analysis code never
imports a driver. Concrete adapters (vendor-specific) implement these ABCs
and are wired into a `Rig` via `benshmark.runner.Rig.execute`.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Waveform:
    """A loadable waveform: time (s) and voltage (V) arrays."""
    time_s: Any          # numpy array
    voltage_v: Any       # numpy array


@dataclass(frozen=True)
class Capture:
    """A captured acquisition: per-channel arrays in SI units plus metadata."""
    channels: dict[str, Any]   # channel name -> numpy array (SI units)
    time_s: Any                # numpy array, seconds
    metadata: dict[str, Any]


class PowerSource(ABC):
    """Programmable power source: set/read voltage, current limit, output state."""

    @abstractmethod
    def set_voltage_v(self, voltage_v: float) -> None: ...

    @abstractmethod
    def get_voltage_v(self) -> float: ...

    @abstractmethod
    def set_current_limit_a(self, current_limit_a: float) -> None: ...

    @abstractmethod
    def get_current_limit_a(self) -> float: ...

    @abstractmethod
    def enable_output(self) -> None: ...

    @abstractmethod
    def disable_output(self) -> None: ...

    @abstractmethod
    def get_output_state(self) -> bool: ...

    @abstractmethod
    def load_waveform(self, waveform: Waveform) -> None: ...

    @abstractmethod
    def start_waveform(self) -> None: ...

    @abstractmethod
    def stop_waveform(self) -> None: ...


class NeuralEmulator(ABC):
    """Neural emulator: drives the DUT's neural input identically across conditions."""

    @abstractmethod
    def load_replay(self, samples: Any, fs_hz: float) -> None: ...

    @abstractmethod
    def start_replay(self) -> None: ...

    @abstractmethod
    def stop_replay(self) -> None: ...

    @abstractmethod
    def emit_sync_marker(self) -> None: ...

    @abstractmethod
    def get_event_times_s(self) -> list[float]: ...


class Recorder(ABC):
    """Recorder / acquisition: captures load current, supply, sync channels."""

    @abstractmethod
    def set_sample_rate_hz(self, rate_hz: float) -> None: ...

    @abstractmethod
    def get_sample_rate_hz(self) -> float: ...

    @abstractmethod
    def arm(self, channels: list[str], duration_s: float) -> None: ...

    @abstractmethod
    def start(self) -> None: ...

    @abstractmethod
    def wait_until_done(self, timeout_s: float) -> Capture: ...

    @abstractmethod
    def abort(self) -> None: ...
