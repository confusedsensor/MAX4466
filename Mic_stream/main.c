/*
 * MAX4466 -> Raspberry Pi Pico (RP2040) USB streamer.
 *
 * ADC0 (GP26) is sampled in free-running mode at SAMPLE_RATE_HZ and moved by
 * DMA into a ping-pong buffer pair with zero CPU involvement. Each completed
 * block is sent over USB CDC as a binary frame:
 *
 *   uint16 magic = 0xA55A | uint16 seq | uint16 n_samples | n * uint16 (12-bit)
 *   (little-endian)
 *
 * Wiring: MAX4466 VCC->3V3, GND->GND, OUT->GP26.
 */
#include <stdio.h>
#include <string.h>
#include "pico/stdlib.h"
#include "hardware/adc.h"
#include "hardware/dma.h"

#define MIC_GPIO        26
#define MIC_ADC_INPUT   0
#define OVERSAMPLE      8u
#define OUT_RATE_HZ     8000u                    /* streamed rate */
#define SAMPLE_RATE_HZ  (OUT_RATE_HZ * OVERSAMPLE) /* raw ADC rate: 64 kS/s */
#define BLOCK_SAMPLES   512u                     /* output samples per frame */
#define RAW_SAMPLES     (BLOCK_SAMPLES * OVERSAMPLE)
#define FRAME_MAGIC     0xA55Au

typedef struct __attribute__((packed)) {
    uint16_t magic;
    uint16_t seq;
    uint16_t n;
} frame_hdr_t;

static uint16_t buf[2][RAW_SAMPLES];
static uint16_t out[BLOCK_SAMPLES];
static int dma_chan[2];

static void setup_adc(void) {
    adc_init();
    adc_gpio_init(MIC_GPIO);
    adc_select_input(MIC_ADC_INPUT);
    adc_fifo_setup(true,   // write to FIFO
                   true,   // enable DREQ
                   1,      // DREQ threshold
                   false,  // no error bit
                   false); // keep full 12 bits
    adc_set_clkdiv(48000000.0f / SAMPLE_RATE_HZ - 1.0f);
}

static void setup_dma(void) {
    for (int i = 0; i < 2; i++) dma_chan[i] = dma_claim_unused_channel(true);
    for (int i = 0; i < 2; i++) {
        dma_channel_config c = dma_channel_get_default_config(dma_chan[i]);
        channel_config_set_transfer_data_size(&c, DMA_SIZE_16);
        channel_config_set_read_increment(&c, false);
        channel_config_set_write_increment(&c, true);
        channel_config_set_dreq(&c, DREQ_ADC);
        channel_config_set_chain_to(&c, dma_chan[i ^ 1]);  // ping-pong
        dma_channel_configure(dma_chan[i], &c, buf[i], &adc_hw->fifo,
                              RAW_SAMPLES, false);
    }
}

int main(void) {
    stdio_init_all();
    setup_adc();
    setup_dma();

    while (!stdio_usb_connected()) sleep_ms(50);

    dma_channel_start(dma_chan[0]);
    adc_run(true);

    uint16_t seq = 0;
    int cur = 0;
    while (true) {
        dma_channel_wait_for_finish_blocking(dma_chan[cur]);
        // Re-arm this channel for its next turn (the other one is now running).
        // Copy the header+data out before re-arming is unnecessary: the other
        // channel fills the other buffer while we send this one.
        frame_hdr_t h = { FRAME_MAGIC, seq++, BLOCK_SAMPLES };
        /* Boxcar average (low-pass + decimate) 8 raw samples -> 1 output.
           Output is the SUM of 8 12-bit samples (15-bit, 0..32760). */
        for (uint32_t i = 0; i < BLOCK_SAMPLES; i++) {
            uint32_t s = 0;
            for (uint32_t k = 0; k < OVERSAMPLE; k++) s += buf[cur][i * OVERSAMPLE + k];
            out[i] = (uint16_t)s;
        }
        fwrite(&h, sizeof h, 1, stdout);
        fwrite(out, sizeof(uint16_t), BLOCK_SAMPLES, stdout);
        fflush(stdout);
        dma_channel_set_write_addr(dma_chan[cur], buf[cur], false);
        dma_channel_set_trans_count(dma_chan[cur], RAW_SAMPLES, false);
        cur ^= 1;
    }
}
