"""DeviceScanner — find the pads, map topology, probe health.

Single responsibility: enumeration. pyusb for the live devices, sysfs for
the topology (bus/address -> path/hub depth), /proc/bus/input/devices for
the input event nodes, and a GET_REPORT control probe for the health
verdict (the write-only 1189:8890 answers ``aa``).
"""

from __future__ import annotations

import re
from pathlib import Path

import usb.core
import usb.util

from .device import MacropadDevice, parse_interfaces

# Known family IDs. 1189 = "Acer Communications & Multimedia" (official
# Acer HID ID); 514c = the ch57x-1 siblings.
KNOWN_IDS = (
    [(0x1189, p) for p in (0x8830, 0x8831, 0x8832, 0x8833,
                           0x8840, 0x8842, 0x8850, 0x8851, 0x8890)]
    + [(0x514C, p) for p in (0x8850, 0x8851, 0x8890)]
)

INPUT_DEVICES = "/proc/bus/input/devices"


class DeviceScanner:
    def __init__(self, ids=KNOWN_IDS, on_log=None):
        self.ids = ids
        self.on_log = on_log or (lambda msg: None)

    # ------------------------------------------------------------- public

    def scan(self) -> list:
        """All connected family devices, fully described."""
        found = []
        for vid, pid in self.ids:
            dev = usb.core.find(idVendor=vid, idProduct=pid)
            if dev is None:
                continue
            model = self._describe(dev, vid, pid)
            self.on_log(f"found {model.label} at {model.path or '?'}")
            found.append(model)
        return found

    def scan_one(self) -> MacropadDevice | None:
        """First device found (convenience for the single-pad case)."""
        found = self.scan()
        return found[0] if found else None

    # ------------------------------------------------------------ health

    def probe_health(self, dev) -> tuple:
        """GET_REPORT 0x01 on the HID class interface.

        Returns ``(verdict, detail)``:
        - ``writeonly`` — 1-byte ``aa`` reply: the stock write-only 8890
          (EP0 alive, interrupt-OUT is the only config path).
        - ``report``    — 65-byte feature report: full readback device.
        - ``dead``      — timeout/stall: endpoint or path problem.
        """
        for iface in (1, 0, 2):
            try:
                data = dev.ctrl_transfer(0xA1, 0x01, 0x0103, iface, 64, 2000)
                data = bytes(bytearray(data))
                if len(data) == 1 and data[0] == 0xAA:
                    return "writeonly", f"GET_REPORT if{iface} -> 0xAA"
                if len(data) >= 64:
                    return "report", f"GET_REPORT if{iface} -> {len(data)}B"
                return "report", f"GET_REPORT if{iface} -> {data.hex(' ')}"
            except usb.core.USBTimeoutError:
                continue
            except usb.core.USBError as e:
                if getattr(e, "errno", None) == 13:
                    return "noperm", ("GET_REPORT denied (errno 13) — "
                                      "root or udev rule needed")
                continue
        return "dead", "no GET_REPORT response on if0/1/2"

    # ---------------------------------------------------------- internals

    def _describe(self, dev, vid, pid) -> MacropadDevice:
        model = MacropadDevice(vid=vid, pid=pid,
                               bus=getattr(dev, "bus", 0),
                               address=getattr(dev, "address", 0))
        model.bus_name = self._bus_name(model.bus)
        model.path = self._sysfs_path(model.bus, model.address)
        # "8-4" = direct root port; "1-1.4.2" = two hub hops deep.
        model.hub_depth = model.path.count(".")
        model.device_node = (f"/dev/bus/usb/{model.bus:03d}/"
                             f"{model.address:03d}")
        model.product = self._product_string(dev)
        try:
            cfg = dev.get_active_configuration()
            model.interfaces = parse_interfaces(cfg)
        except usb.core.USBError as e:
            self.on_log(f"descriptor read failed: {e}")
        model.event_nodes = self.event_nodes(model.path)
        verdict, detail = self.probe_health(dev)
        model.health = verdict
        model.health_detail = detail
        return model

    @staticmethod
    def _bus_name(bus: int) -> str:
        base = Path("/sys/bus/usb/devices")
        if not base.exists():
            return ""
        for entry in sorted(base.glob("usb*")):
            try:
                if (entry / "busnum").read_text().strip() == str(bus):
                    return entry.name
            except OSError:
                continue
        return ""

    @staticmethod
    def _sysfs_path(bus: int, address: int) -> str:
        """Map bus/address to the sysfs port path (1-1.4.2 style)."""
        base = Path("/sys/bus/usb/devices")
        if not base.exists():
            return ""
        for entry in sorted(base.glob("*")):
            if entry.name.startswith(("usb", "usb1", "usb2")):
                continue
            try:
                if (entry / "busnum").read_text().strip() == str(bus) and \
                   (entry / "devnum").read_text().strip() == str(address):
                    return entry.name
            except OSError:
                continue
        return ""

    @staticmethod
    def _product_string(dev) -> str:
        try:
            return usb.util.get_string(dev, dev.iProduct) or ""
        except Exception:
            return ""

    @staticmethod
    def event_nodes(usb_path: str) -> list:
        """Input event nodes whose Phys line matches this USB path.

        /proc/bus/input/devices blocks look like::

            I: Bus=0003 Vendor=1189 Product=8890 ...
            N: Name="..."
            P: Phys=usb-0000:7b:00.0-1.4.2/input21
            S: Sysfs=/devices/.../input/input21
            U: Uniq=
            H: Handlers=sysrq kbd event22
            B: ...

        The pad's three HID interfaces give up to three event nodes; we
        match on the port path (``1-1.4.2``) so hub-cascaded devices work.
        """
        if not usb_path:
            return []
        nodes = []
        try:
            blocks = Path(INPUT_DEVICES).read_text().split("\n\n")
        except OSError:
            return []
        for block in blocks:
            if usb_path not in block:
                continue
            m = re.search(r"H: Handlers=.*?\b(event\d+)", block)
            if m:
                nodes.append(f"/dev/input/{m.group(1)}")
        return sorted(set(nodes))