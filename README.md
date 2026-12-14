# mcupeek

Peek into any Arduino or ESP board plugged into your PC — live serial output,
chip identity, flash dump, and your local sketch source, from one CLI.

```
mcupeek ports      # list serial ports
mcupeek monitor    # live terminal for any firmware
mcupeek info       # boot banner + chip ID / MAC / flash size + capability probe
mcupeek flash read # dump the firmware binary from the chip
mcupeek source     # show your local .ino / .h / .cpp files
mcupeek upload     # compile + upload via arduino-cli (if installed)
```

## Features

- **`mcupeek monitor`** — live terminal that works with **any** board and any
  firmware: timestamped lines, a 1 s status panel (never looks frozen),
  type-and-enter commands, auto port detection, fail-soft reconnect if you
  unplug the cable.
- **`mcupeek info`** — four-phase identity: serial-port metadata (VID/PID),
  boot banner via a deliberate DTR/RTS reset, Espressif chip details via
  esptool (chip type, chip ID, MAC, flash size), and a `PING`/`HELP`
  capability probe of the running firmware.
- **`mcupeek flash`** — `read` dumps the entire flash to a `.bin` file
  (read-only, never modifies the board); `write` uploads a firmware binary
  (guarded behind an explicit `--yes`).
- **`mcupeek source`** — discovers your local sketch (`.ino`), lists its
  files, and prints the source with line numbers.
- **`mcupeek upload`** — wraps `arduino-cli compile` + `upload` when
  arduino-cli is installed; `--compile-only` verifies the build without
  touching the device.
- **`mcupeek send`** — one-shot command + reply, for scripts and tests.

## Install

Requires Python ≥ 3.10.

```powershell
git clone https://github.com/yasar-afk/mcupeek.git
cd mcupeek
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[esp,dev]"   # [esp] = esptool, [dev] = pytest
.venv\Scripts\mcupeek --help
```

- Core dependency: `pyserial` only.
- `[esp]` extra installs `esptool` (needed for `info` chip detection and
  `flash` on ESP8266/ESP32 boards).
- Without esptool, `info` and `flash` degrade gracefully — `monitor`, `send`,
  `ports`, and `source` always work.

## Quick start

```powershell
mcupeek ports             # is your board listed? which COM port?
mcupeek info              # what chip is it? what is the firmware doing?
mcupeek monitor           # watch it live; type PING and press ENTER
mcupeek flash read        # keep a backup of whatever is on the chip
mcupeek source .\Blink    # show the local sketch
```

## Command reference

### `mcupeek ports`
Lists every serial port with VID/PID and marks the one auto-detection would pick
(CH340 / CP210x / FTDI / Espressif USB, then a fuzzy USB/SERIAL fallback).

### `mcupeek monitor [--port COMx] [--baud N] [--no-panel] [--log FILE] [--raw]`
Live terminal. Every received line is timestamped (`<< line`), every command you
type is echoed (`>> cmd`), and a status panel refreshes once per second
(rx/tx counters, last line, last command). `--log FILE` mirrors everything to a
file; `--raw` strips decoration for piping.

### `mcupeek send CMD [--port] [--wait S] [--repeat N] [--interval S] [--json] [--raw]`
Sends one command, collects the reply for `--wait` seconds (default 1.0), prints
it, exits. `--json` pretty-prints any JSON response.

### `mcupeek info [--port]`
Four fail-soft phases (one failure never aborts the rest):

1. **Port identity** — device, description, VID:PID, manufacturer, serial.
2. **Boot banner** — resets the board via DTR/RTS and captures 2.5 s of output
   (works on AVR too), then probes the firmware with `PING` and `HELP`.
3. **Espressif chip** (esptool, subprocess) — chip type, chip ID, MAC, flash
   size/manufacturer.
4. **Non-ESP boards** — esptool can't identify AVR/STM32 chips; the section
   says so and suggests `monitor` instead. Exit code stays 0.

### `mcupeek flash read [--port] [--address A] [--size S] [-o FILE]`
Dumps flash to a file. Size is auto-detected from esptool's `flash-id`
(`Detected flash size: 4MB`), or pass `--size 4MB|0x100000|1048576`.
**Reading never modifies the board.**

### `mcupeek flash write FILE --address A --yes [--erase] [--port]`
Writes a firmware binary. **Refuses to run without `--yes`** — wrong
address/firmware can brick the board. Keep `mcupeek monitor` closed first
(only one program can hold a COM port).

### `mcupeek source [DIR] [--file N] [--all] [--no-content] [--max-lines N]`
Finds a sketch: the given directory, else `*.ino` in the current directory,
else one level of subdirectories. Lists all source files and prints the
primary `.ino` (the one matching the folder name) with line numbers.

### `mcupeek upload DIR --fqbn FQBN [--port] [--compile-only] [--verify] [--cli PATH]`
Wraps arduino-cli (auto-discovered in `%LOCALAPPDATA%\arduino-cli` or on PATH).
`--fqbn` is required — auto board detection is unreliable. Use `--compile-only`
to verify the build without flashing. Close `mcupeek monitor` first.

## ⚠️ CH340 gotcha (important!)

CH340 USB-serial drivers can extend pyserial's read timeout while bytes keep
trickling. With a plain `timeout=0.3`, a firmware that prints a dot every
250 ms can block `read()` for **8+ seconds** — the timeout never fires because
a byte always arrives just in time.

mcupeek always opens ports with:

```python
serial.Serial(port, baud, timeout=0.15, inter_byte_timeout=0.1)
```

The 100 ms inter-byte timeout returns the read during the gap between dots.
**If you write your own pyserial scripts, copy these settings.**

## Device firmware protocol (example: ModemCU)

Line commands @ 115200 baud:

```
PING    -> PONG uptime=... heap=...
STATUS  -> one-line JSON
WIFI / IP / SCAN / REBOOT / HELP
```

Some firmwares also stream telemetry every 2 s:

```
TLM {"gateway_id":"...","sys":{"ip":"...","rssi":-62,"heap":49152,"uptime_s":412}}
```

mcupeek treats any JSON-looking line generically — no firmware lock-in.

## Demo transcript (real output, ESP8266 on COM3)

```
$ mcupeek info --port COM3
── Port ─────────────────────────────────────────
device : COM3
desc   : CH340 Serial COM3
VID:PID: 1a86:7523   manufacturer: wch.cn

── Boot banner (DTR/RTS reset, 2.5 s) ───────────
ets Jan  8 2016,rst cause:2, boot mode:(1,6)

── Espressif chip (esptool) ─────────────────────
chip type : ESP8266EX
chip ID   : 0x00fed5e6
MAC       : bc:dd:c2:fe:d5:e6
flash     : 4MB

── Firmware capability probe ────────────────────
PING -> PONG                          OK
HELP -> 7 lines: PING STATUS WIFI IP SCAN REBOOT HELP

$ mcupeek monitor --port COM3
[14:02:11.101] << TLM {"gateway_id":"GW-SISTEM","sys":{"ip":"192.168.137.126","rssi":-62,...}}
[14:02:12.104] >> PING
[14:02:12.107] << PONG uptime=412s heap=49152
[PANEL ] 14:02:13 | port=COM3 | rx=142 (json=71) tx=1 | last rx: 0.4s ago
```

## Testing

```powershell
.venv\Scripts\python -m pytest -q     # unit tests, no hardware needed
```

Hardware smoke checklist (board on COM3): see [`tests/SMOKE.md`](tests/SMOKE.md).

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Erişim engellendi` / access denied | Another program holds the port — close Arduino Serial Monitor / other terminals first. Not an admin-rights issue. |
| esptool: `Failed to connect` | Hold the **BOOT** button while running, check `--port`, check the USB cable (data cable, not charge-only). |
| `info` says "could not identify a chip" | Normal for non-ESP boards (AVR/STM32) — use `monitor` / `send`. |
| No COM port listed | Driver missing (CH340/CP210x) or bad cable; check Aygıt Yöneticisi / Device Manager. |
| `upload`: FQBN `Unknown` | Pass `--fqbn` explicitly (e.g. `esp8266:esp8266:nodemcuv2`). |

## Dosya yapısı (klasör haritası)

```
mcupeek\
├── Baslat.bat         ← TEK TIKLA BAŞLAT (çift tıkla → menü; ilk açılışta kurulumu da kendisi yapar)
├── mcupeek\            ← PYTHON KODLARI (asıl program burada)
│   ├── cli.py             komut satırı: tüm alt komutlar buradan yönetilir
│   ├── ports.py           port bulma + seri bağlantı (CH340 ayarları burada)
│   ├── monitor.py         canlı terminal + durum paneli
│   ├── probe.py           info komutu: chip bilgisi (esptool)
│   ├── flash.py           flash okuma/yazma
│   ├── source.py          .ino dosyalarını gösterme
│   ├── upload.py          arduino-cli ile yükleme
│   └── __init__.py        paket tanımı (sürüm numarası)
├── examples\           ← örnek sketch'ler (PingResponder)
├── tests\              ← otomatik testler (pytest) + SMOKE.md
├── .venv\              ← kurulum klasörü (dokunma; gizli tutulur)
├── pyproject.toml      ← paket kurulum bilgileri
├── README.md           ← bu dosya (İngilizce kılavuz + Türkçe özet)
├── LICENSE             ← MIT lisansı
└── .gitignore          ← git'in yok sayacağı dosyalar
```

Hızlı komutlar (hepsi proje kökünden):

```powershell
Baslat.bat                     # EN KOLAYI: çift tıkla → menü açılır
.venv\Scripts\mcupeek --help   # komut listesi
.venv\Scripts\mcupeek ports    # kart takılı mı?
.venv\Scripts\mcupeek monitor  # canlı terminal
```

## Türkçe (özet)

**mcupeek**, USB ile bilgisayara takılan Arduino/ESP kartlarını denetlemenizi
sağlayan bir Python komut satırı aracıdır: canlı seri terminal (`monitor`),
çip bilgisi — chip ID / MAC / flash boyutu (`info`), flash yedeği
(`flash read`), yerel `.ino` dosyalarını görüntüleme (`source`) ve arduino-cli
varsa derleme+yükleme (`upload`).

Önemli: CH340 sürücüsü için özel `timeout=0.15, inter_byte_timeout=0.1`
ayarını içerir (yukarıdaki "CH340 gotcha" bölümüne bakın) — kendi
scriptlerinizi yazarken bu ayarları kopyalayın.

Kurulum ve komutlar için yukarıdaki İngilizce bölümler geçerlidir.

## License

MIT © yasar-afk
