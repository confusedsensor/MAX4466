import serial
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

# --- CONFIGURATION ---
# Change 'COM3' to your Pico's port (e.g., '/dev/ttyACM0' on Mac/Linux)
SERIAL_PORT = 'COM5' 
BAUD_RATE = 115200

SAMPLES = 256
HALF_SAMPLES = SAMPLES // 2
HISTORY_LEN = 100  # Number of rows in the spectrogram

# Initialize serial connection
try:
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1)
except Exception as e:
    print(f"Error opening serial port: {e}")
    exit()

# Setup Data Structures
spectrogram_data = np.zeros((HISTORY_LEN, HALF_SAMPLES))

# Setup Plot
fig, (ax_spectrum, ax_spectrogram) = plt.subplots(2, 1, figsize=(10, 8))
fig.canvas.manager.set_window_title("Audio Spectrum Analyzer")

# 1. Spectrum Plot Setup
x_data = np.arange(HALF_SAMPLES)
line, = ax_spectrum.plot(x_data, np.zeros(HALF_SAMPLES), color='cyan')
ax_spectrum.set_ylim(0, 120)  # Adjust based on your room's ambient noise
ax_spectrum.set_title("Real-Time Spectrum")
ax_spectrum.set_ylabel("Magnitude (dB)")
ax_spectrum.set_facecolor('black')

# 2. Spectrogram Plot Setup
im = ax_spectrogram.imshow(spectrogram_data, aspect='auto', cmap='magma', 
                           origin='lower', vmin=0, vmax=120)
ax_spectrogram.set_title("Spectrogram")
ax_spectrogram.set_ylabel("Time History")
ax_spectrogram.set_xlabel("Frequency Bins")

def update(frame):
    try:
        # Read a line of serial data
        line_data = ser.readline().decode('utf-8').strip()
        
        if line_data:
            # Parse the comma-separated string into a NumPy array
            data = np.array([float(x) for x in line_data.split(',')])
            
            # Ensure we received the expected amount of data
            if len(data) == HALF_SAMPLES:
                # Update Spectrum Line
                line.set_ydata(data)
                
                # Update Spectrogram Matrix
                global spectrogram_data
                # Shift all rows down by 1
                spectrogram_data = np.roll(spectrogram_data, -1, axis=0)
                # Replace the top row with the new data
                spectrogram_data[-1, :] = data
                im.set_array(spectrogram_data)
                
    except Exception:
        pass # Ignore corrupt serial lines or parsing errors
        
    return line, im

# Start the animation loop
ani = FuncAnimation(fig, update, interval=20, blit=False, cache_frame_data=False)
plt.tight_layout()
plt.show()

ser.close()