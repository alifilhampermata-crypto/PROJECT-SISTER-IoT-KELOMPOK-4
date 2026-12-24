import json
import os
import random
import ssl
import time
import paho.mqtt.client as mqtt

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(BASE_DIR, "node3_config.json")

with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    cfg = json.load(f)

lokasi = cfg["lokasi"]
TOPIC = f"{lokasi['prefix']}/{lokasi['gedung']}/{lokasi['lantai']}/{lokasi['ruang']}/udara"
INTERVAL_BACA = int(cfg.get("interval_baca_detik", 10))
SAMPEL_PER_MENIT = int(cfg.get("sampel_per_menit", 6))
MODE = cfg.get("mode_simulasi", "simulasi")

# Skenario otomatis (4 menit berulang) untuk memperlihatkan transisi & hysteresis
SKENARIO_CO2 = [
    640, 660, 680, 670, 690, 710,       # Menit 1: BAIK (Hijau)
    820, 850, 870, 860, 890, 910,       # Menit 2: SEDANG (Kuning)
    1040, 1080, 1120, 1150, 1090, 970,  # Menit 3: BURUK (Merah), 970 tahan di MERAH
    930, 880, 830, 770, 730, 690,       # Menit 4: 770 tahan di KUNING, lalu turun ke HIJAU
]

LED_RGB = {
    "BAIK": "HIJAU",
    "SEDANG": "KUNING",
    "BURUK": "MERAH",
}


def hitung_status_hysteresis(co2, status_lama):
    """Hysteresis 50 ppm di ambang 800 & 1000 ppm agar LED tidak berkedip-kedip."""
    if status_lama == "BAIK":
        if co2 > 1000:
            return "BURUK"
        if co2 > 800:
            return "SEDANG"
    elif status_lama == "SEDANG":
        if co2 > 1000:
            return "BURUK"
        if co2 < 750:
            return "BAIK"
    elif status_lama == "BURUK":
        if co2 < 750:
            return "BAIK"
        if co2 < 950:
            return "SEDANG"
    return status_lama


def baca_sensor(indeks):
    if MODE == "normal":
        co2 = random.randint(600, 740)
    elif MODE == "sedang":
        co2 = random.randint(810, 940)
    elif MODE == "tinggi":
        co2 = random.randint(1050, 1250)
    else:
        co2 = SKENARIO_CO2[indeks % len(SKENARIO_CO2)] + random.randint(-5, 5)

    suhu = round(26.0 + (co2 - 600) * 0.004 + random.uniform(-0.2, 0.2), 1)
    kelembapan = int(round(55 + random.randint(-3, 3)))
    return co2, suhu, kelembapan


def on_connect(client, userdata, flags, reason_code, properties=None):
    if reason_code == 0:
        print(f"[MQTT] Terhubung ke EMQX Cloud -> topik: {TOPIC}")
    else:
        print(f"[MQTT] Gagal terhubung, kode: {reason_code}")


if hasattr(mqtt, "CallbackAPIVersion"):
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=cfg["mqtt"]["client_id"],
    )
else:
    client = mqtt.Client(client_id=cfg["mqtt"]["client_id"])

client.username_pw_set(cfg["mqtt"]["username"], cfg["mqtt"]["password"])
client.tls_set(cert_reqs=ssl.CERT_REQUIRED)
client.on_connect = on_connect

print(f"Memulai Node Virtual: {lokasi['ruang']} ({lokasi['gedung']}/{lokasi['lantai']})")
print(f"Mode simulasi: {MODE} | Baca tiap {INTERVAL_BACA}s | Kirim tiap {INTERVAL_BACA * SAMPEL_PER_MENIT}s")

client.connect(cfg["mqtt"]["broker"], int(cfg["mqtt"]["port"]), keepalive=60)
client.loop_start()

buf_co2, buf_suhu, buf_hum = [], [], []
status_led = "BAIK"
indeks = 0
seq = 0  # Nomor urut untuk proteksi replay

try:
    while True:
        co2, suhu, hum = baca_sensor(indeks)
        indeks += 1

        status_led = hitung_status_hysteresis(co2, status_led)
        buf_co2.append(co2)
        buf_suhu.append(suhu)
        buf_hum.append(hum)

        print(
            f"[BACA {len(buf_co2)}/{SAMPEL_PER_MENIT}] "
            f"CO2={co2} ppm | Suhu={suhu} C | RH={hum}% | "
            f"Status={status_led} (LED {LED_RGB[status_led]})"
        )

        if len(buf_co2) >= SAMPEL_PER_MENIT:
            seq += 1
            payload = {
                "seq": seq,
                "co2": int(round(sum(buf_co2) / len(buf_co2))),
                "co2_min": int(min(buf_co2)),
                "co2_max": int(max(buf_co2)),
                "suhu": round(sum(buf_suhu) / len(buf_suhu), 1),
                "suhu_min": round(min(buf_suhu), 1),
                "suhu_max": round(max(buf_suhu), 1),
                "kelembapan": int(round(sum(buf_hum) / len(buf_hum))),
                "kelembapan_min": int(min(buf_hum)),
                "kelembapan_max": int(max(buf_hum)),
                "status": status_led,
            }

            if client.is_connected():
                info = client.publish(TOPIC, json.dumps(payload), qos=1)
                if info.rc == mqtt.MQTT_ERR_SUCCESS:
                    print(f"[KIRIM 1M] seq={seq} | {TOPIC} -> {payload}\n")
                else:
                    print(f"[GAGAL KIRIM] rc={info.rc}\n")
            else:
                print("[MQTT] Belum terhubung, lewati pengiriman siklus ini.\n")

            buf_co2.clear()
            buf_suhu.clear()
            buf_hum.clear()

        time.sleep(INTERVAL_BACA)
except KeyboardInterrupt:
    print("\nNode virtual dihentikan.")
finally:
    client.loop_stop()
    client.disconnect()