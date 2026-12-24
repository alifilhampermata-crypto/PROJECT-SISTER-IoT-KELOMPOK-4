#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <Preferences.h>
#include <DHT.h>

// ================= KREDENSIAL WIFI & EMQX CLOUD =================
const char* WIFI_SSID   = "UNAND5G";
const char* WIFI_PASS   = "HardiknasDiAndalas";

const char* MQTT_BROKER = "h7d81f11.ala.asia-southeast1.emqxsl.com";
const int   MQTT_PORT   = 8883;
const char* MQTT_USER   = "node2";
const char* MQTT_PASS   = "alif1";
const char* CLIENT_ID   = "esp32_node2_mq135";

// ================= PIN HARDWARE =================
#define DHTPIN      4
#define DHTTYPE     DHT22
#define MQ135_PIN   34  // ADC1 (melalui voltage divider R1=10k, R2=20k)

#define LED_R       25
#define LED_G       26
#define LED_B       27

const bool COMMON_ANODE = false;

// ================= KONFIGURASI INTERVAL =================
const unsigned long INTERVAL_BACA_MS = 10000; // Baca tiap 10 detik
const int SAMPEL_PER_MENIT           = 6;     // 6 x 10 detik = 1 menit

const float DIVIDER_RATIO = 1.5;

DHT dht(DHTPIN, DHTTYPE);
WiFiClientSecure espClient;
PubSubClient mqtt(espClient);
Preferences prefs;

// ================= PROVISIONING LOKASI (NVS) =================
String prefixLokasi = "kampus";
String gedung       = "gedungFTI";
String lantai       = "lt2";
String ruang        = "labDIGIKOM";
String mqttTopic    = "";

// ================= VARIABEL BUFFER & STATUS =================
String statusSekarang = "BAIK";
unsigned long lastRead = 0;
int jumlahSampel = 0;
unsigned long seqCounter = 0;

float sumCO2 = 0, minCO2 = 99999, maxCO2 = -99999;
float sumSuhu = 0, minSuhu = 999, maxSuhu = -999;
float sumRH = 0, minRH = 999, maxRH = -999;

void setRGB(bool r, bool g, bool b) {
  if (COMMON_ANODE) {
    digitalWrite(LED_R, r ? LOW : HIGH);
    digitalWrite(LED_G, g ? LOW : HIGH);
    digitalWrite(LED_B, b ? LOW : HIGH);
  } else {
    digitalWrite(LED_R, r ? HIGH : LOW);
    digitalWrite(LED_G, g ? HIGH : LOW);
    digitalWrite(LED_B, b ? HIGH : LOW);
  }
}

void updateLED(String status) {
  if (status == "BAIK") {
    setRGB(false, true, false);      // HIJAU
  } else if (status == "SEDANG") {
    setRGB(true, true, false);       // KUNING
  } else {
    setRGB(true, false, false);      // MERAH
  }
}

String hitungStatusHysteresis(float co2, String statusLama) {
  if (statusLama == "BAIK") {
    if (co2 > 1000) return "BURUK";
    if (co2 > 800)  return "SEDANG";
  } else if (statusLama == "SEDANG") {
    if (co2 > 1000) return "BURUK";
    if (co2 < 750)  return "BAIK";
  } else { // BURUK
    if (co2 < 750)  return "BAIK";
    if (co2 < 950)  return "SEDANG";
  }
  return statusLama;
}

void muatLokasiNVS() {
  prefs.begin("lokasi", true);
  prefixLokasi = prefs.getString("prefix", "kampus");
  gedung       = prefs.getString("gedung", "gedungFTI");
  lantai       = prefs.getString("lantai", "lt2");
  ruang        = prefs.getString("ruang",  "labDIGIKOM");
  prefs.end();
  mqttTopic = prefixLokasi + "/" + gedung + "/" + lantai + "/" + ruang + "/udara";
  Serial.println("[NVS] Topik aktif: " + mqttTopic);
}

void muatSeqNVS() {
  prefs.begin("keamanan", true);
  seqCounter = prefs.getULong("seq", 0);
  prefs.end();
  Serial.printf("[NVS] seq terakhir: %lu\n", seqCounter);
}

void cekPerintahSerial() {
  if (!Serial.available()) return;
  String cmd = Serial.readStringUntil('\n');
  cmd.trim();
  if (cmd.startsWith("SET|")) {
    int p1 = cmd.indexOf('|');
    int p2 = cmd.indexOf('|', p1 + 1);
    int p3 = cmd.indexOf('|', p2 + 1);
    if (p1 > 0 && p2 > p1 && p3 > p2) {
      gedung = cmd.substring(p1 + 1, p2);
      lantai = cmd.substring(p2 + 1, p3);
      ruang  = cmd.substring(p3 + 1);
      prefs.begin("lokasi", false);
      prefs.putString("gedung", gedung);
      prefs.putString("lantai", lantai);
      prefs.putString("ruang",  ruang);
      prefs.end();
      mqttTopic = prefixLokasi + "/" + gedung + "/" + lantai + "/" + ruang + "/udara";
      Serial.println("[NVS] Lokasi disimpan! Topik baru: " + mqttTopic);
    } else {
      Serial.println("[ERR] Format salah. Gunakan: SET|gedung|lantai|ruang");
    }
  }
}

// Baca MQ-135 dan konversi ke estimasi CO2 ekuivalen (ppm)
int bacaMQ135_PPM() {
  long total = 0;
  const int N = 10;
  for (int i = 0; i < N; i++) {
    total += analogRead(MQ135_PIN);
    delay(10);
  }
  float adcAvg = total / (float)N;
  // Tegangan asli AO (setelah dikembalikan dari voltage divider)
  float vPin = (adcAvg / 4095.0) * 3.3;
  float vAO  = vPin * DIVIDER_RATIO;

  // Pemetaan linear kasar ke rentang 400 - 2000 ppm (kalibrasi ulang bila perlu)
  float ppm = 400.0 + (vAO / 5.0) * 1600.0;
  return (int)constrain(ppm, 400, 5000);
}

void konekWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  Serial.print("Menghubungkan WiFi");
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWiFi terhubung! IP: " + WiFi.localIP().toString());
}

void konekMQTT() {
  while (!mqtt.connected()) {
    Serial.print("Menghubungkan ke EMQX Cloud...");
    if (mqtt.connect(CLIENT_ID, MQTT_USER, MQTT_PASS)) {
      Serial.println(" Terhubung!");
    } else {
      Serial.print(" Gagal (rc=");
      Serial.print(mqtt.state());
      Serial.println("), coba lagi 3 detik...");
      delay(3000);
    }
  }
}

void resetBuffer() {
  jumlahSampel = 0;
  sumCO2 = 0; minCO2 = 99999; maxCO2 = -99999;
  sumSuhu = 0; minSuhu = 999; maxSuhu = -999;
  sumRH = 0; minRH = 999; maxRH = -999;
}

void setup() {
  Serial.begin(115200);
  analogReadResolution(12);
  dht.begin();

  pinMode(LED_R, OUTPUT);
  pinMode(LED_G, OUTPUT);
  pinMode(LED_B, OUTPUT);
  updateLED(statusSekarang);

  muatLokasiNVS();
  muatSeqNVS();
  konekWiFi();

  espClient.setInsecure();
  mqtt.setServer(MQTT_BROKER, MQTT_PORT);
  konekMQTT();

  Serial.println("Node 2 (MQ-135) siap! Ketik SET|gedung|lantai|ruang untuk ubah lokasi.");
}

void loop() {
  cekPerintahSerial();
  konekWiFi();
  if (!mqtt.connected()) konekMQTT();
  mqtt.loop();

  unsigned long now = millis();
  if (now - lastRead >= INTERVAL_BACA_MS) {
    lastRead = now;

    int co2 = bacaMQ135_PPM();
    float suhu = dht.readTemperature();
    float rh = dht.readHumidity();

    if (isnan(suhu) || isnan(rh)) {
      Serial.printf("[WARN] Gagal baca DHT22 (CO2_eq:%d)\n", co2);
      return;
    }

    statusSekarang = hitungStatusHysteresis(co2, statusSekarang);
    updateLED(statusSekarang);

    jumlahSampel++;
    sumCO2 += co2;
    if (co2 < minCO2) minCO2 = co2;
    if (co2 > maxCO2) maxCO2 = co2;

    sumSuhu += suhu;
    if (suhu < minSuhu) minSuhu = suhu;
    if (suhu > maxSuhu) maxSuhu = suhu;

    sumRH += rh;
    if (rh < minRH) minRH = rh;
    if (rh > maxRH) maxRH = rh;

    Serial.printf("[BACA %d/%d] CO2_eq:%d ppm | Suhu:%.1f C | RH:%.0f%% | Status:%s\n",
                  jumlahSampel, SAMPEL_PER_MENIT, co2, suhu, rh, statusSekarang.c_str());

    if (jumlahSampel >= SAMPEL_PER_MENIT) {
      seqCounter++;
      prefs.begin("keamanan", false);
      prefs.putULong("seq", seqCounter);
      prefs.end();

      JsonDocument doc;
      doc["seq"]            = seqCounter;
      doc["co2"]            = (int)round(sumCO2 / jumlahSampel);
      doc["co2_min"]        = (int)round(minCO2);
      doc["co2_max"]        = (int)round(maxCO2);
      doc["suhu"]           = round((sumSuhu / jumlahSampel) * 10.0) / 10.0;
      doc["suhu_min"]       = round(minSuhu * 10.0) / 10.0;
      doc["suhu_max"]       = round(maxSuhu * 10.0) / 10.0;
      doc["kelembapan"]     = (int)round(sumRH / jumlahSampel);
      doc["kelembapan_min"] = (int)round(minRH);
      doc["kelembapan_max"] = (int)round(maxRH);
      doc["status"]         = statusSekarang;

      char payload[256];
      serializeJson(doc, payload);

      bool ok = mqtt.publish(mqttTopic.c_str(), payload);
      Serial.printf("[KIRIM 1M] seq=%lu | %s -> %s (%s)\n",
                    seqCounter, mqttTopic.c_str(), payload, ok ? "OK" : "GAGAL");

      resetBuffer();
    }
  }
}