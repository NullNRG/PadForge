"""EventVerifier — read the pad's HID events and match them to bindings.

Single responsibility: input capture + decoding. A background thread
select-loops over the pad's /dev/input/eventN nodes, decodes the 16-byte
``struct input_event`` (``<qqHHi``), and hands EventRecords to a callback.
The UI renders live events next to the profile's expected bindings so you
can press each control and see exactly what landed.

MSC_SCAN vendor codes (458756, 458976..458983 on the observed 1189:8890)
are knob/button identifiers the stock firmware emits; they are surfaced
as ``scan <n>`` rather than guessed.
"""

from __future__ import annotations

import os
import select
import struct
import threading
import time
from dataclasses import dataclass

EVENT_SIZE = struct.calcsize("<qqHHi")     # 16 bytes
EVENT_FMT = "<qqHHi"

EV_SYN, EV_KEY, EV_MSC = 0x00, 0x01, 0x04
MSC_SCAN = 0x04

# Vendor MSC_SCAN ids observed on the stock 1189:8890 firmware.
VENDOR_SCANS = {458756: "vendor-key", 458976: "vendor-knob-a",
                458977: "vendor-knob-b", 458979: "vendor-knob-c",
                458981: "vendor-knob-d", 458982: "vendor-knob-e",
                458983: "vendor-knob-f"}


@dataclass
class EventRecord:
    t: float                 # monotonic seconds
    wall: float              # wall clock
    source: str              # /dev/input/eventN
    ev_type: int
    code: int
    value: int
    name: str                # decoded name or raw form
    kind: str                # press|release|repeat|scan|syn|raw


def decode_record(source: str, t: float, raw: bytes) -> EventRecord | None:
    sec, usec, ev_type, code, value = struct.unpack(EVENT_FMT, raw)
    wall = time.time()
    if ev_type == EV_SYN:
        return EventRecord(t, wall, source, ev_type, code, value, "SYN", "syn")
    if ev_type == EV_KEY:
        from .keycodes import KEYBOARD_BY_USAGE
        name = KEYBOARD_BY_USAGE.get(code)
        kind = {0: "release", 1: "press", 2: "repeat"}.get(value, f"v{value}")
        label = name if name else (f"key {code}" if value else f"key {code}")
        return EventRecord(t, wall, source, ev_type, code, value, label, kind)
    if ev_type == EV_MSC and code == MSC_SCAN:
        label = VENDOR_SCANS.get(value, f"scan {value}")
        return EventRecord(t, wall, source, ev_type, code, value, label, "scan")
    return EventRecord(t, wall, source, ev_type, code, value,
                       f"ev{ev_type}/{code}", "raw")


class EventVerifier:
    """Select-loop reader over a set of event nodes."""

    def __init__(self, nodes: list, on_event=None, on_log=None):
        self.nodes = list(nodes)
        self.on_event = on_event or (lambda rec: None)
        self.on_log = on_log or (lambda msg: None)
        self._fds: dict = {}
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.events: list = []          # rolling buffer (UI trims display)

    # ------------------------------------------------------------ control

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name="padforge-events")
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1.0)
        for fd in self._fds:
            try:
                os.close(fd)
            except OSError:
                pass
        self._fds.clear()
        self._thread = None

    def clear(self):
        self.events.clear()

    def set_nodes(self, nodes: list):
        was = self.running
        if was:
            self.stop()
        self.nodes = list(nodes)
        if was:
            self.start()

    # -------------------------------------------------------------- reader

    def _run(self):
        fds = {}
        for node in self.nodes:
            try:
                fd = os.open(node, os.O_RDONLY | os.O_NONBLOCK)
                fds[fd] = node
                self.on_log(f"monitoring {node}")
            except OSError as e:
                self.on_log(f"cannot open {node}: {e}")
        self._fds = fds
        t0 = time.monotonic()
        while not self._stop.is_set() and fds:
            try:
                ready, _, _ = select.select(list(fds), [], [], 0.2)
            except (OSError, ValueError):
                break
            for fd in ready:
                try:
                    data = os.read(fd, 4096)
                except OSError:
                    data = b""
                for off in range(0, len(data) - EVENT_SIZE + 1, EVENT_SIZE):
                    rec = decode_record(fds[fd], time.monotonic() - t0,
                                        data[off:off + EVENT_SIZE])
                    if rec is None:
                        continue
                    self.events.append(rec)
                    if len(self.events) > 2000:
                        self.events = self.events[-1000:]
                    self.on_event(rec)
        for fd in fds:
            try:
                os.close(fd)
            except OSError:
                pass
        self._fds = {}

    # -------------------------------------------------------------- expect

    @staticmethod
    def expected_map(profile) -> dict:
        """ctl -> human description of what should fire."""
        return {ctl: a.describe()
                for ctl, a in sorted(profile.bindings.items())}