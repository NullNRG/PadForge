"""PadForge headless CLI — the whole core without a GUI.

    padforge --cli flash_cli detect
    padforge --cli flash_cli flash --preset media_default
    padforge --cli flash_cli led reactive
    padforge --cli flash_cli verify --seconds 10

Or directly:  .venv/bin/python scripts/flash_cli.py <command>
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from padforge.core.discovery import DeviceScanner
from padforge.core.flasher import Flasher
from padforge.core.layout import Layout
from padforge.core.profile import ProfileStore
from padforge.core.transport import UsbTransport
from padforge.core.verifier import EventVerifier

DATA = Path(__file__).resolve().parent.parent / "padforge" / "data"


def _store() -> ProfileStore:
    return ProfileStore(DATA / "profiles", presets=DATA / "presets")


def _device(args):
    dev = DeviceScanner(on_log=lambda m: print(f"  · {m}")).scan_one()
    if dev is None:
        print("no macropad found")
        sys.exit(1)
    print(dev.describe())
    return dev


def cmd_detect(args):
    found = DeviceScanner(on_log=lambda m: print(f"  · {m}")).scan()
    if not found:
        print("no family devices found")
        return
    for d in found:
        print(d.describe())
        print("-" * 60)


def _transport(dev):
    t = UsbTransport(dev.vid, dev.pid, interface=1, timeout_ms=2000)
    model = t.connect()
    print(f"connected: {model.label}")
    return t


def cmd_flash(args):
    dev = _device(args)
    store = _store()
    if args.preset:
        profile = store.load_preset(args.preset)
    elif args.profile:
        profile = store.load(args.profile)
    else:
        presets = store.list_presets()
        if not presets:
            print("no --profile/--preset and no presets bundled")
            sys.exit(1)
        profile = store.load_preset(presets[0])
    if args.layer:
        profile.layer = args.layer
    layout = (Layout.from_preset(args.layout) if args.layout
              else Layout.from_preset(
                  "3 keys + 1 knob (MINI KeyBoard / 1189:8890)"))
    print(f"flashing profile '{profile.name}' "
          f"layer {profile.layer}, {len(profile.bindings)} bindings")
    t = _transport(dev)
    result = Flasher(t).flash_profile(profile, layout)
    for line in result.log_lines():
        print(line)
    print(("FLASH COMPLETE" if result.ok else "FLASH INCOMPLETE")
          + (f" via {result.opener}" if result.opener else ""))
    t.close()
    sys.exit(0 if result.ok else 1)


def cmd_led(args):
    dev = _device(args)
    t = _transport(dev)
    res = Flasher(t).flash_led(args.mode, args.dialect)
    print(res.steps[0].label, "->", "OK" if res.ok else res.steps[0].error)
    t.close()


def cmd_variant(args):
    dev = _device(args)
    L = Layout.from_preset(args.layout) if args.layout else Layout.from_preset(
        "3 keys + 1 knob (MINI KeyBoard / 1189:8890)")
    t = _transport(dev)
    Flasher(t).declare_variant(L)
    t.close()


def cmd_verify(args):
    dev = _device(args)
    if not dev.event_nodes:
        print("no event nodes found for this device")
        sys.exit(1)
    print(f"nodes: {', '.join(dev.event_nodes)}")
    recs = []
    v = EventVerifier(dev.event_nodes, on_event=lambda r: recs.append(r))
    v.start()
    print(f"monitoring for {args.seconds}s — press buttons / turn the knob")
    try:
        for i in range(args.seconds):
            time.sleep(1)
            sys.stdout.write(f"\r  {i + 1}/{args.seconds}s "
                             f"({len(recs)} events)   ")
            sys.stdout.flush()
    finally:
        v.stop()
    print()
    for r in recs:
        print(f"  {r.source.split('/')[-1]:>8}  {r.name:<16} {r.kind:<8} "
              f"code {r.code} val {r.value}")
    print(f"{len(recs)} events total")


def main():
    ap = argparse.ArgumentParser(prog="flash_cli",
                                 description="PadForge headless CLI")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("detect", help="scan and describe devices")

    f = sub.add_parser("flash", help="flash a profile")
    f.add_argument("--profile", help="saved profile name")
    f.add_argument("--preset", help="bundled preset name")
    f.add_argument("--layer", type=int)
    f.add_argument("--layout")

    l = sub.add_parser("led", help="write an LED mode")
    l.add_argument("mode", choices=["off", "reactive", "cycle"])
    l.add_argument("--dialect", default="vmacropad",
                   choices=["vmacropad", "k8890"])

    v = sub.add_parser("variant", help="declare variant geometry")
    v.add_argument("--layout")

    ver = sub.add_parser("verify", help="monitor events for N seconds")
    ver.add_argument("--seconds", type=int, default=10)

    args = ap.parse_args()
    {"detect": cmd_detect, "flash": cmd_flash, "led": cmd_led,
     "variant": cmd_variant, "verify": cmd_verify}[args.cmd](args)


if __name__ == "__main__":
    main()