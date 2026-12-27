# MAX4466 + Raspberry Pi Pico projects

Each project is a self-contained top-level folder.

| Project | Language | Description |
|---------|----------|-------------|
| [Mic_stream](Mic_stream/) | C (Pico SDK) + Python | DMA-driven ADC capture, 8 kHz USB stream, live time/spectrum/spectrogram viewer |
| [Audio_spectrum](Audio_spectrum/) | CircuitPython + Python | On-device FFT sent over serial, plotted with matplotlib |

## Setup

Python tools use the `.venv` in the repository root:

```
uv venv
uv pip install -r requirements.txt
```

C/C++ projects need the Pico SDK (see each project's README).

## Adding a project

1. Copy `_template/` to a new folder (for example `Sound_level_meter`).
2. Fill in its `README.md`: wiring, build, run.
3. Add a row to the table above.
4. Prefix commit messages with the project, for example `sound_level_meter: add RMS`.

## Conventions

- Default wiring: MAX4466 OUT to GP26 (ADC0), VCC to 3V3, GND to GND.
- Do not commit `build/`, `.venv/`, recordings (`*.wav`) or secrets. See `.gitignore`.
- Line endings are LF (`.gitattributes`, `.editorconfig`).
- `main` must stay working. Use `feature/<project>-<topic>` branches for larger changes.
