# Mic_stream

Streams MAX4466 audio from a Raspberry Pi Pico (RP2040) over USB serial using C and the Pico SDK.
ADC free-running at 64 kS/s, averaged x8 in firmware to an 8 kHz stream (content up to ~1-3 kHz is valid), DMA ping-pong buffers, no CPU involvement in sampling.

## Wiring
| MAX4466 | Pico |
|---------|------|
| VCC | 3V3 (pin 36) |
| GND | GND (pin 38) |
| OUT | GP26 / ADC0 (pin 31) |

## Build (Pico SDK 2.3.1 via VS Code extension, in `~/.pico-sdk`)
```powershell
$s="$env:USERPROFILE\.pico-sdk"
$env:PATH="$s\toolchain\15_2_Rel1\bin;$s\ninja\v1.13.2;$s\cmake\v4.3.4\bin;$env:PATH"
cmake -S . -B build -G Ninja -Dpicotool_DIR="$s\picotool\2.3.1\picotool"
cmake --build build
```
Hold BOOTSEL, plug in the Pico, copy `build/mic_stream.uf2` to the `RPI-RP2` drive.

## Receive
```
pip install pyserial
python host/receive.py COM5 --wav out.wav --seconds 5
```
Frame format: `0xA55A | seq | n | n x uint16 samples` (little-endian; each is the sum of 8 12-bit ADC readings, divide by 8).


