# MAX4466 + Raspberry Pi Pico projects

Each project lives in its own top-level folder and is self-contained.

| Project | Description |
|---------|-------------|
| [Audio_spectrum](Audio_spectrum/) | Audio spectrum analyzer |

## Adding a new project

1. Copy `_template/` to a new folder (use `snake_case` or `Capitalized_snake` consistently, e.g. `Sound_level_meter`).
2. Fill in its `README.md` (wiring, pins, how to run).
3. Add it to the table above.
4. Commit with a scope prefix, e.g. `sound_level_meter: add RMS calculation`.

## Conventions

- MicroPython; entry point is `main.py` in each project folder.
- Typical wiring: MAX4466 OUT -> GP26 (ADC0), VCC -> 3V3, GND -> GND.
- Never commit secrets (use `secrets.py`, which is git-ignored); commit a `secrets.example.py` instead.
- Branches: `main` stays working; use `feature/<project>-<topic>` for changes.
