"""Live MAX4466 viewer with Start/Stop recording button.

    python Mic_stream/host/live_view.py [COMx]

Top: waveform (last ~1 s). Bottom: spectrum. Button toggles recording;
on stop the audio is saved to Mic_stream/recordings/rec_<timestamp>.wav.
"""
import argparse, struct, threading, time, wave
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np
import serial
from serial.tools import list_ports
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from matplotlib.widgets import Button

RATE = 8000  # firmware streams 8 kHz (64 kS/s ADC, averaged x8)
MAGIC = b"\x5a\xa5"
WINDOW = RATE // 2  # 0.5 s shown
OUT_DIR = Path(__file__).resolve().parent.parent / "recordings"


def find_port():
    for p in list_ports.comports():
        if p.vid == 0x2E8A:
            return p.device
    raise SystemExit("No Pico found; pass the COM port explicitly.")


class Reader(threading.Thread):
    def __init__(self, port):
        super().__init__(daemon=True)
        self.ser = serial.Serial(port, timeout=0.2)
        self.view = deque(maxlen=WINDOW)
        self.rec = []
        self.recording = False
        self.dropped = 0
        self.lock = threading.Lock()
        self.running = True

    def run(self):
        buf, last = bytearray(), None
        while self.running:
            buf += self.ser.read(4096)
            while True:
                i = buf.find(MAGIC)
                if i < 0:
                    del buf[:-1]
                    break
                if len(buf) < i + 6:
                    del buf[:i]
                    break
                seq, n = struct.unpack_from("<HH", buf, i + 2)
                end = i + 6 + 2 * n
                if len(buf) < end:
                    del buf[:i]
                    break
                samples = np.frombuffer(bytes(buf[i + 6:end]), dtype="<u2") / 8.0  # sum of 8 -> 12-bit counts
                del buf[:end]
                if last is not None:
                    self.dropped += (seq - last - 1) & 0xFFFF
                last = seq
                with self.lock:
                    self.view.extend(samples)
                    if self.recording:
                        self.rec.append(samples.copy())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("port", nargs="?")
    a = ap.parse_args()
    port = a.port or find_port()
    try:
        rd = Reader(port)
    except serial.SerialException as e:
        raise SystemExit(f"Cannot open {port}: {e}\nClose any other program using it "
                         "(another live_view window, receive.py, Thonny) or replug the Pico.")
    rd.start()

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 7))
    fig.subplots_adjust(bottom=0.18, hspace=0.35)
    (line,) = ax1.plot(np.zeros(WINDOW))
    ax1.set_ylim(-50, 50); ax1.set_xlim(0, WINDOW)
    ax1.set_title("Waveform (AC, ADC counts)"); ax1.set_xlabel("samples")
    freqs = np.fft.rfftfreq(4096, 1 / RATE)
    (sline,) = ax2.semilogy(freqs, np.ones_like(freqs))
    ax2.set_xlim(0, 2000); ax2.set_ylim(1, 1e6)
    ax2.set_title("Spectrum"); ax2.set_xlabel("Hz")
    status = fig.text(0.5, 0.02, "", ha="center")

    btn_ax = fig.add_axes([0.35, 0.06, 0.3, 0.07])
    btn = Button(btn_ax, "Start recording", color="#9fdf9f", hovercolor="#7fcf7f")
    state = {"t0": 0.0, "last": "", "rms": 0.0}

    def toggle(_):
        if not rd.recording:
            with rd.lock:
                rd.rec = []
                rd.recording = True
            state["t0"] = time.time()
            btn.label.set_text("Stop recording")
            btn.color = "#ef9f9f"; btn.hovercolor = "#df7f7f"
        else:
            with rd.lock:
                rd.recording = False
                data = np.concatenate(rd.rec) if rd.rec else np.array([], "<u2")
            btn.label.set_text("Start recording")
            btn.color = "#9fdf9f"; btn.hovercolor = "#7fcf7f"
            if data.size:
                OUT_DIR.mkdir(exist_ok=True)
                path = OUT_DIR / f"rec_{datetime.now():%Y%m%d_%H%M%S}.wav"
                pcm = ((data.astype(np.float64) - data.mean()) * 16).astype("<i2")
                with wave.open(str(path), "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
                    w.writeframes(pcm.tobytes())
                state["last"] = f"Saved {path.name} ({data.size / RATE:.1f} s)"
            else:
                state["last"] = "Nothing recorded"
        fig.canvas.draw_idle()

    btn.on_clicked(toggle)

    def update(_):
        with rd.lock:
            y = np.array(rd.view)
        if y.size:
            pad = np.full(WINDOW - y.size, y[0]) if y.size < WINDOW else y[:0]
            full = np.concatenate([pad, y]).astype(float)
            ac = full - np.median(full)
            line.set_ydata(ac)
            state["rms"] = float(np.sqrt(np.mean(ac[-4096:] ** 2)))
            peak = max(20.0, float(np.abs(ac).max()) * 1.2)
            ax1.set_ylim(-peak, peak)
            seg = y[-4096:].astype(float)
            seg = np.pad(seg, (4096 - seg.size, 0), mode="edge")
            seg = (seg - seg.mean()) * np.hanning(4096)
            sline.set_ydata(np.abs(np.fft.rfft(seg)) + 1)
        if rd.recording:
            msg = f"REC {time.time() - state['t0']:.1f} s"
        else:
            msg = state["last"]
        status.set_text(f"{msg}   level (RMS): {state['rms']:.0f}   dropped frames: {rd.dropped}")
        return line, sline

    ani = FuncAnimation(fig, update, interval=50, blit=False, cache_frame_data=False)
    try:
        plt.show()
    finally:
        rd.running = False


if __name__ == "__main__":
    main()



