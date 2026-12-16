"""Parse the RDK wire protocol (see protocol/SPEC.md) into typed events."""
from __future__ import annotations

from dataclasses import dataclass, field

PROTOCOL_VERSION = 1
_PREFIX = f"#RDK{PROTOCOL_VERSION} "


@dataclass
class Event:
    kind: str                     # HELLO SCAN I2C RAW OUT FN | PIN PWM KIT | TEXT
    fields: dict = field(default_factory=dict)
    raw: str = ""
    host_time: float = 0.0        # laptop clock (seconds) when the line arrived

    def num(self, key: str, default: float = 0.0) -> float:
        try:
            return float(self.fields.get(key, default))
        except (TypeError, ValueError):
            return default


class ProtocolError(ValueError):
    pass


def _parse_kv(parts: list[str]) -> dict:
    out = {}
    for p in parts:
        if "=" in p:
            k, v = p.split("=", 1)
            out[k] = v
    return out


def parse_line(line: str, host_time: float = 0.0) -> Event:
    """Turn one serial line into an Event. Non-protocol lines become TEXT."""
    line = line.rstrip("\r\n")
    if line.startswith("#RDK") and not line.startswith(_PREFIX):
        version = line[4:].split(" ", 1)[0]
        raise ProtocolError(f"unsupported RDK protocol version {version!r}; "
                            f"this engine speaks version {PROTOCOL_VERSION}")
    if line.startswith(_PREFIX):
        parts = line[len(_PREFIX):].split(" ")
        return Event(parts[0], _parse_kv(parts[1:]), line, host_time)
    if line.startswith("#SIM PIN ") or line.startswith("#SIM PWM "):
        _, kind, pin, val = line.split(" ")
        return Event(kind, {"pin": pin, "v": val}, line, host_time)
    if line.startswith("#SIM KIT "):
        return Event("KIT", _parse_kv(line.split(" ")[2:]), line, host_time)
    return Event("TEXT", {"text": line}, line, host_time)
