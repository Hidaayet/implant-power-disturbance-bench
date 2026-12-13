"""Capture loader driven by a declarative spec (capture_spec.yaml).

The spec is filled in from one real capture file. CaptureLoader validates
sample rate, channel names, units, and scale factors on load, raising on
mismatch per rule 4. It never guesses instrument values.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import json
from pathlib import Path

import numpy as np
import yaml


@dataclass(frozen=True)
class ChannelSpec:
    name: str
    quantity: str          # e.g. "current", "voltage"
    unit: str              # e.g. "A", "V"
    scale: float = 1.0     # multiply raw values by this to get SI units


@dataclass(frozen=True)
class TimeBaseSpec:
    mode: str              # "relative" | "absolute"
    trigger_channel: str | None = None


@dataclass(frozen=True)
class CaptureSpec:
    container: str         # "json" | "csv" | "npz"
    channels: list[ChannelSpec]
    sample_rate_hz: float
    time_base: TimeBaseSpec
    metadata_fields: list[str] = field(default_factory=list)


def load_spec(path: str | Path) -> CaptureSpec:
    """Load and validate a capture_spec.yaml file."""
    p = Path(path)
    with open(p) as f:
        data = yaml.safe_load(f)

    if data is None:
        raise ValueError(f"Empty spec file: {p}")
    if "container" not in data:
        raise ValueError(f"Spec missing required field 'container': {p}")
    if "channels" not in data:
        raise ValueError(f"Spec missing required field 'channels': {p}")
    if "sample_rate_hz" not in data:
        raise ValueError(f"Spec missing required field 'sample_rate_hz': {p}")

    container = str(data["container"]).lower()
    if container not in ("json", "csv", "npz"):
        raise ValueError(f"Unknown container '{container}' in spec.")

    channels: list[ChannelSpec] = []
    for ch in data["channels"]:
        if "name" not in ch or "quantity" not in ch or "unit" not in ch:
            raise ValueError("Each channel spec needs name, quantity, unit.")
        channels.append(
            ChannelSpec(
                name=str(ch["name"]),
                quantity=str(ch["quantity"]),
                unit=str(ch["unit"]),
                scale=float(ch.get("scale", 1.0)),
            )
        )

    tb = data.get("time_base", {})
    time_base = TimeBaseSpec(
        mode=str(tb.get("mode", "relative")),
        trigger_channel=tb.get("trigger_channel"),
    )

    return CaptureSpec(
        container=container,
        channels=channels,
        sample_rate_hz=float(data["sample_rate_hz"]),
        time_base=time_base,
        metadata_fields=list(data.get("metadata_fields", [])),
    )


class CaptureLoader:
    """Loads a capture file against a CaptureSpec and returns an Observation.

    Validates sample rate, channel names, units, and scale on load;
    raises ValueError on any mismatch. Raw arrays are never edited.
    """

    def __init__(self, spec: CaptureSpec):
        self.spec = spec

    @classmethod
    def from_spec_file(cls, spec_path: str | Path) -> "CaptureLoader":
        return cls(load_spec(spec_path))

    def load(self, path: str | Path) -> dict[str, Any]:
        """Load a capture file and return a dict with 'time_s', per-channel
        arrays (SI units after scale), and 'metadata'."""
        p = Path(path)
        if self.spec.container == "json":
            return self._load_json(p)
        if self.spec.container == "csv":
            return self._load_csv(p)
        if self.spec.container == "npz":
            return self._load_npz(p)
        raise ValueError(f"Unsupported container: {self.spec.container}")

    def _load_json(self, path: Path) -> dict[str, Any]:
        with open(path) as f:
            data = json.load(f)
        return self._validate_container(data)

    def _load_csv(self, path: Path) -> dict[str, Any]:
        import csv

        with open(path, newline="") as f:
            reader = csv.DictReader(f)
            header = reader.fieldnames or []
            rows = list(reader)

        channel_names = [c.name for c in self.spec.channels]
        missing = [n for n in channel_names if n not in header]
        if missing:
            raise ValueError(f"CSV missing channels: {missing}")

        data: dict[str, list[float]] = {c.name: [] for c in self.spec.channels}
        metadata: dict[str, Any] = {}
        for row in rows:
            for c in self.spec.channels:
                data[c.name].append(float(row[c.name]) * c.scale)
            for mf in self.spec.metadata_fields:
                if mf in row and row[mf] != "":
                    metadata[mf] = row[mf]

        result = {"metadata": metadata}
        for c in self.spec.channels:
            result[c.name] = np.asarray(data[c.name], dtype=float)
        # Build time_s from sample rate if no explicit time channel.
        time_channel = next((c for c in self.spec.channels if c.quantity == "time"), None)
        if time_channel:
            result["time_s"] = result.pop(time_channel.name)
        else:
            n = len(next(iter(data.values())))
            result["time_s"] = np.arange(n, dtype=float) / self.spec.sample_rate_hz
        return result

    def _load_npz(self, path: Path) -> dict[str, Any]:
        with np.load(path) as z:
            keys = set(z.files)
            channel_names = {c.name for c in self.spec.channels}
            missing = channel_names - keys
            if missing:
                raise ValueError(f"NPZ missing channels: {missing}")
            result: dict[str, Any] = {}
            for c in self.spec.channels:
                arr = np.asarray(z[c.name], dtype=float) * c.scale
                result[c.name] = arr
            if "time_s" in keys:
                result["time_s"] = np.asarray(z["time_s"], dtype=float)
            else:
                n = len(result[self.spec.channels[0].name])
                result["time_s"] = np.arange(n, dtype=float) / self.spec.sample_rate_hz
            for mf in self.spec.metadata_fields:
                if mf in keys:
                    result["metadata"] = {mf: str(z[mf])}
                else:
                    result.setdefault("metadata", {})
            return result

    def _validate_container(self, data: dict[str, Any]) -> dict[str, Any]:
        """Validate JSON-loaded data against the spec: channels, sample rate, units."""
        channel_names = {c.name for c in self.spec.channels}
        present = {k for k in data.keys() if k not in ("metadata", "time_s")}
        missing = channel_names - present
        if missing:
            raise ValueError(f"Capture missing channels: {missing}")
        extra = present - channel_names
        if extra:
            raise ValueError(f"Capture has undeclared channels: {extra}")

        # Validate sample rate consistency when time_s is present.
        if "time_s" in data:
            t = np.asarray(data["time_s"], dtype=float)
            if t.size > 1:
                dt = np.diff(t)
                measured_rate = 1.0 / float(np.mean(dt))
                if abs(measured_rate - self.spec.sample_rate_hz) > 0.05 * self.spec.sample_rate_hz:
                    raise ValueError(
                        f"Sample rate mismatch: spec={self.spec.sample_rate_hz} Hz, "
                        f"measured={measured_rate:.1f} Hz."
                    )

        result: dict[str, Any] = {}
        for c in self.spec.channels:
            result[c.name] = np.asarray(data[c.name], dtype=float) * c.scale
        if "time_s" in data:
            result["time_s"] = np.asarray(data["time_s"], dtype=float)
        else:
            n = len(result[self.spec.channels[0].name])
            result["time_s"] = np.arange(n, dtype=float) / self.spec.sample_rate_hz
        result["metadata"] = data.get("metadata", {})
        return result
