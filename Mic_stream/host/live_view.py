"""Live MAX4466 dashboard: time domain, spectrum and scrolling spectrogram.

    python Mic_stream/host/live_view.py [COMx] [--history 90]

* Time domain  : last 1 s of the AC signal.
* Spectrum     : 0-1000 Hz, 1 Hz resolution (1 s Hann window at 8 kS/s).
* Spectrogram  : waterfall of the last --history seconds (default 90 s).
* Button       : start/stop recording -> Mic_stream/recordings/rec_<time>.wav

Use --demo to run on synthetic data without hardware.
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
from matplotlib.gridspec import GridSpec

RATE = 8000            # firmware streams 8 kHz (64 kS/s ADC averaged x8)
NFFT = RATE            # 1 s window -> 1 Hz bins
FMAX = 1000            # Hz shown
HOP = RATE // 4        # new spectrogram column every 0.25 s
MAGIC = b"\x5a\xa5"
OUT_DIR = Path(__file__).resolve().parent.parent / "recordings"

BG, PANEL, FG, GRID = "#0d1117", "#161b22", "#c9d1d9", "#30363d"
CYAN, PINK, GREEN, RED = "#58d6ff", "#ff7ac6", "#3fb950", "#f85149"


def find_port():
    for p in list_ports.comports():
        if p.vid == 0x2E8A:
            return p.device
    raise SystemExit("No Pico found; pass the COM port explicitly or use --demo.")


class Source(threading.Thread):
    """Collects samples (12-bit-count floats) from the Pico or a demo generator."""

    def __init__(self):
        super().__init__(daemon=True)
        self.view = deque(maxlen=NFFT)
        self.rec = []
        self.recording = False
        self.dropped = 0
        self.total = 0
        self.lock = threading.Lock()
        self.running = True

    def push(self, samples):
        with self.lock:
            self.view.extend(samples)
            self.total += len(samples)
            if self.recording:
                self.rec.append(np.asarray(samples, dtype=np.float64).copy())


class Reader(Source):
    def __init__(self, port):
        super().__init__()
        self.ser = serial.Serial(port, timeout=0.2)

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
                samples = np.frombuffer(bytes(buf[i + 6:end]), dtype="<u2") / 8.0
                del buf[:end]
                if last is not None:
                    self.dropped += (seq - last - 1) & 0xFFFF
                last = seq
                self.push(samples)


class Demo(Source):
    def __init__(self, speed=1.0):
        super().__init__()
        self.speed = speed

    def run(self):
        t = 0
        rng = np.random.default_rng(0)
        while self.running:
            n = np.arange(t, t + 512) / RATE
            f = 100 + 400 * (0.5 + 0.5 * np.sin(2 * np.pi * n / 20))  # sweeping tone
            sig = 2048 + 40 * np.sin(2 * np.pi * f * n)
            sig += 25 * np.sin(2 * np.pi * 250 * n) + 8 * rng.standard_normal(512)
            self.push(sig)
            t += 512
            time.sleep(512 / RATE / self.speed)


def style_axes(ax, title):
    ax.set_facecolor(PANEL)
    ax.set_title(title, color=FG, fontsize=11, loc="left", pad=8, fontweight="bold")
    ax.tick_params(colors=FG, labelsize=8)
    for s in ax.spines.values():
        s.set_color(GRID)
    ax.grid(True, color=GRID, alpha=0.5, linewidth=0.6)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("port", nargs="?")
    ap.add_argument("--history", type=float, default=90, help="spectrogram seconds")
    ap.add_argument("--demo", action="store_true")
    ap.add_argument("--demo-speed", type=float, default=1.0)
    ap.add_argument("--snapshot", help="save PNG after --after seconds and exit")
    ap.add_argument("--after", type=float, default=10)
    a = ap.parse_args()

    if a.demo:
        rd = Demo(a.demo_speed)
    else:
        port = a.port or find_port()
        try:
            rd = Reader(port)
        except serial.SerialException as e:
            raise SystemExit(f"Cannot open {port}: {e}\nClose any other program using it "
                             "(another live_view window, receive.py, Thonny) or replug the Pico.")
    rd.start()

    ncols = int(a.history / (HOP / RATE))
    nbins = FMAX + 1
    spec = np.full((nbins, ncols), np.nan)
    freqs = np.fft.rfftfreq(NFFT, 1 / RATE)[:nbins]
    win = np.hanning(NFFT)
    scale = 2.0 / win.sum()

    plt.rcParams.update({"font.family": "DejaVu Sans"})
    fig = plt.figure(figsize=(14, 9), facecolor=BG)
    try:
        fig.canvas.manager.set_window_title("MAX4466 live analyzer")
    except Exception:
        pass
    gs = GridSpec(2, 2, figure=fig, height_ratios=[1, 1.35], hspace=0.38, wspace=0.12,
                  left=0.06, right=0.96, top=0.93, bottom=0.2)
    ax_t = fig.add_subplot(gs[0, 0])
    ax_f = fig.add_subplot(gs[0, 1])
    ax_s = fig.add_subplot(gs[1, :])

    # --- time domain
    style_axes(ax_t, "Time domain  (AC, ADC counts)")
    tt = np.arange(NFFT) / RATE - NFFT / RATE
    (glow,) = ax_t.plot(tt, np.zeros(NFFT), color=CYAN, lw=3.5, alpha=0.18)
    (tline,) = ax_t.plot(tt, np.zeros(NFFT), color=CYAN, lw=0.9)
    ax_t.set_xlim(tt[0], 0); ax_t.set_ylim(-50, 50)
    ax_t.set_xlabel("time (s)", color=FG, fontsize=9)
    ax_t.axhline(0, color=GRID, lw=0.8)
    rms_txt = ax_t.text(0.99, 0.94, "", transform=ax_t.transAxes, ha="right", va="top",
                        color=GREEN, fontsize=10, family="monospace")

    # --- spectrum
    style_axes(ax_f, "Spectrum  (1 Hz resolution)")
    ax_f.set_xlim(0, FMAX); ax_f.set_ylim(-20, 60)
    ax_f.set_xlabel("frequency (Hz)", color=FG, fontsize=9)
    ax_f.set_ylabel("dB re 1 count", color=FG, fontsize=9)
    (fline,) = ax_f.plot(freqs, np.full(nbins, -20.0), color=PINK, lw=1.1)
    (hold,) = ax_f.plot(freqs, np.full(nbins, -20.0), color="#ffd866", lw=0.8, alpha=0.6,
                        ls="--", label="peak hold")
    ax_f.legend(loc="upper right", facecolor=PANEL, edgecolor=GRID, labelcolor=FG, fontsize=8)
    state = {"fill": None, "peak_db": np.full(nbins, -20.0), "last_col": 0,
             "t0": 0.0, "last": "", "lo": 0.0, "hi": 40.0}
    peak_txt = ax_f.text(0.01, 0.94, "", transform=ax_f.transAxes, va="top",
                         color="#ffd866", fontsize=10, family="monospace")

    # --- spectrogram
    style_axes(ax_s, f"Spectrogram  (last {a.history:.0f} s, 1 Hz bins, hop 0.25 s)")
    cmap = plt.get_cmap("magma").copy()
    cmap.set_bad(BG)
    im = ax_s.imshow(spec, origin="lower", aspect="auto", cmap=cmap, vmin=0, vmax=40,
                     extent=[-a.history, 0, 0, FMAX], interpolation="bilinear")
    ax_s.set_xlabel("time (s, 0 = now)", color=FG, fontsize=9)
    ax_s.set_ylabel("frequency (Hz)", color=FG, fontsize=9)
    ax_s.grid(False)
    cb = fig.colorbar(im, ax=ax_s, pad=0.01, fraction=0.025)
    cb.set_label("dB re 1 count", color=FG, fontsize=9)
    cb.ax.tick_params(colors=FG, labelsize=8)
    cb.outline.set_edgecolor(GRID)

    # --- controls
    status = fig.text(0.5, 0.025, "", ha="center", color=FG, fontsize=10, family="monospace")
    btn_ax = fig.add_axes([0.40, 0.058, 0.20, 0.05])
    btn = Button(btn_ax, "●  Start recording", color="#1f6f3a", hovercolor="#2a8f4b")
    btn.label.set_color("white"); btn.label.set_fontweight("bold")

    def set_btn(recording):
        btn.label.set_text("■  Stop recording" if recording else "●  Start recording")
        c, h = ("#8f2a2a", "#b03a3a") if recording else ("#1f6f3a", "#2a8f4b")
        btn.color, btn.hovercolor = c, h
        btn_ax.set_facecolor(c)

    def toggle(_):
        if not rd.recording:
            with rd.lock:
                rd.rec = []
                rd.recording = True
            state["t0"] = time.time()
            set_btn(True)
        else:
            with rd.lock:
                rd.recording = False
                data = np.concatenate(rd.rec) if rd.rec else np.array([])
            set_btn(False)
            if data.size:
                OUT_DIR.mkdir(exist_ok=True)
                path = OUT_DIR / f"rec_{datetime.now():%Y%m%d_%H%M%S}.wav"
                pcm = np.clip((data - data.mean()) * 16, -32768, 32767).astype("<i2")
                with wave.open(str(path), "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
                    w.writeframes(pcm.tobytes())
                state["last"] = f"Saved {path.name} ({data.size / RATE:.1f} s)"
            else:
                state["last"] = "Nothing recorded"
        fig.canvas.draw_idle()

    btn.on_clicked(toggle)
    t_start = time.time()

    def spectrum_of(y):
        seg = y[-NFFT:]
        seg = seg - seg.mean()
        mag = np.abs(np.fft.rfft(seg * win))[:nbins] * scale
        return 20 * np.log10(mag + 1e-3)

    def update(_):
        with rd.lock:
            y = np.array(rd.view, dtype=float)
            total = rd.total
        if y.size < 256:
            return ()
        if y.size < NFFT:
            y = np.concatenate([np.full(NFFT - y.size, y[0]), y])

        # time domain
        ac = y - np.median(y)
        glow.set_ydata(ac); tline.set_ydata(ac)
        peak = max(20.0, float(np.abs(ac).max()) * 1.25)
        ax_t.set_ylim(-peak, peak)
        rms_txt.set_text(f"RMS {np.sqrt(np.mean(ac ** 2)):6.1f}")

        # spectrum
        db = spectrum_of(y)
        fline.set_ydata(db)
        state["peak_db"] = np.maximum(state["peak_db"] - 0.05, db)
        hold.set_ydata(state["peak_db"])
        if state["fill"] is not None:
            state["fill"].remove()
        state["fill"] = ax_f.fill_between(freqs, -20, db, color=PINK, alpha=0.18, lw=0)
        k = 5 + int(np.argmax(db[5:]))
        peak_txt.set_text(f"peak {freqs[k]:.0f} Hz  {db[k]:.1f} dB")
        ax_f.set_ylim(max(-20, float(np.percentile(db, 2)) - 5), max(30.0, float(db.max()) + 8))

        # spectrogram: add a column per HOP new samples
        new = (total - state["last_col"]) // HOP
        if state["last_col"] == 0:
            new, state["last_col"] = 1, total
        if new > 0:
            state["last_col"] += new * HOP
            new = min(new, ncols)
            spec[:, :-new] = spec[:, new:]
            spec[:, -new:] = db[:, None]
            im.set_data(spec)
            valid = spec[:, ~np.isnan(spec[0])]
            lo = float(np.percentile(valid, 5)); hi = float(np.percentile(valid, 99.7)) + 3
            state["lo"] += 0.2 * (lo - state["lo"]); state["hi"] += 0.2 * (hi - state["hi"])
            im.set_clim(state["lo"], max(state["hi"], state["lo"] + 15))

        if rd.recording:
            msg = f"● REC {time.time() - state['t0']:5.1f} s"
        else:
            msg = state["last"] or "idle"
        status.set_text(f"{msg}    |    dropped frames: {rd.dropped}")

        if a.snapshot and time.time() - t_start > a.after:
            fig.savefig(a.snapshot, dpi=110, facecolor=BG)
            rd.running = False
            plt.close(fig)
        return ()

    ani = FuncAnimation(fig, update, interval=100, blit=False, cache_frame_data=False)
    try:
        plt.show()
    finally:
        rd.running = False


if __name__ == "__main__":
    main()


