// ============================================================
//  Soil Sensor Monitor — ESP32 Firmware
//  Board: ESP32 Dev Module (ESP32 BSP 2.0.14)
//  IDE:   Arduino IDE 2.x
//
//  Dependencies (install via Library Manager):
//    - DHT sensor library by Adafruit
//    - ArduinoJson by Benoit Blanchon (v6.x)
//
//  Set SIMULATE_SENSORS 1 to run without hardware.
//  Set SIMULATE_SENSORS 0 when real sensors are connected.
// ============================================================

#include <ArduinoJson.h>
#include <DHT.h>
#include <HTTPClient.h>
#include <WiFi.h>

// ── Simulation toggle ────────────────────────────────────────
#define SIMULATE_SENSORS 1 // 1 = fake data, 0 = real hardware

// ── Wi-Fi credentials ────────────────────────────────────────
const char *WIFI_SSID = "YOUR_SSID";
const char *WIFI_PASSWORD = "YOUR_PASSWORD";

// ── Backend server ───────────────────────────────────────────
const char *SERVER_HOST = "http://192.168.1.100:8000";
const char *ENDPOINT_SESSIONS = "/api/sessions";
const char *ENDPOINT_READINGS = "/api/readings";

// ── Hardware pins ────────────────────────────────────────────
#define DHT_PIN 4 // GPIO4 — DHT22 data line
#define DHT_TYPE DHT22
#define CONDUCTIVITY_PIN 34 // GPIO34 — analog input (ADC1)
#define STATUS_LED_PIN 2    // GPIO2 — built-in LED

// ── Sampling configuration ───────────────────────────────────
#define SAMPLE_RATE_HZ 10                          // raw samples per second
#define SAMPLE_INTERVAL_MS (1000 / SAMPLE_RATE_HZ) // 100 ms
#define FILTER_WINDOW 10      // samples per averaged output
#define SEND_INTERVAL_MS 1000 // transmit every 1 s

// ── Exponential backoff ──────────────────────────────────────
#define BACKOFF_INITIAL_MS 1000
#define BACKOFF_MAX_MS 30000

// ── ADC range → engineering units ───────────────────────────
// Adjust COND_MAX_MS_CM to match your sensor's calibration.
#define ADC_BITS 12
#define ADC_MAX ((1 << ADC_BITS) - 1) // 4095
#define COND_MAX_MS_CM 5.0f           // full-scale conductivity (mS/cm)

// ── Objects ──────────────────────────────────────────────────
#if SIMULATE_SENSORS == 0
DHT dht(DHT_PIN, DHT_TYPE);
#endif

// ── Moving-average filter state ──────────────────────────────
struct MovingAvg {
  float buf[FILTER_WINDOW];
  uint8_t idx = 0;
  uint8_t count = 0;

  void push(float v) {
    buf[idx] = v;
    idx = (idx + 1) % FILTER_WINDOW;
    if (count < FILTER_WINDOW)
      count++;
  }

  float value() const {
    if (count == 0)
      return 0.0f;
    float sum = 0.0f;
    for (uint8_t i = 0; i < count; i++)
      sum += buf[i];
    return sum / count;
  }

  bool ready() const { return count == FILTER_WINDOW; }
};

MovingAvg avgConductivity;
MovingAvg avgTemperature;
MovingAvg avgHumidity;

// ── Session & timing state ───────────────────────────────────
String sessionId = "";
bool sessionActive = false;
unsigned long lastSampleTime = 0;
unsigned long lastSendTime = 0;
unsigned long backoffMs = BACKOFF_INITIAL_MS;
bool ledState = false;

// ── LED helpers ──────────────────────────────────────────────
void ledSolid(bool on) { digitalWrite(STATUS_LED_PIN, on ? HIGH : LOW); }

// Rapid blink for active TX — call repeatedly from loop
void ledBlink(unsigned long intervalMs = 80) {
  static unsigned long t = 0;
  if (millis() - t >= intervalMs) {
    ledState = !ledState;
    digitalWrite(STATUS_LED_PIN, ledState);
    t = millis();
  }
}

// ── Serial log helper ─────────────────────────────────────────
void log(const char *tag, const String &msg) {
  Serial.printf("[%8lu][%s] %s\n", millis(), tag, msg.c_str());
}

// ── Wi-Fi ─────────────────────────────────────────────────────
void connectWiFi() {
  log("WIFI", "Connecting to " + String(WIFI_SSID));
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println();
  log("WIFI", "Connected — IP: " + WiFi.localIP().toString());
  ledSolid(true); // solid = connected
}

// ── Sensor reading (real or simulated) ───────────────────────
struct RawReading {
  float conductivity; // mS/cm
  float temperature;  // °C
  float humidity;     // %RH
  bool valid;
};

RawReading readSensors() {
  RawReading r;

#if SIMULATE_SENSORS
  // ── Simulated data: slow sine waves + small noise ──────────
  float t = millis() / 1000.0f;
  r.conductivity =
      2.0f + 1.0f * sinf(t * 0.3f) + ((float)random(-50, 50) / 1000.0f);
  r.temperature =
      28.0f + 3.0f * sinf(t * 0.1f) + ((float)random(-20, 20) / 100.0f);
  r.humidity =
      65.0f + 10.0f * sinf(t * 0.15f) + ((float)random(-50, 50) / 100.0f);
  r.valid = true;

#else
  // ── Real hardware ─────────────────────────────────────────
  // Conductivity: read ADC, convert to mS/cm
  int adcRaw = analogRead(CONDUCTIVITY_PIN);
  r.conductivity = ((float)adcRaw / ADC_MAX) * COND_MAX_MS_CM;

  // DHT22: temperature + humidity
  float h = dht.readHumidity();
  float c = dht.readTemperature(); // Celsius

  if (isnan(h) || isnan(c)) {
    log("SENSOR", "DHT22 read failed");
    r.valid = false;
    return r;
  }

  r.temperature = c;
  r.humidity = h;
  r.valid = true;
#endif

  return r;
}

// ── HTTP helpers ──────────────────────────────────────────────

// POST with JSON body; returns HTTP response code (-1 on failure)
int httpPost(const String &endpoint, const String &body, String &responseBody) {
  if (WiFi.status() != WL_CONNECTED) {
    log("HTTP", "Not connected — skipping POST");
    return -1;
  }

  HTTPClient http;
  String url = String(SERVER_HOST) + endpoint;
  http.begin(url);
  http.addHeader("Content-Type", "application/json");
  http.setTimeout(5000);

  int code = http.POST(body);
  if (code > 0) {
    responseBody = http.getString();
  } else {
    log("HTTP", "POST error: " + String(http.errorToString(code)));
  }
  http.end();
  return code;
}

// Manage backoff state and decide whether to retry
bool shouldRetry(int httpCode) { return (httpCode == 503 || httpCode < 0); }

void resetBackoff() { backoffMs = BACKOFF_INITIAL_MS; }

void applyBackoff() {
  log("HTTP", "Backing off for " + String(backoffMs) + " ms");
  delay(backoffMs);
  backoffMs = min(backoffMs * 2, (unsigned long)BACKOFF_MAX_MS);
}

// ── Session management ────────────────────────────────────────
bool startSession() {
  StaticJsonDocument<128> reqDoc;
  reqDoc["device_id"] = "esp32-001";
  String body;
  serializeJson(reqDoc, body);

  String response;
  int code = httpPost(ENDPOINT_SESSIONS, body, response);

  if (code == 200 || code == 201) {
    StaticJsonDocument<128> resDoc;
    DeserializationError err = deserializeJson(resDoc, response);
    if (!err && resDoc.containsKey("session_id")) {
      sessionId = resDoc["session_id"].as<String>();
      log("SESSION", "Started: " + sessionId);
      resetBackoff();
      return true;
    }
    log("SESSION", "Bad response body: " + response);
  } else if (shouldRetry(code)) {
    applyBackoff();
  }
  return false;
}

// ── Send one averaged reading ─────────────────────────────────
void sendReading(float cond, float temp, float hum) {
  StaticJsonDocument<256> doc;
  doc["session_id"] = sessionId;
  doc["timestamp"] =
      (unsigned long long)millis(); // relative ms; server may use its own clock
  doc["conductivity"] = serialized(String(cond, 3));
  doc["temperature"] = serialized(String(temp, 2));
  doc["humidity"] = serialized(String(hum, 2));

  String body;
  serializeJson(doc, body);

  log("TX", body);

  String response;
  int code = httpPost(ENDPOINT_READINGS, body, response);

  if (code == 200 || code == 201) {
    resetBackoff();
    ledBlink(); // rapid blink = transmitting
  } else if (shouldRetry(code)) {
    log("TX", "Retrying after backoff");
    applyBackoff();
    // Re-attempt once after backoff
    code = httpPost(ENDPOINT_READINGS, body, response);
    if (code == 200 || code == 201) {
      resetBackoff();
    } else {
      log("TX", "Retry failed (code=" + String(code) + ")");
    }
  } else {
    log("TX", "Non-retryable error: " + String(code));
  }
}

// ═══════════════════════════════════════════════════════════════
//  SETUP
// ═══════════════════════════════════════════════════════════════
void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\n\n=== Soil Sensor Monitor — ESP32 Firmware ===");

  pinMode(STATUS_LED_PIN, OUTPUT);
  ledSolid(false);

#if SIMULATE_SENSORS == 0
  dht.begin();
  analogReadResolution(ADC_BITS);
  analogSetAttenuation(ADC_11db); // 0–3.3 V range
#endif

  connectWiFi();

  // Attempt to start a session; retry indefinitely if server is unreachable
  log("MAIN", "Requesting session from server...");
  while (!startSession()) {
    log("MAIN", "Session start failed, retrying...");
    connectWiFi(); // reconnect Wi-Fi if dropped
  }
  sessionActive = true;
  log("MAIN", "Ready — entering main loop");
}

// ═══════════════════════════════════════════════════════════════
//  LOOP
// ═══════════════════════════════════════════════════════════════
void loop() {
  unsigned long now = millis();

  // ── 1. Reconnect Wi-Fi if dropped ───────────────────────────
  if (WiFi.status() != WL_CONNECTED) {
    ledSolid(false);
    log("WIFI", "Connection lost — reconnecting");
    connectWiFi();
    return;
  }

  // ── 2. Sample sensors at 10 Hz ──────────────────────────────
  if (now - lastSampleTime >= SAMPLE_INTERVAL_MS) {
    lastSampleTime = now;

    RawReading raw = readSensors();
    if (raw.valid) {
      avgConductivity.push(raw.conductivity);
      avgTemperature.push(raw.temperature);
      avgHumidity.push(raw.humidity);
    }
  }

  // ── 3. Transmit averaged reading at 1 Hz ────────────────────
  //    Wait until the filter window is full (first 1 s)
  if (now - lastSendTime >= SEND_INTERVAL_MS) {
    lastSendTime = now;

    if (avgConductivity.ready()) {
      float cond = avgConductivity.value();
      float temp = avgTemperature.value();
      float hum = avgHumidity.value();

      log("AVG", "cond=" + String(cond, 3) + " temp=" + String(temp, 2) +
                     " hum=" + String(hum, 2));

      sendReading(cond, temp, hum);
    } else {
      log("MAIN", "Filling filter window...");
    }
  }

  // ── 4. LED steady glow when idle and connected ───────────────
  //    (ledBlink inside sendReading overrides this during TX)
  if (WiFi.status() == WL_CONNECTED && sessionActive) {
    ledSolid(true);
  }
}