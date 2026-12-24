import json
import ssl
import paho.mqtt.client as mqtt
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS

# --- KONFIGURASI EMQX CLOUD ---
MQTT_BROKER = "h7d81f11.ala.asia-southeast1.emqxsl.com"
MQTT_PORT = 8883
MQTT_USER = "dashboard_reader"
MQTT_PASS = "123"  # Ganti dengan password dashboard_reader
MQTT_TOPIC = "kampus/gedungFTI/+/+/udara"

# --- KONFIGURASI INFLUXDB LOKAL ---
INFLUX_URL = "http://localhost:8086"
INFLUX_TOKEN = "YxCGd_gXhOcGe-DcoaWBhHnklkGFIBSzj9Mbobp3UAvkuJKt8TfMEMDcXwWUkG0KSX_2a8QNJB7OHQLKP7J1cQ=="  # Paste token InfluxDB kamu di sini
INFLUX_ORG = "kampus_iot"
INFLUX_BUCKET = "udara_1m"

# Inisialisasi koneksi InfluxDB
influx_client = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
write_api = influx_client.write_api(write_options=SYNCHRONOUS)

# Menyimpan nomor urut (seq) terakhir tiap topik untuk proteksi replay
last_seq = {}


def on_connect(client, userdata, flags, reason_code, properties=None):
    if reason_code == 0:
        print("Terhubung ke EMQX Cloud!")
        client.subscribe(MQTT_TOPIC)
        print(f"Mendengarkan topik: {MQTT_TOPIC}")
    else:
        print(f"Gagal terhubung ke MQTT, kode: {reason_code}")


def on_message(client, userdata, msg):
    try:
        payload_str = msg.payload.decode("utf-8")
        data = json.loads(payload_str)

        # Pecah topik: kampus/gedungFTI/lt2/labLKJ/udara
        parts = msg.topic.split("/")
        if len(parts) == 5:
            gedung = parts[1]
            lantai = parts[2]
            ruang = parts[3]
        else:
            gedung, lantai, ruang = "unknown", "unknown", "unknown"

        # --- PROTEKSI REPLAY (cek seq / counter) ---
        seq = data.get("seq")
        if not isinstance(seq, int) or isinstance(seq, bool):
            print(f"[DITOLAK] {ruang} -> Tidak ada seq valid (isi: {payload_str})")
            return

        prev_seq = last_seq.get(msg.topic, -1)
        if seq <= prev_seq:
            print(f"[REPLAY DITOLAK] {ruang} ({msg.topic}) -> seq={seq} <= last_seq={prev_seq}")
            return

        last_seq[msg.topic] = seq

        # Buat titik data InfluxDB dengan tag lokasi (menghindari ledakan kardinalitas)
        point = (
            Point("kualitas_udara")
            .tag("gedung", gedung)
            .tag("lantai", lantai)
            .tag("ruang", ruang)
        )

        # Masukkan field numerik yang ada di JSON (kecuali seq)
        ada_field = False
        for key, value in data.items():
            if key == "seq":
                continue
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                point.field(key, float(value))
                ada_field = True

        if ada_field:
            write_api.write(bucket=INFLUX_BUCKET, org=INFLUX_ORG, record=point)
            print(f"[DITERIMA & TERSIMPAN] {ruang} (seq={seq}) -> {data}")
        else:
            print(f"[DIABAIKAN] {ruang} -> Tidak ada data angka (isi: {payload_str})")

    except Exception as e:
        print(f"Error memproses pesan: {e}")


# Inisialisasi MQTT Client dengan TLS/SSL
mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
mqtt_client.username_pw_set(MQTT_USER, MQTT_PASS)
mqtt_client.tls_set(cert_reqs=ssl.CERT_REQUIRED)

mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message

print("Menghubungkan ke EMQX Cloud...")
mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)
mqtt_client.loop_forever()