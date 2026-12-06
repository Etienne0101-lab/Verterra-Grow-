#pragma once
/* Verterra firmware configuration — per-variant pin/feature flags.
   Selected at build time via -DVERTERRA_VARIANT_HOME / _FARM / _PLANT.
   Pin map is for the ESP32 DevKitC reference layout; verify against your
   board before energising anything. See firmware/README.md wiring tables.
   NOTE: compile-checked by inspection only — hardware test pending. */

#define WIFI_SSID       "VerterraNet"   // set via secrets; never commit real creds
#define WIFI_PASSWORD   ""
#define MQTT_BROKER     "192.168.1.10"
#define MQTT_PORT       1883
#define MQTT_CLIENT_ID  "verterra-node-01"
#define MQTT_TOPIC_PUB  "verterra/zone-1/telemetry"
#define MQTT_TOPIC_SUB  "verterra/zone-1/commands"

#define WATCHDOG_TIMEOUT_S  30   // reboot if loop stalls
#define COMMS_LOSS_S        60   // no MQTT heartbeat -> safe state
#define TELEMETRY_INTERVAL_MS 5000

#if defined(VERTERRA_VARIANT_HOME)
  #define VARIANT_NAME "home"
  #define NUM_ZONES 1
  #define PIN_LIGHT_RELAY   25
  #define PIN_PUMP_RELAY    26
  #define PIN_FAN_PWM       27
  #define PIN_HEATER_RELAY  14
  #define PIN_EC_ADC        34
  #define PIN_PH_ADC        35
  #define PIN_WATER_LEVEL   32
  #define PIN_SHT31_SDA     21
  #define PIN_SHT31_SCL     22
  #define HAS_CO2_SENSOR 0
  #define HAS_ROBOT_BUS  0
#elif defined(VERTERRA_VARIANT_FARM)
  #define VARIANT_NAME "farm"
  #define NUM_ZONES 4
  #define PIN_LIGHT_RELAY   25
  #define PIN_PUMP_RELAY    26
  #define PIN_FAN_PWM       27
  #define PIN_HEATER_RELAY  14
  #define PIN_EC_ADC        34
  #define PIN_PH_ADC        35
  #define PIN_WATER_LEVEL   32
  #define PIN_SHT31_SDA     21
  #define PIN_SHT31_SCL     22
  #define HAS_CO2_SENSOR 1
  #define HAS_ROBOT_BUS  1
#else /* PLANT */
  #define VARIANT_NAME "plant"
  #define NUM_ZONES 12
  #define PIN_LIGHT_RELAY   25
  #define PIN_PUMP_RELAY    26
  #define PIN_FAN_PWM       27
  #define PIN_HEATER_RELAY  14
  #define PIN_EC_ADC        34
  #define PIN_PH_ADC        35
  #define PIN_WATER_LEVEL   32
  #define PIN_SHT31_SDA     21
  #define PIN_SHT31_SCL     22
  #define HAS_CO2_SENSOR 1
  #define HAS_ROBOT_BUS  1
#endif

/* Safety limits — must match backend verterra/safety.py Limits. */
#define LIMIT_MAX_TEMP_C      35.0f
#define LIMIT_MAX_EC          4.0f
#define LIMIT_MAX_WATER_PCT   95.0f
#define LIMIT_MAX_DOSE_ML     50.0f
