idf_component_register(SRCS "fixture.c" "sound.c" "mini_sensors.c"
                       INCLUDE_DIRS "."
                       PRIV_REQUIRES esp_driver_gpio esp_driver_i2s esp_driver_i2c esp_psram
                                     spi_flash esp_system esp_timer esp_adc)
