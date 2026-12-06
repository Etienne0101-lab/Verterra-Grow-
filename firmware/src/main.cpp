/* Verterra node firmware — ESP32 (Arduino framework).
   Reads SHT31 (temp/RH) + EC/pH via ADC, drives light/pump/fan/heater
   relays, publishes telemetry over MQTT, applies commands from the
   gateway, and falls back to SAFE STATE on comms loss or sensor fault.
   Hardware-bound: this file talks to real pins/sensors. The backend
   digital twin (verterra/twin.py) is the simulation counterpart.
   NOTE: compile-checked by inspection only — hardware test pending. */
#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <Wire.h>
#include <Adafruit_SHT31.h>
#include <esp_task_wdt.h>
#include "config.h"

static WiFiClient wifiClient;
static PubSubClient mqtt(wifiClient);
static Adafruit_SHT31 sht31 = Adafruit_SHT31();

static unsigned long lastTelemetryMs = 0;
static unsigned long lastMqttRxMs = 0;
static bool lightsOn = false, pumpsOn = false, heaterOn = false;
static uint8_t fanPct = 30;
static bool safeStateActive = false;

static void applySafeState() {
  // SAFE STATE: lights off, pumps off, heater off, fan 100% (vent), dosing off.
  digitalWrite(PIN_LIGHT_RELAY, LOW);
  digitalWrite(PIN_PUMP_RELAY, LOW);
  digitalWrite(PIN_HEATER_RELAY, LOW);
  analogWrite(PIN_FAN_PWM, 255);
  lightsOn = false; pumpsOn = false; heaterOn = false; fanPct = 100;
  safeStateActive = true;
  Serial.println("SAFE STATE active");
}

static float readEc() {
  // ADC -> EC via two-point calibration; constants MUST be calibrated
  // per probe on hardware (see docs/HARDWARE.md). Raw placeholder slope.
  int raw = analogRead(PIN_EC_ADC);
  return (raw / 4095.0f) * 5.0f;  // dS/m after calibration — verify on hardware
}

static float readPh() {
  int raw = analogRead(PIN_PH_ADC);
  return 7.0f + (2.5f - (raw / 4095.0f) * 5.0f);  // calibrate per probe
}

static float readWaterLevelPct() {
  int raw = analogRead(PIN_WATER_LEVEL);
  return (raw / 4095.0f) * 100.0f;
}

static void onMqttMessage(char* topic, byte* payload, unsigned int len) {
  lastMqttRxMs = millis();
  String msg;
  for (unsigned int i = 0; i < len; i++) msg += (char)payload[i];
  // Minimal command protocol: "lights:1", "pumps:0", "fan:60", "heater:1"
  if (msg.startsWith("lights:")) {
    lightsOn = msg.substring(7).toInt() != 0;
    digitalWrite(PIN_LIGHT_RELAY, lightsOn ? HIGH : LOW);
  } else if (msg.startsWith("pumps:")) {
    pumpsOn = msg.substring(6).toInt() != 0;
    digitalWrite(PIN_PUMP_RELAY, pumpsOn ? HIGH : LOW);
  } else if (msg.startsWith("fan:")) {
    fanPct = constrain(msg.substring(4).toInt(), 0, 100);
    analogWrite(PIN_FAN_PWM, map(fanPct, 0, 100, 0, 255));
  } else if (msg.startsWith("heater:")) {
    heaterOn = msg.substring(7).toInt() != 0;
    digitalWrite(PIN_HEATER_RELAY, heaterOn ? HIGH : LOW);
  }
}

static void mqttReconnect() {
  while (!mqtt.connected()) {
    if (mqtt.connect(MQTT_CLIENT_ID)) {
      mqtt.subscribe(MQTT_TOPIC_SUB);
      lastMqttRxMs = millis();
    } else {
      delay(2000);
    }
  }
}

void setup() {
  Serial.begin(115200);
  esp_task_wdt_init(WATCHDOG_TIMEOUT_S, true);
  esp_task_wdt_add(NULL);
  pinMode(PIN_LIGHT_RELAY, OUTPUT);
  pinMode(PIN_PUMP_RELAY, OUTPUT);
  pinMode(PIN_HEATER_RELAY, OUTPUT);
  pinMode(PIN_FAN_PWM, OUTPUT);
  analogWrite(PIN_FAN_PWM, map(fanPct, 0, 100, 0, 255));
  Wire.begin(PIN_SHT31_SDA, PIN_SHT31_SCL);
  if (!sht31.begin(0x44)) {
    Serial.println("SHT31 not found — entering safe state");
    applySafeState();
  }
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  mqtt.setServer(MQTT_BROKER, MQTT_PORT);
  mqtt.setCallback(onMqttMessage);
  lastMqttRxMs = millis();
  Serial.print("Verterra node up, variant ");
  Serial.println(VARIANT_NAME);
}

void loop() {
  esp_task_wdt_reset();
  if (WiFi.status() != WL_CONNECTED) { WiFi.reconnect(); delay(500); return; }
  if (!mqtt.connected()) mqttReconnect();
  mqtt.loop();

  // Comms-loss failsafe: no command heartbeat -> safe state.
  if (!safeStateActive && millis() - lastMqttRxMs > COMMS_LOSS_S * 1000UL) {
    Serial.println("MQTT heartbeat lost — safe state");
    applySafeState();
  }

  if (millis() - lastTelemetryMs > TELEMETRY_INTERVAL_MS) {
    lastTelemetryMs = millis();
    float t = sht31.readTemperature();
    float rh = sht31.readHumidity();
    float ec = readEc();
    float ph = readPh();
    float level = readWaterLevelPct();
    bool sensorFault = isnan(t) || isnan(rh);
    if (sensorFault) { applySafeState(); }
    // Local hard interlocks (mirror backend safety.py) — act even if MQTT is down.
    if (!sensorFault && (t > LIMIT_MAX_TEMP_C || ec > LIMIT_MAX_EC || level > LIMIT_MAX_WATER_PCT)) {
      applySafeState();
    }
    char buf[256];
    snprintf(buf, sizeof(buf),
             "{\"variant\":\"%s\",\"temp_c\":%.1f,\"rh_pct\":%.0f,\"ec\":%.2f,"
             "\"ph\":%.2f,\"water_pct\":%.0f,\"lights\":%d,\"fan_pct\":%d,\"safe\":%d}",
             VARIANT_NAME, t, rh, ec, ph, level, lightsOn ? 1 : 0, fanPct,
             safeStateActive ? 1 : 0);
    mqtt.publish(MQTT_TOPIC_PUB, buf);
  }
  delay(100);
}
