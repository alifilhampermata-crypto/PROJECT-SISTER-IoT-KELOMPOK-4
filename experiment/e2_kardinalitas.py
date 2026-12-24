import random
import time
from influxdb_client import InfluxDBClient, Point, WritePrecision
from influxdb_client.client.write_api import SYNCHRONOUS

INFLUX_URL = "http://localhost:8086"
INFLUX_TOKEN = "ucNkg29u3pptfu3wM3AqsZZn56SCZAnyOi_h8heQ169YjB2ZqPOTB3C8g_31oS_lgwx_GnIXKAa6P7ArQU-1sg=="
INFLUX_ORG = "kampus_iot"

JUMLAH_NODE = 1000
SAMPEL_PER_NODE = 10  # 10.000 titik data total untuk perbandingan cepat

client = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
buckets_api = client.buckets_api()
write_api = client.write_api(write_options=SYNCHRONOUS)
query_api = client.query_api()

def buat_ulang_bucket(nama):
    b = buckets_api.find_bucket_by_name(nama)
    if b:
        buckets_api.delete_bucket(b)
    buckets_api.create_bucket(bucket_name=nama, org=INFLUX_ORG)

buat_ulang_bucket("uji_e2_benar")
buat_ulang_bucket("uji_e2_keliru")

now_sec = int(time.time())
batch_benar = []
batch_keliru = []

print(f"Menyiapkan data sintetis {JUMLAH_NODE} node x {SAMPEL_PER_NODE} sampel...")
for node_id in range(1, JUMLAH_NODE + 1):
    gedung = f"G{(node_id % 5) + 1}"
    lantai = f"L{(node_id % 4) + 1}"
    ruang = f"R{node_id:04d}"
    for s in range(SAMPEL_PER_NODE):
        ts = now_sec - (SAMPEL_PER_NODE - s) * 60
        co2 = float(random.randint(600, 1200))
        suhu = round(random.uniform(24.0, 30.0), 1)
        rh = float(random.randint(45, 70))

        # Skema BENAR: hanya lokasi sebagai tag
        p_benar = (
            Point("kualitas_udara")
            .tag("gedung", gedung)
            .tag("lantai", lantai)
            .tag("ruang", ruang)
            .field("co2", co2)
            .field("suhu", suhu)
            .field("kelembapan", rh)
            .time(ts, WritePrecision.S)
        )
        batch_benar.append(p_benar)

        # Skema KELIRU: ID pesan / seq dimasukkan sebagai tag (memicu ledakan kardinalitas)
        p_keliru = (
            Point("kualitas_udara")
            .tag("gedung", gedung)
            .tag("lantai", lantai)
            .tag("ruang", ruang)
            .tag("msg_id", f"{ruang}_{s}_{ts}")
            .field("co2", co2)
            .field("suhu", suhu)
            .field("kelembapan", rh)
            .time(ts, WritePrecision.S)
        )
        batch_keliru.append(p_keliru)

print("Menulis ke uji_e2_benar...")
t0 = time.perf_counter()
write_api.write(bucket="uji_e2_benar", org=INFLUX_ORG, record=batch_benar)
t_benar = time.perf_counter() - t0

print("Menulis ke uji_e2_keliru...")
t0 = time.perf_counter()
write_api.write(bucket="uji_e2_keliru", org=INFLUX_ORG, record=batch_keliru)
t_keliru = time.perf_counter() - t0

def hitung_series(bucket_name):
    flux = f'''
    import "influxdata/influxdb/schema"
    schema.measurements(bucket: "{bucket_name}")
    '''
    # Hitung kombinasi unik tag menggunakan cardinality
    flux_card = f'''
    from(bucket: "{bucket_name}")
      |> range(start: -24h)
      |> group(columns: ["_measurement", "gedung", "lantai", "ruang", "msg_id"])
      |> first()
      |> group()
      |> count()
    '''
    tables = query_api.query(flux_card, org=INFLUX_ORG)
    for t in tables:
        for r in t.records:
            return r.get_value()
    return 0

series_benar = hitung_series("uji_e2_benar")
series_keliru = hitung_series("uji_e2_keliru")

print("\n=== HASIL E2 (KARDINALITAS 1.000 NODE) ===")
print(f"Skema BENAR  : waktu tulis = {t_benar:.2f} dtk | estimasi series (per field) = {series_benar:,}")
print(f"Skema KELIRU : waktu tulis = {t_keliru:.2f} dtk | estimasi series (per field) = {series_keliru:,}")
print(f"Rasio ledakan kardinalitas = {series_keliru / max(series_benar, 1):.1f}x lipat")
client.close()