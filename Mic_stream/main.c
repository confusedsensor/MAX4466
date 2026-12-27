/*
 * MAX4466 -> Raspberry Pi Pico (RP2040) USB audio streamer.
 *
 * Pipeline:
 *   1. ADC0 (GP26) runs free at SAMPLE_RATE_HZ (64 kS/s).
 *   2. Two chained DMA channels fill two buffers alternately (ping-pong), so
 *      sampling continues without CPU involvement.
 *   3. When a buffer is full, the CPU averages each group of OVERSAMPLE raw
 *      samples into one output sample (boxcar low-pass + decimation to
 *      OUT_RATE_HZ = 8 kHz) and sends one frame over USB CDC while DMA fills
 *      the other buffer.
 *
 * Frame format (little-endian, no padding):
 *   uint16 magic     0xA55A
 *   uint16 seq       increments per frame, wraps at 65536
 *   uint16 n         number of samples that follow (BLOCK_SAMPLES)
 *   uint16 data[n]   sum of OVERSAMPLE 12-bit readings (0..32760);
 *                    divide by OVERSAMPLE for 12-bit counts
 *
 * Wiring: MAX4466 VCC -> 3V3, GND -> GND, OUT -> GP26.
 */
#include <stdio.h>
#include "pico/stdlib.h"
#include "hardware/adc.h"
#include "hardware/dma.h"

#define MIC_GPIO        26
#define MIC_ADC_INPUT   0                          /* GP26 = ADC0 */
#define OVERSAMPLE      8u                         /* raw samples per output sample */
#define OUT_RATE_HZ     8000u                      /* streamed sample rate */
#define SAMPLE_RATE_HZ  (OUT_RATE_HZ * OVERSAMPLE) /* raw ADC rate: 64 kS/s */
#define BLOCK_SAMPLES   512u                       /* output samples per frame (64 ms) */
#define RAW_SAMPLES     (BLOCK_SAMPLES * OVERSAMPLE)
#define FRAME_MAGIC     0xA55Au
#define ADC_CLK_HZ      48000000.0f                /* ADC clock on RP2040 */

typedef struct __attribute__((packed)) {
    uint16_t magic;
    uint16_t seq;
    uint16_t n;
} frame_hdr_t;

static uint16_t buf[2][RAW_SAMPLES];   /* DMA ping-pong targets */
static uint16_t out[BLOCK_SAMPLES];    /* decimated block to send */
static int dma_chan[2];

/* Configure ADC0 for free-running sampling with results pushed to the FIFO. */
static void setup_adc(void) {
    adc_init();
    adc_gpio_init(MIC_GPIO);
    adc_select_input(MIC_ADC_INPUT);
    adc_fifo_setup(true,    /* write results to FIFO */
                   true,    /* raise DREQ for DMA */
                   1,       /* DREQ threshold: 1 sample */
                   false,   /* no error bit */
                   false);  /* keep full 12-bit values */
    adc_set_clkdiv(ADC_CLK_HZ / SAMPLE_RATE_HZ - 1.0f);
}

/* Two DMA channels, each chained to the other, reading the ADC FIFO. */
static void setup_dma(void) {
    for (int i = 0; i < 2; i++) dma_chan[i] = dma_claim_unused_channel(true);
    for (int i = 0; i < 2; i++) {
        dma_channel_config c = dma_channel_get_default_config(dma_chan[i]);
        channel_config_set_transfer_data_size(&c, DMA_SIZE_16);
        channel_config_set_read_increment(&c, false);
        channel_config_set_write_increment(&c, true);
        channel_config_set_dreq(&c, DREQ_ADC);
        channel_config_set_chain_to(&c, dma_chan[i ^ 1]);
        dma_channel_configure(dma_chan[i], &c, buf[i], &adc_hw->fifo,
                              RAW_SAMPLES, false);
    }
}

int main(void) {
    stdio_init_all();
    setup_adc();
    setup_dma();

    /* Do not start sampling until a host has opened the serial port. */
    while (!stdio_usb_connected()) sleep_ms(50);

    dma_channel_start(dma_chan[0]);
    adc_run(true);

    uint16_t seq = 0;
    int cur = 0;
    while (true) {
        dma_channel_wait_for_finish_blocking(dma_chan[cur]);
        /* The chain trigger has already started the other channel, so
           buf[cur] is stable while it is processed and sent. */

        /* Boxcar average: sum OVERSAMPLE raw samples into one output. */
        for (uint32_t i = 0; i < BLOCK_SAMPLES; i++) {
            uint32_t s = 0;
            for (uint32_t k = 0; k < OVERSAMPLE; k++) s += buf[cur][i * OVERSAMPLE + k];
            out[i] = (uint16_t)s;
        }

        frame_hdr_t h = { FRAME_MAGIC, seq++, BLOCK_SAMPLES };
        fwrite(&h, sizeof h, 1, stdout);
        fwrite(out, sizeof(uint16_t), BLOCK_SAMPLES, stdout);
        fflush(stdout);

        /* Re-arm this channel (without starting it) for its next turn. */
        dma_channel_set_write_addr(dma_chan[cur], buf[cur], false);
        dma_channel_set_trans_count(dma_chan[cur], RAW_SAMPLES, false);
        cur ^= 1;
    }
}
