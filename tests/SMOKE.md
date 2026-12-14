# mcupeek — hardware smoke checklist

Run these with a board plugged in (developed against ModemCU v3 / ESP8266 +
CH340 on COM3). Unit tests (`python -m pytest -q`) do NOT need hardware.

1. **ports** — `mcupeek ports` lists COM3, marked `<- auto-pick`.
2. **monitor** — `mcupeek monitor` streams lines (~2 s cadence for telemetry
   firmwares), panel refreshes 1×/s, typing `PING` + ENTER prints `PONG`,
   Ctrl+C exits cleanly.
3. **CH340 regression** — leave `monitor` running for 60 s against a firmware
   that prints dots every 250 ms: there must be **no 8-second read stalls**
   (this is the `timeout=0.15, inter_byte_timeout=0.1` fix; if lines stall,
   the fix has regressed).
4. **send** — `mcupeek send PING` → `PONG` within 1 s.
5. **info** — `mcupeek info` shows all four sections; esptool section reports
   ESP8266EX / chip ID / MAC / 4MB on the ModemCU board.
6. **flash read (small)** — `mcupeek flash read --size 0x1000 -o t.bin`
   creates a 4096-byte file. Reading never modifies the board.
7. **flash write guard** — `mcupeek flash write fw.bin --address 0x0`
   (no `--yes`) refuses with exit code 2 and writes nothing.
8. **source** — `mcupeek source <dir>` lists files and prints the primary
   `.ino` with line numbers.
9. **upload** — `mcupeek upload <dir> --fqbn esp8266:esp8266:nodemcuv2
   --compile-only` builds successfully without flashing (do NOT run a real
   upload against a board whose firmware you want to keep).
10. **replug** — unplug USB during `monitor` → "port closed ... retrying"
    messages; replug → the monitor recovers (fail-soft reconnect).
