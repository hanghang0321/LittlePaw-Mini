// LittlePaw Mini production check. 16 kHz full duplex, no files or microphone stream.
#include "mini.h"
#include <stdio.h>
#include <stdatomic.h>
#include "esp_check.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "esp_codec_dev_defaults.h"
#include "driver/i2s_std.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static const char *TAG = "mini-audio";
static const audio_codec_if_t *adc, *dac;
static i2s_chan_handle_t tx, rx;
static esp_timer_handle_t cutoff;
static atomic_bool timed_out;
static levels_t muted;
static bool pilot_verified;
static uint32_t in[BLOCK][2], out[BLOCK][2];

void mute_now(void)
{
    (void)gpio_set_level(MINI_PA, 0);
}

static void time_limit(void *arg)
{
    (void)arg;
    mute_now();
    atomic_store(&timed_out, true);
}

esp_err_t mute_init(void)
{
    ESP_RETURN_ON_ERROR(gpio_set_level(MINI_PA, 0), TAG, "PA latch");
    const gpio_config_t cfg = {
        .pin_bit_mask = 1ULL << MINI_PA, .mode = GPIO_MODE_INPUT_OUTPUT,
        .pull_down_en = GPIO_PULLDOWN_ENABLE
    };
    ESP_RETURN_ON_ERROR(gpio_config(&cfg), TAG, "PA pin");
    ESP_RETURN_ON_FALSE(gpio_get_level(MINI_PA) == 0, ESP_FAIL, TAG, "PA stuck high");
    ESP_RETURN_ON_ERROR(esp_register_shutdown_handler(mute_now), TAG, "mute on restart");
    const esp_timer_create_args_t c = {.callback = time_limit, .name = "pa-limit"};
    return esp_timer_create(&c, &cutoff);
}

esp_err_t sound_init(i2c_master_bus_handle_t bus)
{
    mute_now();
    i2s_chan_config_t chan = I2S_CHANNEL_DEFAULT_CONFIG(I2S_NUM_1, I2S_ROLE_MASTER);
    chan.dma_desc_num = 4;
    chan.dma_frame_num = BLOCK;
    chan.auto_clear = true;
    ESP_RETURN_ON_ERROR(i2s_new_channel(&chan, &tx, &rx), TAG, "new I2S");
    const i2s_std_config_t busfmt = {
        .clk_cfg = I2S_STD_CLK_DEFAULT_CONFIG(HZ),
        .slot_cfg = I2S_STD_PHILIPS_SLOT_DEFAULT_CONFIG(I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_STEREO),
        .gpio_cfg = {.mclk=GPIO_NUM_12, .bclk=GPIO_NUM_13, .ws=GPIO_NUM_14,
                     .din=GPIO_NUM_15, .dout=GPIO_NUM_16}
    };
    ESP_RETURN_ON_ERROR(i2s_channel_init_std_mode(tx, &busfmt), TAG, "I2S TX");
    ESP_RETURN_ON_ERROR(i2s_channel_init_std_mode(rx, &busfmt), TAG, "I2S RX");
    ESP_RETURN_ON_ERROR(i2s_channel_enable(tx), TAG, "start TX");
    ESP_RETURN_ON_ERROR(i2s_channel_enable(rx), TAG, "start RX");

    // esp_codec_dev takes the shifted bus address. The separate bus probe is 7-bit.
    audio_codec_i2c_cfg_t control = {.bus_handle=bus, .addr=ES7210_CODEC_DEFAULT_ADDR};
    es7210_codec_cfg_t ac = {.ctrl_if=audio_codec_new_i2c_ctrl(&control),
                             .mic_selected=ES7210_SEL_MIC1 | ES7210_SEL_MIC2 | ES7210_SEL_MIC3};
    ESP_RETURN_ON_FALSE(ac.ctrl_if, ESP_ERR_NO_MEM, TAG, "ADC control");
    adc=es7210_codec_new(&ac);
    ESP_RETURN_ON_FALSE(adc, ESP_FAIL, TAG, "ADC open");
    esp_codec_dev_sample_info_t fmt = {.sample_rate=HZ, .channel=4, .bits_per_sample=16};
    ESP_RETURN_ON_ERROR(adc->set_fs(adc, &fmt), TAG, "TDM");
    ESP_RETURN_ON_ERROR(adc->enable(adc, true), TAG, "ADC enable");
    ESP_RETURN_ON_ERROR(adc->set_mic_channel_gain(adc, ES7210_SEL_MIC1 | ES7210_SEL_MIC2, 21),
                        TAG, "MIC1+MIC2 gain");
    ESP_RETURN_ON_ERROR(adc->set_mic_channel_gain(adc, ES7210_SEL_MIC3, 24), TAG, "MIC3 gain");

    control.addr=ES8311_CODEC_DEFAULT_ADDR;
    es8311_codec_cfg_t dc = {.ctrl_if=audio_codec_new_i2c_ctrl(&control),
                             .codec_mode=ESP_CODEC_DEV_WORK_MODE_DAC, .pa_pin=-1,
                             .use_mclk=true, .no_dac_ref=true,
                             // Unity software trim. Read back DAC attenuation before any tone.
                             .hw_gain={.pa_voltage=3.3f, .codec_dac_voltage=3.3f}};
    ESP_RETURN_ON_FALSE(dc.ctrl_if, ESP_ERR_NO_MEM, TAG, "DAC control");
    dac=es8311_codec_new(&dc);
    ESP_RETURN_ON_FALSE(dac, ESP_FAIL, TAG, "DAC open");
    fmt.channel=2;
    fmt.bits_per_sample=32;
    ESP_RETURN_ON_ERROR(dac->set_fs(dac, &fmt), TAG, "DAC format");
    ESP_RETURN_ON_ERROR(dac->enable(dac, true), TAG, "DAC enable");
    ESP_RETURN_ON_ERROR(dac->set_reg(dac, 0x09, 0x10), TAG, "32-bit Philips");
    ESP_RETURN_ON_ERROR(dac->set_vol(dac, -15.0f), TAG, "DAC attenuation");
    vTaskDelay(pdMS_TO_TICKS(180));
    return ESP_OK;
}

void sound_standby(void)
{
    mute_now();
    if (dac) (void)dac->enable(dac,false);
    if (adc) (void)adc->enable(adc,false);
    if (rx) (void)i2s_channel_disable(rx);
    if (tx) (void)i2s_channel_disable(tx);
}

static bool reg_ok(const audio_codec_if_t *dev, int reg, int mask, int wanted)
{
    int value=0;
    return dev && dev->get_reg && dev->get_reg(dev, reg, &value)==0 && (value & mask)==wanted;
}

bool check_registers(void)
{
    // Register 0x32 spans -95.5..+32 dB in 0.5 dB steps. 0xA1 is -15 dB.
    return reg_ok(dac, 0x32, 255, 0xa1) && reg_ok(dac, 0x09, 255, 0x10) &&
           reg_ok(adc, 0x11, 0xe3, 0x60) && reg_ok(adc, 0x12, 3, 2) &&
           reg_ok(adc, 0x43, 15, 7) && reg_ok(adc, 0x44, 15, 7) && reg_ok(adc, 0x45, 15, 8);
}

static bool exchange(int scale, meter_t *m)
{
    if (scale < 0 || scale > 8) return false;
    for (int i=0; i<BLOCK; ++i) {
        int sample = (tone[i & 15] * scale) / 8;
        out[i][0] = out[i][1] = (uint32_t)(uint16_t)sample << 16;
    }
    size_t sent=0, got=0;
    if (i2s_channel_write(tx, out, sizeof(out), &sent, 100)!=ESP_OK || sent!=sizeof(out)) return false;
    if (i2s_channel_read(rx, in, sizeof(in), &got, 100)!=ESP_OK || got!=sizeof(in)) return false;
    if (m) {
        for (int i=0; i<BLOCK; ++i) accumulate(m, in[i][0], in[i][1]);
    }
    return true;
}

bool collect_live(levels_t *levels)
{
    meter_t m={0};
    for (int b=0; b<20; ++b) if (!exchange(0, &m)) return false;
    *levels=measure(&m);
    return true;
}

static bool silence(int blocks)
{
    for (int b=0; b<blocks; ++b) if (!exchange(0, NULL)) return false;
    return true;
}

static bool burst(levels_t *v)
{
    // 320 ms total tone. 40 ms fade at each end. Ignore the DMA queue and both ramps in detection.
    meter_t m={0};
    for (int b=0; b<64; ++b) {
        int scale = b<8 ? b+1 : b>=56 ? 63-b : 8;
        if (!exchange(scale, b>=20 && b<54 ? &m : NULL)) return false;
    }
    if (!silence(12)) return false;
    *v=measure(&m);
    return true;
}

bool reference_check(void)
{
    mute_now();
    pilot_verified=false;
    levels_t idle={0};
    if (gpio_get_level(MINI_PA) || !check_registers() || !silence(16) ||
        !collect_live(&idle) || !burst(&muted)) return false;
    pilot_verified=ref_valid(&muted,&idle) && gpio_get_level(MINI_PA)==0;
    printf("MIC3 1kHz off=%.1f pilot=%.1f MIC1=%.1f MIC2=%.1f dBFS ref=%d\n",
           amplitude_db(idle.tone[2]), amplitude_db(muted.tone[2]),
           amplitude_db(muted.tone[0]), amplitude_db(muted.tone[1]), pilot_verified);
    return pilot_verified;
}

bool speaker_check(void)
{
    mute_now();
    if (!pilot_verified || !check_registers() || gpio_get_level(MINI_PA) ||
        !gpio_get_level(MINI_KEY) || !silence(8)) return false;
    atomic_store(&timed_out,false);
    if (esp_timer_start_once(cutoff, 750000)!=ESP_OK) return false;
    levels_t heard={0};
    bool ok = gpio_set_level(MINI_PA, 1)==ESP_OK && silence(8) &&
              gpio_get_level(MINI_PA) && burst(&heard);
    mute_now();
    esp_err_t stopped=esp_timer_stop(cutoff);
    bool hardware_ok = ok && stopped==ESP_OK && !atomic_load(&timed_out) && gpio_get_level(MINI_PA)==0;
    bool pass=hardware_ok && acoustic_valid(&heard,&muted);
    printf("SPK 1kHz MIC1=%.1f MIC2=%.1f REF=%.1f dBFS PAguard=%d pass=%d\n",
           amplitude_db(heard.tone[0]), amplitude_db(heard.tone[1]),
           amplitude_db(heard.tone[2]),hardware_ok,pass);
    return pass;
}
