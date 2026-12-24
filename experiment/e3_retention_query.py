import statistics
import time
from influxdb_client import InfluxDBClient

INFLUX_URL = "http://localhost:8086"
INFLUX_TOKEN = "ucNkg29u3pptfu3wM3AqsZZn56SCZAnyOi_h8heQ169YjB2ZqPOTB3C8g_31oS_lgwx_GnIXKAa6P7ArQU-1sg=="
INFLUX_ORG = "kampus_iot"
BUCKET_SUMBER = "udara_1m"  # Atau ganti ke "uji_e2_benar" kalau data masih sedikit

# Estimasi ukuran 1 tahun untuk 1.000 node (asumsi ~35 byte/point setelah kompresi TSM InfluxDB)
BYTES_PER_POINT_TSM = 35
JUMLAH_NODE = 1000
HARI_TAHUN = 365

# Tanpa downsampling: 1 data per 10 detik per node
pts_tanpa_ds = JUMLAH_NODE * (86400 // 10) * HARI_TAHUN
mb_tanpa_ds = (pts_tanpa_ds * BYTES_PER_POINT_TSM) / (1024 ** 2)

# Dengan downsampling: raw 10s disimpan 7 hari + agregat 1m disimpan 30 hari + agregat 1 jam disimpan 365 hari
pts_raw_7h = JUMLAH_NODE * (86400 // 10) * 7
pts_1m_30h = JUMLAH_NODE * (86400 // 60) * 30
pts_1j_1t = JUMLAH_NODE * 24 * 365
pts_dengan_ds = pts_raw_7h + pts_1m_30h + pts_1j_1t
mb_dengan_ds = (pts_dengan_ds * BYTES_PER_POINT_TSM) / (1024 ** 2)

hemat_persen = (1 - (mb_dengan_ds / mb_tanpa_ds)) * 100

print("=== ESTIMASI PENYIMPANAN 1 TAHUN (1.000 NODE) ===")
print(f"Tanpa downsampling (10s full 1 thn) : {mb_tanpa_ds:,.2f} MB ({pts_tanpa_ds:,} titik)")
print(f"Dengan downsampling (7h+30h+1thn)   : {mb_dengan_ds:,.2f} MB ({pts_dengan_ds:,} titik)")
print(f"Penghematan                         : {hemat_persen:.2f}% ({mb_tanpa_ds / mb_dengan_ds:.1f}x lebih hemat)\n")

# Uji waktu query rentang 7 hari (20 ulangan -> ambil median)
client = InfluxDBClient(url=INFLUX_URL, token=INFLUX_TOKEN, org=INFLUX_ORG)
query_api = client.query_api()

flux_query = f'''
from(bucket: "{BUCKET_SUMBER}")
  |> range(start: -7d)
  |> filter(fn: (r) => r["_measurement"] == "kualitas_udara")
  |> filter(fn: (r) => r["_field"] == "co2")
  |> aggregateWindow(every: 10m, fn: mean, createEmpty: false)
'''

waktu_ms = []
for i in range(20):
    t0 = time.perf_counter()
    _ = query_api.query(flux_query, org=INFLUX_ORG)
    durasi = (time.perf_counter() - t0) * 1000
    waktu_ms.append(durasi)

print(f"=== BENCHMARK QUERY 7 HARI (20 ULANGAN) | Bucket: {BUCKET_SUMBER} ===")
print(f"Min    : {min(waktu_ms):.2f} ms")
print(f"Median : {statistics.median(waktu_ms):.2f} ms")
print(f"Max    : {max(waktu_ms):.2f} ms")
client.close()