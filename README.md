# PadForge

Configuration suite for **CH57x/CH55x USB macropads** — the 3-key + knob
"MINI KeyBoard" family that shows up as `1189:8890` *"Acer Communications
& Multimedia"* (and its `884x`/`885x` siblings). Detect, configure,
flash, verify, profile, LED, and test — over raw libusb, no vendor
software, no Windows.

```
⌨ PadForge
├── Detect      scan · topology · hub depth · health probe · event nodes
├── Configure   visual pad · click-to-assign · key/media/mouse/macro · flash
├── Profiles    YAML library + bundled presets
├── LED         off / reactive / cycle (two wire dialects)
└── Test        live HID event monitor vs expected bindings
```

## Why this exists

The stock firmware on these pads is write-only: the config channel is a
vendor HID interface (if1, OUT-only EP `0x02`) and there is no readback.
Four independent tool stacks (kriomant's `ch57x-keyboard-tool`, WonKey,
a Go mapper, and raw pyusb) all NAK'd the same way on one machine — and
the pad was fine the whole time. **A cascaded USB hub pair was eating the
interrupt-OUT transfers.** Direct root port, same protocol, first-try
flash. PadForge encodes every lesson: the verified wire protocol, the
opener fallback, the health probe, and the hub-depth readout.

## Install

```bash
git clone https://github.com/NullNRG/PadForge.git && cd PadForge
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# raw USB + input access (one-time; or run as root):
sudo bash scripts/install_udev.sh    # then replug the pad
```

## Usage

```bash
.venv/bin/python -m padforge                  # GUI
.venv/bin/python scripts/flash_cli.py detect  # headless
.venv/bin/python scripts/flash_cli.py flash --preset media_default
.venv/bin/python scripts/flash_cli.py led reactive
.venv/bin/python scripts/flash_cli.py verify --seconds 10
```

### The verification loop

1. **Detect** — scan; check health (`writeonly` = GET_REPORT answers `aa`,
   the stock write-only behavior) and **hub depth** (0 = direct root port;
   >0 through hubs = suspect the path if writes NAK).
2. **Configure** — click any key or knob action, assign a binding:
   - **key** — modifiers + any keyboard usage (`ctrl+shift+f13`, or raw `0xNN`)
   - **media** — consumer page (`playpause`, `previous`, `volumeup`, … or `0xHHHH`)
   - **mouse** — button / wheel / modifier *(unverified on 8890 — test it)*
   - **macro** — up to 16 `[mod, code]` strokes *(unverified on 8890 — test it)*
3. **Flash** — `03 a1 <layer>` opener (fallback `03 fe <layer> 01 01`),
   one row per binding, `03 aa aa` save. Per-step ACK log.
4. **Test** — start the monitor, press each control, watch events land
   against the expected map. MSC_SCAN vendor codes are surfaced as-is.

## Wire protocol (verified 2026-12 on a real 1189:8890)

All rows are 64 bytes, report ID `0x03`, zero-padded.

| Row | Bytes | Meaning |
|---|---|---|
| opener A | `03 a1 <layer>` | layer select (verified opener) |
| opener B | `03 fe <layer> 01 01` | k8890 start (fallback) |
| key | `03 <ctl> <layer<<4\|1> 01 01 <mod> <code>` | keyboard binding |
| media | `03 <ctl> <layer<<4\|2> <lo> <hi>` | consumer usage, low byte first |
| mouse | `03 <ctl> <layer<<4\|3> <btn> 00 00 <wheel> <mod>` | *(unverified)* |
| macro | `03 <ctl> <layer<<4\|2> <len> [i, mod, code]…` | *(unverified)* |
| save | `03 aa aa` | commit to pad flash |
| led | `03 b0 08 <mode>` / k8890 `03 b0 18 <mode>` | off / reactive / cycle |
| variant | `03 fc fc <keys> <knobs>` | geometry declaration — wrong = "broken hardware" |
| identify | `03 fb fb fb` | readback only on IN-capable units |

Controls: keys `0x01..0x0C`; knob action slots `0x0D/0x0E/0x0F`
(ccw / press / cw on the verified pad — swap `0x0D`/`0x0F` if your knob
spins inverted).

Media usages: play/pause `0x00CD`, next `0x00B0`, prev `0x00B1`,
vol+ `0x00E9`, vol− `0x00EA`, mute `0x00E2`.

## Escape hatches

- **Writes NAK on every stack** → direct root port first; hub cascades eat
  interrupt-OUT. Then the MiniKeys bootloader: bridge pin 12 (D+) ↔ pin 11
  (3.3 V) through 10 k while plugging in → `4348:55e0` WCH ISP; the
  [MiniKeys-Firmware](https://github.com/MeLlamoCarl/MiniKeys-Firmware)
  flasher takes it from there (one-way: stock can't be read back).
- **Keys misbehave after a variant write** → redeclare `(3, 1)`.

## Layout

```
padforge/
├── core/           protocol · transport · flasher · discovery · profile ·
│                   keycodes · layout · verifier · device model
├── ui/             theme · widgets · app shell · 5 tabs
├── data/presets/   media_default · editing · gaming
├── scripts/        flash_cli.py · install_udev.sh
└── tests/          protocol (pinned to verified bytes) · profile · keycodes
```

Single-responsibility classes throughout: `protocol.py` is pure builders
(no I/O), `transport.py` owns bytes and timing, `flasher.py` orchestrates,
`discovery.py` enumerates, `verifier.py` captures events, tabs render.

## Credits

Protocol knowledge and RE from the community: **kriomant**
(ch57x-keyboard-tool), **wimpysworld** (WonKey), **nonatofabio**
(macrokey-driver — the `03 a1 01` opener), **soyunomas** (macroknob),
**visiuun** (VMacropad), **jvspier** (macropad-rebind PROTOCOL.md),
**civcode** (ch57x-keyboard-tool-cpp RE doc), **MeLlamoCarl**
(MiniKeys-Firmware), **biemster** (Hackaday 189914), **xaviesteve**
(the Acer identity guide).

## License

MIT — see [LICENSE](LICENSE).