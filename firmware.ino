// ============================================================
//  Pharmaceutical Syrup Sensor — ESP32 Firmware
//  With Command Control for Training/Test Modes
//
//  Board: ESP32 Dev Module (ESP32 BSP 2.0.14)
//  IDE:   Arduino IDE 2.x
//
//  Dependencies (install via Library Manager):
//    - DHT sensor library by Adafruit
//    - ArduinoJson by Benoit Blanchon (v6.x)
//
//  Hardware:
//    - Keyestudio TDS Meter V1.0 (conductivity sensor)
//    - DHT22 (temperature & humidity)
//    - ESP32 Dev Module
//
//  Set SIMULATE_SENSORS 1 to run without hardware.
//  Set SIMULATE_SENSORS 0 when real sensors are connected.
// ============================================================

#include <ArduinoJson.h>
#include <DHT.h>
#include <HTTPClient.h>
#include <WiFi.h>

// ── Simulation toggle ────────────────────────────────────────
#define SIMULATE_SENSORS 0  // 1 = fake data, 0 = real hardware

// ── Wi-Fi credentials ──────────────────────────────────────────
const char *WIFI_SSID = "Krishna's A16";
const char *WIFI_PASSWORD = "Anme1907";

// ── Backend server ─────────────────────────────────────────────
const char *SERVER_HOST = "http://10.29.95.139:8000";
const char *ENDPOINT_SESSIONS = "/api/sessions";
const char *ENDPOINT_READINGS = "/api/readings";
const char *ENDPOINT_CONTROL = "/api/control/status";
const char *ENDPOINT_READY = "/api/esp/ready";  // NEW: boot ready signal
const char *ENDPOINT_COMPLETE = "/api/esp/complete";  // Collection complete signal

// ── Hardware pins ──────────────────────────────────────────────
#define DHT_PIN 4           // GPIO4 — DHT22 data line
#define DHT_TYPE DHT22
#define CONDUCTIVITY_PIN 34 // GPIO34 — analog input (ADC1)
#define STATUS_LED_PIN 2    // GPIO2 — built-in LED

// ── Sampling configuration ────────────────────────────────────
#define SAMPLE_RATE_HZ 10                          // raw samples per second
#define SAMPLE_INTERVAL_MS (1000 / SAMPLE_RATE_HZ) // 100 ms
#define FILTER_WINDOW 10      // samples per averaged output
#define SEND_INTERVAL_MS 1000  // transmit every 1 s

// ── Buffer configuration for controlled collection ───────────
#define MAX_BUFFER_SIZE 60   // Store up to 60 readings

// ── Exponential backoff ───────────────────────────────────────
#define BACKOFF_INITIAL_MS 1000
#define BACKOFF_MAX_MS 30000

// ── ADC range → engineering units ────────────────────────────
#define ADC_BITS 12
#define ADC_MAX ((1 << ADC_BITS) - 1) // 4095
#define COND_MAX_MS_CM 5.0f           // full-scale conductivity (mS/cm)

// ── State Machine ─────────────────────────────────────────────
enum ControlMode {
  MODE_IDLE = 0,
  MODE_COLLECTING = 1,
  MODE_TRAINING = 2,
  MODE_TESTING = 3
};

enum CommandType {
  CMD_NONE = 0,
  CMD_START_TRAINING = 1,
  CMD_START_TESTING = 2,
  CMD_STOP = 3
};

// ── Global State ─────────────────────────────────────────────
ControlMode currentMode = MODE_IDLE;
CommandType pendingCommand = CMD_NONE;
String currentLabel = "";
int targetDuration = 60;      // seconds
int collectStartTime = 0;

// ── Reading buffer for controlled collection ─────────────────
struct BufferedReading {
  float conductivity;
  float temperature;
  float humidity;
  unsigned long timestamp;
};

BufferedReading readingBuffer[MAX_BUFFER_SIZE];
int bufferWriteIndex = 0;
int bufferCount = 0;

// ── Objects ───────────────────────────────────────────────────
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
    if (count == 0) return 0.0f;
    float sum = 0.0f;
    for (uint8_t i = 0; i < count; i++)
      sum += buf[i];
    return sum / count;
  }

  bool ready() const { return count == FILTER_WINDOW; }
  
  void reset() {
    idx = 0;
    count = 0;
  }
};

MovingAvg avgConductivity;
MovingAvg avgTemperature;
MovingAvg avgHumidity;

// ── Median filter for TDS sensor ───────────────────────────────
#define SCOUNT 30
int analogBuffer[SCOUNT];
int analogBufferIndex = 0;

// ── Session & timing state ───────────────────────────────────
String sessionId = "";
bool sessionActive = false;
unsigned long lastSampleTime = 0;
unsigned long lastSendTime = 0;
unsigned long lastCommandPollTime = 0;
unsigned long lastReadyTime = 0;  // Heartbeat for READY signal
unsigned long backoffMs = BACKOFF_INITIAL_MS;
bool ledState = false;

// ── Command polling interval ─────────────────────────────────
#define COMMAND_POLL_INTERVAL_MS 2000  // Poll every 2 seconds

// ── LED helpers ──────────────────────────────────────────────
void ledSolid(bool on) { digitalWrite(STATUS_LED_PIN, on ? HIGH : LOW); }

void ledBlink(unsigned long intervalMs = 80) {
  static unsigned long t = 0;
  if (millis() - t >= intervalMs) {
    ledState = !ledState;
    digitalWrite(STATUS_LED_PIN, ledState);
    t = millis();
  }
}

void ledFastBlink() { ledBlink(30); }   // Fast blink = collecting
void ledSlowBlink() { ledBlink(500); }  // Slow blink = waiting for command

// ── Serial log helper ─────────────────────────────────────────
void log(const char *tag, const String &msg) {
  Serial.printf("[%8lu][%s] %s\n", millis(), tag, msg.c_str());
}

// ── Median filter for TDS sensor ────────────────────────────────
int getMedianNum(int bArray[], int iFilterLen) {
  int bTab[iFilterLen];
  for (byte i = 0; i < iFilterLen; i++) bTab[i] = bArray[i];
  int i, j, bTemp;
  for (j = 0; j < iFilterLen - 1; j++) {
    for (i = 0; i < iFilterLen - j - 1; i++) {
      if (bTab[i] > bTab[i + 1]) {
        bTemp = bTab[i]; bTab[i] = bTab[i + 1]; bTab[i + 1] = bTemp;
      }
    }
  }
  return bTab[(iFilterLen / 2)];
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
  ledSolid(true);
}

// ── Sensor reading (real or simulated) ────────────────────────
struct RawReading {
  float conductivity; // mS/cm
  float temperature;  // °C
  float humidity;     // %RH
  bool valid;
};

RawReading readSensors() {
  RawReading r;

#if SIMULATE_SENSORS
  float t = millis() / 1000.0f;
  // Simulated data with dilution effect
  float baseCond = 1.8f;  // ~1800 uS/cm for pure syrup
  r.conductivity = baseCond + 0.3f * sinf(t * 0.3f) + ((float)random(-50, 50) / 1000.0f);
  r.temperature = 28.0f + 3.0f * sinf(t * 0.1f) + ((float)random(-20, 20) / 100.0f);
  r.humidity = 65.0f + 10.0f * sinf(t * 0.15f) + ((float)random(-50, 50) / 100.0f);
  r.valid = true;

#else
  analogBuffer[analogBufferIndex++] = analogRead(CONDUCTIVITY_PIN);
  if (analogBufferIndex >= SCOUNT) analogBufferIndex = 0;
  
  float averageVoltage = getMedianNum(analogBuffer, SCOUNT) * 3.3 / 4095.0;

  float h = dht.readHumidity();
  float c = dht.readTemperature();

  if (isnan(h) || isnan(c)) {
    log("SENSOR", "DHT22 read failed");
    r.valid = false;
    return r;
  }

  r.temperature = c;
  r.humidity = h;

  float compensationCoefficient = 1.0 + 0.02 * (c - 25.0);
  float compensationVoltage = averageVoltage / compensationCoefficient;

  float ecValue = (133.42 * compensationVoltage * compensationVoltage * compensationVoltage
                 - 255.86 * compensationVoltage * compensationVoltage
                 + 857.39 * compensationVoltage);

  r.conductivity = ecValue / 1000.0;
  r.valid = true;
#endif

  return r;
}

// ── HTTP helpers ──────────────────────────────────────────────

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

int httpGet(const String &endpoint, String &responseBody) {
  if (WiFi.status() != WL_CONNECTED) {
    log("HTTP", "Not connected — skipping GET");
    return -1;
  }

  HTTPClient http;
  String url = String(SERVER_HOST) + endpoint;
  http.begin(url);
  http.setTimeout(5000);

  int code = http.GET();
  if (code > 0) {
    responseBody = http.getString();
  } else {
    log("HTTP", "GET error: " + String(http.errorToString(code)));
  }
  http.end();
  return code;
}

bool shouldRetry(int httpCode) { return (httpCode == 503 || httpCode < 0); }

void resetBackoff() { backoffMs = BACKOFF_INITIAL_MS; }

void applyBackoff() {
  log("HTTP", "Backing off for " + String(backoffMs) + " ms");
  delay(backoffMs);
  backoffMs = min(backoffMs * 2, (unsigned long)BACKOFF_MAX_MS);
}

// ── Send ready signal to server on boot ───────────────────────
bool sendReady() {
  StaticJsonDocument<128> doc;
  doc["device_id"] = "esp32-001";
  String body;
  serializeJson(doc, body);

  log("READY", "Sending ready signal to server...");

  String response;
  int code = httpPost(ENDPOINT_READY, body, response);

  if (code == 200 || code == 201) {
    log("READY", "Server acknowledged device ready");
    return true;
  }
  log("READY", "Server not ready (HTTP " + String(code) + ")");
  return false;
}

// ── Signal collection complete to server ──────────────────────
void signalCollectionComplete(const String &sessionId) {
  StaticJsonDocument<128> doc;
  doc["session_id"] = sessionId;
  doc["device_id"] = "esp32-001";
  String body;
  serializeJson(doc, body);

  log("COMPLETE", "Signaling collection complete for: " + sessionId);

  String response;
  int code = httpPost(ENDPOINT_COMPLETE, body, response);

  if (code == 200 || code == 201) {
    log("COMPLETE", "Server acknowledged completion");
  } else {
    log("COMPLETE", "Server notification failed (HTTP " + String(code) + ")");
  }
}

// ── Session management ───────────────────────────────────────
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
  doc["timestamp"] = (unsigned long long)millis();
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
  } else if (shouldRetry(code)) {
    applyBackoff();
  }
}

// ── Buffer reading for controlled collection ──────────────────
void bufferReading(float cond, float temp, float hum) {
  if (bufferCount < MAX_BUFFER_SIZE) {
    readingBuffer[bufferWriteIndex].conductivity = cond;
    readingBuffer[bufferWriteIndex].temperature = temp;
    readingBuffer[bufferWriteIndex].humidity = hum;
    readingBuffer[bufferWriteIndex].timestamp = millis();
    bufferWriteIndex = (bufferWriteIndex + 1) % MAX_BUFFER_SIZE;
    bufferCount++;
  }
}

// ── Flush buffered readings to server ────────────────────────
void flushBufferToServer() {
  log("BUFFER", "Flushing " + String(bufferCount) + " readings to server");
  
  for (int i = 0; i < bufferCount; i++) {
    int idx = (bufferWriteIndex - bufferCount + i + MAX_BUFFER_SIZE) % MAX_BUFFER_SIZE;
    sendReading(
      readingBuffer[idx].conductivity,
      readingBuffer[idx].temperature,
      readingBuffer[idx].humidity
    );
    delay(50);  // Small delay between sends
  }
  
  log("BUFFER", "Flush complete");
}

// ── Clear buffer ─────────────────────────────────────────────
void clearBuffer() {
  bufferWriteIndex = 0;
  bufferCount = 0;
}

// ── Check for commands from server ────────────────────────────
void checkForCommands() {
  String response;
  int code = httpGet(ENDPOINT_CONTROL, response);
  
  if (code == 200 && response.length() > 0) {
    StaticJsonDocument<512> doc;
    DeserializationError err = deserializeJson(doc, response);
    
    if (!err && doc.containsKey("command")) {
      String cmd = doc["command"].as<String>();
      
      if (cmd == "start_training") {
        pendingCommand = CMD_START_TRAINING;
        targetDuration = doc["duration"] | 60;
        currentLabel = doc["label"] | "training";
        log("CMD", "Received START_TRAINING: " + currentLabel);
        
      } else if (cmd == "start_test") {
        pendingCommand = CMD_START_TESTING;
        targetDuration = doc["duration"] | 60;
        currentLabel = "";
        log("CMD", "Received START_TEST");
        
      } else if (cmd == "stop") {
        pendingCommand = CMD_STOP;
        log("CMD", "Received STOP");
      }
    }
  }
}

// ── Process pending command ───────────────────────────────────
void processCommand() {
  switch (pendingCommand) {
    case CMD_START_TRAINING:
      currentMode = MODE_TRAINING;
      collectStartTime = millis();
      clearBuffer();
      log("MODE", "Entering TRAINING mode");
      break;
      
    case CMD_START_TESTING:
      currentMode = MODE_TESTING;
      collectStartTime = millis();
      clearBuffer();
      log("MODE", "Entering TESTING mode");
      break;
      
    case CMD_STOP:
      currentMode = MODE_IDLE;
      clearBuffer();
      log("MODE", "Returning to IDLE");
      break;
      
    default:
      break;
  }
  pendingCommand = CMD_NONE;
}

// ── Handle collection mode ───────────────────────────────────
void handleCollection() {
  if (currentMode == MODE_COLLECTING || currentMode == MODE_TRAINING || currentMode == MODE_TESTING) {
    unsigned long elapsed = (millis() - collectStartTime) / 1000;  // seconds
    
    // Check if collection complete
    if (elapsed >= targetDuration) {
      // Collection complete
      if (currentMode == MODE_TRAINING) {
        // Flush buffer to server with label
        flushBufferToServer();
        log("TRAINING", "Data saved: " + currentLabel);
      } else if (currentMode == MODE_TESTING) {
        // Signal backend to analyze the collected data
        log("TESTING", "Collection complete, signaling analysis...");
        signalCollectionComplete(sessionId);
      }
      
      currentMode = MODE_IDLE;
      clearBuffer();
      log("MODE", "Collection complete, returning to IDLE");
      return;
    }
    
    // Check if filter is ready and send data
    if (avgConductivity.ready()) {
      float cond = avgConductivity.value();
      float temp = avgTemperature.value();
      float hum = avgHumidity.value();
      
      // Buffer the reading
      bufferReading(cond, temp, hum);
      
      // Also send to server in real-time
      sendReading(cond, temp, hum);
      
      // Visual feedback
      ledFastBlink();
    }
  }
}

// ── Setup ─────────────────────────────────────────────────────
void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\n\n=== Pharmaceutical Syrup Sensor — ESP32 Firmware v2 ===");

  pinMode(STATUS_LED_PIN, OUTPUT);
  ledSolid(false);

#if SIMULATE_SENSORS == 0
  dht.begin();
  analogReadResolution(ADC_BITS);
  analogSetAttenuation(ADC_11db);
#endif

  connectWiFi();

  // Send ready signal to server (NEW)
  log("MAIN", "Sending READY signal to server...");
  while (!sendReady()) {
    log("MAIN", "Server unreachable, retrying in 3s...");
    delay(3000);
  }
  log("MAIN", "Server acknowledged. Waiting for commands...");
}

// ── Loop ───────────────────────────────────────────────────────
void loop() {
  unsigned long now = millis();

  // ── 1. Reconnect Wi-Fi if dropped ───────────────────────────
  if (WiFi.status() != WL_CONNECTED) {
    ledSolid(false);
    log("WIFI", "Connection lost — reconnecting");
    connectWiFi();
    return;
  }

  // ── 2. Check for commands (every 2 seconds) ─────────────────
  if (now - lastCommandPollTime >= COMMAND_POLL_INTERVAL_MS) {
    lastCommandPollTime = now;
    checkForCommands();
    processCommand();
  }

  // ── 2b. Send READY heartbeat every 30 seconds in IDLE mode ───
  if (currentMode == MODE_IDLE && now - lastReadyTime >= 30000) {
    lastReadyTime = now;
    sendReady();  // Refresh "ready" status with server
  }

  // ── 3. Sample sensors at 10 Hz ───────────────────────────────
  if (now - lastSampleTime >= SAMPLE_INTERVAL_MS) {
    lastSampleTime = now;

    RawReading raw = readSensors();
    if (raw.valid) {
      avgConductivity.push(raw.conductivity);
      avgTemperature.push(raw.temperature);
      avgHumidity.push(raw.humidity);
    }
  }

  // ── 4. Handle active collection ───────────────────────────
  handleCollection();

  // NOTE: Auto-send in IDLE mode has been REMOVED.
  // ESP now only sends data when explicitly commanded by server.

  // ── 5. LED status ───────────────────────────────────────────
  if (WiFi.status() == WL_CONNECTED) {
    if (currentMode == MODE_IDLE) {
      ledSlowBlink();  // Slow blink = waiting for command from server
    } else {
      ledFastBlink();  // Fast blink = actively collecting/sending data
    }
  }
}
