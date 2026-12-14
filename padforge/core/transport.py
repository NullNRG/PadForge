"""UsbTransport — the I/O boundary.

Single responsibility: own the pyusb device, claim the config interface
(detach the kernel driver if bound), and push 64-byte rows out the vendor
EP with sane pacing and timeouts. Protocol knowledge lives in
:mod:`padforge.core.protocol`; this file knows only bytes and timing.
"""

from __future__ import annotations

import time

import usb.core
import usb.util

from .device import MacropadDevice, parse_interfaces
from .discovery import DeviceScanner
from .protocol import ROW_LEN, frame


class TransportError(Exception):
    """Base transport failure."""


class TransportTimeout(TransportError):
    """Interrupt-OUT transfer timed out (NAK storm / dead path)."""


class UsbTransport:
    def __init__(self, vid: int = 0x1189, pid: int = 0x8890,
                 interface: int = 1, ep_out: int | None = None,
                 timeout_ms: int = 2000, pace_s: float = 0.015):
        self.vid = vid
        self.pid = pid
        self.interface = interface
        self.ep_out = ep_out          # None -> resolve from descriptors
        self.timeout_ms = timeout_ms
        self.pace_s = pace_s
        self._dev = None
        self._ep = None
        self._claimed = False
        self._last_write = 0.0
        self.device: MacropadDevice | None = None

    # ------------------------------------------------------------ connect

    def connect(self) -> MacropadDevice:
        dev = usb.core.find(idVendor=self.vid, idProduct=self.pid)
        if dev is None:
            raise TransportError(
                f"{self.vid:04x}:{self.pid:04x} not found")
        self._dev = dev

        model = MacropadDevice(vid=self.vid, pid=self.pid,
                               bus=getattr(dev, "bus", 0),
                               address=getattr(dev, "address", 0))
        model.bus_name = DeviceScanner._bus_name(model.bus)
        model.path = DeviceScanner._sysfs_path(model.bus, model.address)
        model.hub_depth = model.path.count(".")
        model.device_node = f"/dev/bus/usb/{model.bus:03d}/{model.address:03d}"
        try:
            model.product = usb.util.get_string(dev, dev.iProduct) or ""
        except Exception:
            pass
        cfg = dev.get_active_configuration()
        model.interfaces = parse_interfaces(cfg)
        model.event_nodes = DeviceScanner.event_nodes(model.path)
        self.device = model

        self._ep = self._resolve_ep(dev, cfg)
        self._claim(dev, self.interface)
        self._claimed = True
        return model

    def _resolve_ep(self, dev, cfg):
        if self.ep_out is not None:
            return dev[dev.interface(self.interface), self.ep_out] \
                if dev.interface(self.interface) else None
        i = cfg.interface(self.interface) if cfg.interface else None
        if i is None:
            i = cfg.interface(0)
        if i is None:
            return None
        for ep_d in i:
            if not (ep_d.bEndpointAddress & 0x80):   # OUT
                return dev[i.bInterfaceNumber, ep_d.bEndpointAddress]
        return None

    def _claim(self, dev, interface_number: int):
        try:
            if dev.is_kernel_driver_active(interface_number):
                dev.detach_kernel_driver(interface_number)
        except (NotImplementedError, usb.core.USBError):
            pass
        try:
            dev.set_configuration()
        except usb.core.USBError:
            pass
        try:
            usb.util.claim_interface(dev, interface_number)
        except usb.core.USBError:
            pass

    # --------------------------------------------------------------- write

    def write(self, row: bytes) -> int:
        """Write one protocol row (zero-padded to 64B). Returns ACK count."""
        if self._ep is None:
            raise TransportError("no OUT endpoint resolved")
        now = time.monotonic()
        wait = self._last_write + self.pace_s - now
        if wait > 0:
            time.sleep(wait)
        try:
            n = self._ep.write(frame(row), self.timeout_ms)
        except usb.core.USBTimeoutError as e:
            raise TransportTimeout(
                f"interrupt-OUT timed out after {self.timeout_ms} ms "
                f"(row {bytes(bytearray(row))[:8].hex(' ')})") from e
        except usb.core.USBError as e:
            raise TransportError(f"write failed: {e}") from e
        self._last_write = time.monotonic()
        return n

    # --------------------------------------------------------------- probe

    def probe_health(self) -> tuple:
        if self._dev is None:
            self.connect()
        scanner = DeviceScanner()
        verdict, detail = scanner.probe_health(self._dev)
        if self.device is not None:
            self.device.health = verdict
            self.device.health_detail = detail
        return verdict, detail

    # --------------------------------------------------------------- close

    def close(self):
        if self._dev is not None and self._claimed:
            try:
                usb.util.release_interface(self._dev, self.interface)
            except Exception:
                pass
        self._claimed = False
        self._ep = None
        self._dev = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *exc):
        self.close()
        return False