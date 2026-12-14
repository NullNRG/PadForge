"""MacropadDevice — the device model plus descriptor parsing.

Everything the UI and flasher need to know about one detected pad lives
here: addressing (bus/address/sysfs path/hub depth), interface and endpoint
map, health-probe verdict, and the input event nodes the pad exposes.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class EndpointInfo:
    address: int          # bEndpointAddress (0x81 = IN ep 1, 0x02 = OUT ep 2)
    direction: str        # "IN" | "OUT"
    transfer: str         # "control" | "isochronous" | "interrupt" | "bulk"
    max_packet: int
    interval: int

    @property
    def number(self) -> int:
        return self.address & 0x0F

    def label(self) -> str:
        return (f"EP 0x{self.address:02X} {self.direction} "
                f"{self.transfer} {self.max_packet}B"
                + (f" i{self.interval}" if self.transfer == "interrupt" else ""))


@dataclass
class InterfaceInfo:
    number: int
    klass: int
    subclass: int
    protocol: int
    endpoints: list = field(default_factory=list)

    def out_endpoint(self):
        for ep in self.endpoints:
            if ep.direction == "OUT":
                return ep
        return None

    def in_endpoint(self):
        for ep in self.endpoints:
            if ep.direction == "IN":
                return ep
        return None

    def label(self) -> str:
        eps = ", ".join(ep.label() for ep in self.endpoints) or "no endpoints"
        return f"if{self.number} class 0x{self.klass:02X} — {eps}"


def _klass_name(klass: int) -> str:
    return {0x03: "HID", 0x01: "audio", 0x07: "printer",
            0xFF: "vendor"}.get(klass, f"0x{klass:02X}")


@dataclass
class MacropadDevice:
    vid: int
    pid: int
    bus: int
    address: int
    bus_name: str = ""                       # e.g. usb-0000:7b:00.0
    path: str = ""                           # sysfs path, e.g. 1-1.4.2
    hub_depth: int = 0                       # 0 = direct root port
    interfaces: list = field(default_factory=list)
    product: str = ""
    health: str = "unprobed"                 # unprobed|writeonly|report|dead
    health_detail: str = ""
    event_nodes: list = field(default_factory=list)   # /dev/input/eventN
    device_node: str = ""                    # /dev/bus/usb/...

    # ------------------------------------------------------------- helpers

    @property
    def key(self) -> str:
        return f"{self.vid:04x}:{self.pid:04x}"

    @property
    def label(self) -> str:
        return f"{self.key} bus {self.bus:03d} addr {self.address:03d}"

    def interface(self, number: int):
        for i in self.interfaces:
            if i.number == number:
                return i
        return None

    def find_out_ep(self, interface_number: int = 1):
        """Best OUT endpoint for the config channel of this interface."""
        i = self.interface(interface_number)
        if i is None:
            i = self.interface(0)
        return i.out_endpoint() if i else None

    def describe(self) -> str:
        lines = [
            f"USB {self.vid:04x}:{self.pid:04x}  bus {self.bus:03d} "
            f"address {self.address:03d}",
            f"path {self.path or '?'}  hub depth {self.hub_depth} "
            f"({self.bus_name or '?'})",
            f"health: {self.health}" + (f" — {self.health_detail}"
                                        if self.health_detail else ""),
            f"event nodes: {', '.join(self.event_nodes) or 'none found'}",
            f"device node: {self.device_node or '?'}",
        ]
        for i in self.interfaces:
            lines.append(f"  {_klass_name(i.klass):7s} {i.label()}")
        return "\n".join(lines)

    def write_access(self) -> bool:
        """Can this user open the device node for writing?"""
        if not self.device_node:
            return False
        try:
            return os.access(self.device_node, os.W_OK)
        except OSError:
            return False

    def read_access(self) -> bool:
        return all(os.access(n, os.R_OK) for n in self.event_nodes) \
            if self.event_nodes else False


def parse_interfaces(config) -> list:
    """Walk a pyusb configuration into InterfaceInfo objects."""
    out = []
    for desc in config:
        iface_num = desc.bInterfaceNumber
        # find existing (descriptors iterate per-interface with alt settings)
        info = next((i for i in out if i.number == iface_num), None)
        if info is None:
            info = InterfaceInfo(iface_num, desc.bInterfaceClass,
                                 desc.bInterfaceSubClass, desc.bInterfaceProtocol)
            out.append(info)
        for ep_d in desc:
            addr = ep_d.bEndpointAddress
            direction = "IN" if addr & 0x80 else "OUT"
            ttype = {0x00: "control", 0x01: "isochronous",
                     0x02: "interrupt", 0x03: "bulk"}.get(ep_d.bmAttributes & 0x03, "?")
            info.endpoints.append(EndpointInfo(
                addr, direction, ttype, ep_d.wMaxPacketSize,
                getattr(ep_d, "bInterval", 0)))
    return out