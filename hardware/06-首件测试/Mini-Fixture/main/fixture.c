// Espressif ESP32-S3-WROOM-1-N16R8, standalone Mini first-article test only.
#include "mini.h"
#include "mini_sensors.h"
#include "esp_sleep.h"
#include <stdio.h>
#include <inttypes.h>
#include "esp_timer.h"
#include "esp_flash.h"
#include "esp_psram.h"
#include "esp_heap_caps.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

static uint32_t ms(void) { return (uint32_t)(esp_timer_get_time()/1000); }
static void lamp(bool on) { (void)gpio_set_level(MINI_LED, on); }
static void delay(unsigned t) { vTaskDelay(pdMS_TO_TICKS(t)); }

static void stop_test(unsigned n, const char *reason)
{
    for (;;) {
        mute_now();
        printf("MINI STOP code=%u %s PA=OFF\n",n,reason);
        fflush(stdout);
        for (unsigned i=0; i<n; ++i) { lamp(true); delay(130); lamp(false); delay(180); }
        delay(1600);
    }
}

static low_timer_t low;
static mini_sample_t power_check(void)
{
    mini_sample_t s=mini_sensors_read();
    if (!s.valid) stop_test(8,"ADC1 calibration or read");
    if (low_for_six_seconds(&low,&s,ms())) {
        mute_now();
        mini_sensors_print(&s);
        puts("MINI low SYS. Sleeping until EN reset.");
        sound_standby();
        lamp(false);
        (void)esp_sleep_disable_wakeup_source(ESP_SLEEP_WAKEUP_ALL);
        esp_deep_sleep_start();
    }
    return s;
}

static bool internal_flash(void)
{
    uint32_t bytes=0, id=0;
    bool ok=esp_flash_get_physical_size(NULL,&bytes)==ESP_OK &&
            esp_flash_read_id(NULL,&id)==ESP_OK && bytes==16u*1024*1024 &&
            id!=0 && id!=0xffffffu;
    printf("FLASH bytes=%"PRIu32" jedec=%06"PRIx32" pass=%d\n",bytes,id,ok);
    return ok;
}

static bool ram_sample(void)
{
    if (!esp_psram_is_initialized() || esp_psram_get_size()!=8u*1024*1024) return false;
    const unsigned size=1024u*1024u;
    volatile uint32_t *mem=heap_caps_malloc(size,MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT);
    if (!mem) return false;
    bool ok=true;
    for (int pass=0; pass<2 && ok; ++pass) {
        uint32_t salt=pass ? 0x5ac3e619u : 0xa53c19e6u;
        for (unsigned i=0; i<size/sizeof(*mem); ++i) mem[i]=(0x9e3779b9u*i)^salt;
        for (unsigned i=0; i<size/sizeof(*mem); ++i) {
            if (mem[i]!=((0x9e3779b9u*i)^salt)) {ok=false; break;}
        }
        delay(1);
    }
    heap_caps_free((void *)mem);
    printf("PSRAM bytes=8388608 sample=%u passes=2 pass=%d\n",size,ok);
    return ok;
}

static void normal_test(void)
{
    lamp(false);
    if (!internal_flash()) stop_test(1,"flash ID/size");
    if (!ram_sample()) stop_test(2,"PSRAM capacity/sample");
    i2c_master_bus_handle_t bus=NULL;
    i2c_master_bus_config_t i2c={
        .i2c_port=I2C_NUM_0, .sda_io_num=MINI_SDA, .scl_io_num=MINI_SCL,
        .clk_source=I2C_CLK_SRC_DEFAULT, .glitch_ignore_cnt=7
    };
    if (i2c_new_master_bus(&i2c,&bus)!=ESP_OK) stop_test(3,"I2C bus");
    bool has_dac=i2c_master_probe(bus,0x18,100)==ESP_OK;
    bool has_adc=i2c_master_probe(bus,0x40,100)==ESP_OK;
    printf("I2C addr18=%d addr40=%d\n",has_dac,has_adc);
    if (!has_dac) stop_test(3,"ES8311 0x18");
    if (!has_adc) stop_test(4,"ES7210 0x40");
    if (sound_init(bus)!=ESP_OK || !check_registers()) stop_test(5,"I2S or codec register");
    if (!reference_check()) stop_test(6,"PA-off MIC3 tone");
}

void app_main(void)
{
    esp_err_t safe=mute_init();
    gpio_config_t gp={.pin_bit_mask=1ULL<<MINI_LED, .mode=GPIO_MODE_OUTPUT};
    if (gpio_config(&gp)!=ESP_OK) stop_test(7,"LED GPIO");
    if (safe!=ESP_OK) stop_test(7,"PA guard");
    gp=(gpio_config_t){.pin_bit_mask=1ULL<<MINI_KEY, .mode=GPIO_MODE_INPUT,
                       .pull_up_en=GPIO_PULLUP_ENABLE};
    if (gpio_config(&gp)!=ESP_OK) stop_test(7,"BOOT GPIO");
    printf("MINI-1.0: PA OFF. Keep speaker away from ears. Release BOOT and keep quiet.\n");
    lamp(true); delay(700); lamp(false);
    if (mini_sensors_init()!=ESP_OK) stop_test(8,"ADC1 unavailable");
    mini_sample_t power=power_check();
    mini_sensors_print(&power);
    while (under_voltage(&power)) { delay(200); power=power_check(); }
    normal_test();
    levels_t quiet={0};
    if (!collect_live(&quiet)) stop_test(5,"sample stream");
    // The unit must see a released key after boot. A stuck-low key cannot play sound.
    key_timing_t button={.phase=ARM_RELEASE, .t=ms()};
    bool mics[2]={false,false};
    bool tested=false, acoustic=false;
    uint32_t report=ms()-5000u;
    for (;;) {
        levels_t v={0};
        if (!collect_live(&v)) stop_test(5,"I2S transfer");
        if (gpio_get_level(MINI_PA)) stop_test(7,"PA must be low");
        for (int ch=0; ch<2; ++ch) {
            if (mic_event(&v,&quiet,ch)) mics[ch]=true;
            if (v.rms[ch]<quiet.rms[ch]) quiet.rms[ch]=v.rms[ch];
        }
        uint32_t now=ms();
        power=power_check();
        bool ok=mics[0] && mics[1] && acoustic;
        if (ok) lamp(true);
        else if (tested && !acoustic) lamp((now%600)<300);
        else if (mics[0] && mics[1]) lamp((now%1800)<200 || ((now%1800)>=400 && (now%1800)<600));
        else lamp((now%1000)<200);
        if ((now-report)>=1500u) {
            printf("MINI FLASH=16M PSRAM=8M SAMPLE=1M DAC18=1 ADC40=1 REF=1 "
                   "MIC1=%.1f/%d MIC2=%.1f/%d dBFS peak=%u,%u SPK=%s PA=OFF DONE=%d\n",
                   rms_db(v.rms[0]),mics[0],rms_db(v.rms[1]),mics[1],
                   (unsigned)v.peak[0],(unsigned)v.peak[1],
                   !tested ? "pending" : acoustic ? "tone-detected" : "retry",ok);
            mini_sensors_print(&power);
            report=now;
        }
        if (requested(&button,gpio_get_level(MINI_KEY)==0,now)) {
            if (power.sys_mv<3300 || power.stat<2) {
                puts("MINI no tone: check SYS and charge status.");
                mini_sensors_print(&power);
                continue;
            }
            lamp(false);
            puts("BOOT release confirmed. Keep quiet and away from speaker.");
            // Re-read codecs and measure PA-off leakage before every audible trial.
            if (!reference_check()) stop_test(6,"repeat MIC3 tone");
            power=power_check();
            tested=true;
            acoustic=power.sys_mv>=3300 && power.stat>=2 && speaker_check();
            mute_now();
            if (!check_registers() || gpio_get_level(MINI_PA)) stop_test(7,"post-tone guard");
            // Ignore residual sound from this unit when testing external microphone events.
            for (int j=0; j<5; ++j) if (!collect_live(&v)) stop_test(5,"post-tone I2S");
            button=(key_timing_t){.phase=ARM_RELEASE,.t=ms()};
            report=ms()-5000u;
        }
    }
}
