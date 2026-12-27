"""Capture the Mic_stream serial stream and optionally save it as a WAV file.

Usage:
    python receive.py COM3 --seconds 5 --wav out.wav

Prints sample count, mean, min and max (in 12-bit ADC counts). Dropped frames
are reported when the sequence number skips.
"""
import argparse
import struct
import wave

import serial

RATE = 8000           # samples per second streamed by the firmware
OVERSAMPLE = 8        # firmware sends the sum of 8 readings per sample
SYNC = b"\x5a\xa5"    # 0xA55A, little-endian


def frames(ser):
    """Yield one list of samples (12-bit counts) per frame.

    Frame: magic(u16) seq(u16) n(u16) data(n * u16), little-endian.
    Bytes are skipped until the magic is found.
    """
    last = None
    while True:
        if ser.read(1) != SYNC[:1] or ser.read(1) != SYNC[1:]:
            continue
        seq, n = struct.unpack("<HH", ser.read(4))
        data = ser.read(2 * n)
        if len(data) < 2 * n:
            continue
        if last is not None and seq != (last + 1) & 0xFFFF:
            print(f"dropped {(seq - last - 1) & 0xFFFF} frame(s)")
        last = seq
        yield [v / OVERSAMPLE for v in struct.unpack(f"<{n}H", data)]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("port", help="serial port, e.g. COM3")
    ap.add_argument("--wav", help="output WAV path")
    ap.add_argument("--seconds", type=float, default=5, help="capture length")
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
        # Remove DC offset, apply fixed x16 gain, write 16-bit mono PCM.
        pcm = [max(-32768, min(32767, int((s - mean) * 16))) for s in out]
        with wave.open(a.wav, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(struct.pack(f"<{len(pcm)}h", *pcm))


if __name__ == "__main__":
    main()
