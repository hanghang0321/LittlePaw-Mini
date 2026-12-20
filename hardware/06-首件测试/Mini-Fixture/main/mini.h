// LittlePaw Mini. This test has no network or persistent audio storage.
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"
#include "driver/i2c_master.h"
#include "driver/gpio.h"
#include "metrics.h"

enum { MINI_KEY = GPIO_NUM_0, MINI_PA = GPIO_NUM_4, MINI_LED = GPIO_NUM_38,
       MINI_SCL = GPIO_NUM_10, MINI_SDA = GPIO_NUM_11 };
esp_err_t mute_init(void);
void mute_now(void);
void sound_standby(void);
esp_err_t sound_init(i2c_master_bus_handle_t bus);
bool check_registers(void);
bool reference_check(void);
bool collect_live(levels_t *levels);
bool speaker_check(void);
