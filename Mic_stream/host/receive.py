"""Read the MAX4466 stream from the Pico and optionally save to WAV.

    pip install pyserial
    python receive.py COM5 --wav out.wav --seconds 5
"""
import argparse, struct, wave, serial

MAGIC = 0xA55A
RATE = 8000


def frames(ser):
    sync = b"\x5a\xa5"  # little-endian 0xA55A
    last = None
    while True:
        if ser.read(1) != sync[:1] or ser.read(1) != sync[1:]:
            continue
        seq, n = struct.unpack("<HH", ser.read(4))
        data = ser.read(2 * n)
        if len(data) < 2 * n:
            continue
        if last is not None and seq != (last + 1) & 0xFFFF:
            print(f"dropped {(seq - last - 1) & 0xFFFF} frame(s)")
        last = seq
        yield [v / 8.0 for v in struct.unpack(f"<{n}H", data)]  # sum of 8 -> 12-bit counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("port")
    ap.add_argument("--wav")
    ap.add_argument("--seconds", type=float, default=5)
    a = ap.parse_args()
    ser = serial.Serial(a.port, timeout=1)
    out = []
    need = int(a.seconds * RATE)
    for blk in frames(ser):
        out.extend(blk)
        if len(out) >= need:
            break
    mean = sum(out) / len(out)
    print(f"{len(out)} samples, mean={mean:.0f}, min={min(out)}, max={max(out)}")
    if a.wav:
        with wave.open(a.wav, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
            w.writeframes(struct.pack(f"<{len(out)}h",
                          *[int((s - mean) * 16) for s in out]))


if __name__ == "__main__":
    main()

