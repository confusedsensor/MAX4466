import time
import board
import analogio
from ulab import numpy as np

# CircuitPython uses named pins. GP26 is alias for A0 on the Pico.
ADC_PIN = board.A0 
SAMPLES = 256        # Must be a power of 2 for FFT
SAMPLE_RATE = 10000  # Target Hz 

# Initialize the analog pin
adc = analogio.AnalogIn(ADC_PIN)
buffer = np.zeros(SAMPLES)

# Calculate delay in seconds for CircuitPython's time.sleep()
delay = 1.0 / SAMPLE_RATE

while True:
    # 1. Sample the audio
    for i in range(SAMPLES):
        # CircuitPython uses .value instead of .read_u16()
        buffer[i] = adc.value 
        time.sleep(delay)
        
    # 2. Remove DC Offset (Center the wave around 0)
    buffer = buffer - np.mean(buffer)
    
    # 3. Compute FFT
    # ulab's fft returns a tuple: (real_part, imaginary_part)
    re, im = np.fft.fft(buffer)
    
    # 4. Calculate Magnitude
    mag = np.sqrt(re**2 + im**2)
    
    # 5. Convert to Decibels (dB)
    # Avoid log(0) by enforcing a minimum value of 1
    mag = np.maximum(mag, 1)
    db = 20 * np.log10(mag)
    
    # 6. Send to PC
    # We only send the first half of the FFT (Nyquist theorem limit)
    half_db = db[:SAMPLES // 2]
    
    # Format as comma-separated string ending with a newline
    output = ",".join(["{:.1f}".format(x) for x in half_db])
    print(output)