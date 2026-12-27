# Audio_spectrum

CircuitPython FFT on the Pico, plotted on the PC.

- `main.py` (runs on the Pico, CircuitPython with `ulab`): samples ADC `board.A0` (GP26) 256 times at a nominal 10 kHz using `time.sleep`, removes DC, computes the FFT, and prints the first 128 magnitude bins in dB as one comma-separated line per block.
- `spectrum_analyzer.py` (runs on the PC): reads those lines over serial at 115200 baud and plots the spectrum and a 100-row spectrogram with matplotlib.

Sampling timing is software-based, so the real sample rate is lower and uneven. For fixed-rate sampling use [Mic_stream](../Mic_stream/).

## Wiring

MAX4466 VCC to 3V3, GND to GND, OUT to GP26.

## Run

1. Install CircuitPython on the Pico and copy `main.py` to the `CIRCUITPY` drive.
2. Set `SERIAL_PORT` in `spectrum_analyzer.py` (default `COM5`).
3. `python spectrum_analyzer.py` (dependencies in the root `requirements.txt`).
