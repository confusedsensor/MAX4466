# Mic_stream

Streams a MAX4466 microphone from a Raspberry Pi Pico (RP2040) to a PC over USB serial. Firmware is C (Pico SDK). The host side is Python.

## Signal path

1. ADC0 samples at 64 kS/s, free-running.
2. Two chained DMA channels fill alternating buffers. The CPU is not involved in sampling.
3. The firmware averages each group of 8 samples into one (low-pass + decimation) and sends 8 kS/s frames over USB CDC.

Usable bandwidth is below 4 kHz. The 8-sample average attenuates but does not strictly limit frequencies above that; for a hard limit add an analog RC filter (for example 1 kΩ + 100 nF, about 1.6 kHz) between OUT and GP26.

## Wiring

| MAX4466 | Pico |
|---------|------|
| VCC | 3V3 (pin 36) |
| GND | GND (pin 38) |
| OUT | GP26 / ADC0 (pin 31) |

The gain trimmer on the MAX4466 board sets the signal amplitude (about 25x to 125x).

## Frame format

Little-endian, sent every 512 samples (64 ms).

| Field | Type | Meaning |
|-------|------|---------|
| magic | uint16 | `0xA55A` |
| seq | uint16 | frame counter, wraps at 65536 |
| n | uint16 | sample count (512) |
| data | uint16[n] | sum of 8 12-bit ADC readings (0–32760); divide by 8 for 12-bit counts |

## Build

Requires the Pico SDK 2.3.1, ARM toolchain, CMake and Ninja (as installed by the VS Code Pico extension under `~/.pico-sdk`).

```powershell
$s="$env:USERPROFILE\.pico-sdk"
$env:PATH="$s\toolchain\15_2_Rel1\bin;$s\ninja\v1.13.2;$s\cmake\v4.3.4\bin;$env:PATH"
cmake -S . -B build -G Ninja -Dpicotool_DIR="$s\picotool\2.3.1\picotool"
cmake --build build
```

Output: `build/mic_stream.uf2`.

## Flash

Hold BOOTSEL while connecting the Pico, then copy `build/mic_stream.uf2` to the `RPI-RP2` drive. Alternatively, with firmware already running:

```powershell
picotool load -f -x build/mic_stream.uf2
```

The firmware waits for a program to open the serial port before it starts sampling.

## Host tools

Install dependencies from the repository root: `uv pip install -r requirements.txt`.

Only one program can open the serial port at a time.

### `host/live_view.py`: live dashboard

```
python host/live_view.py [COMx] [--history 90] [--demo]
```

- Time-domain plot: last 1 s, DC removed, with RMS.
- Spectrum: 0–1000 Hz, 1 Hz bins (1 s Hann window), with peak hold.
- Spectrogram: scrolling, last `--history` seconds (default 90), new column every 0.25 s.
- Start/Stop recording button: saves `recordings/rec_<timestamp>.wav` (8 kHz, 16-bit mono, DC removed, x16 gain).
- Finds the Pico by USB ID `2E8A` if no port is given. `--demo` uses synthetic data.

### `host/receive.py`: command-line capture

```
python host/receive.py COM3 --seconds 5 --wav out.wav
```

Prints sample statistics and reports dropped frames.

## Configuration

Sample rates are set by `OVERSAMPLE`, `OUT_RATE_HZ` and `BLOCK_SAMPLES` in `main.c`. If `OUT_RATE_HZ` or `OVERSAMPLE` changes, update `RATE` and the divisor in `host/live_view.py` and `host/receive.py`.
