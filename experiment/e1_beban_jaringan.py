import json

# Contoh payload mentah (tiap 10 detik)
payload_mentah_json = json.dumps({
    "seq": 100,
    "co2": 674,
    "suhu": 26.3,
    "kelembapan": 56,
    "status": "BAIK"
}, separators=(",", ":"))

# Contoh payload agregat (tiap 1 menit)
payload_agregat_json = json.dumps({
    "seq": 100,
    "co2": 674, "co2_min": 636, "co2_max": 707,
    "suhu": 26.3, "suhu_min": 26.0, "suhu_max": 26.5,
    "kelembapan": 56, "kelembapan_min": 53, "kelembapan_max": 58,
    "status": "BAIK"
}, separators=(",", ":"))

# Format ringkas (key pendek / CSV-like)
payload_mentah_ringkas = "100,674,26.3,56,B"
payload_agregat_ringkas = "100,674,636,707,26.3,26.0,26.5,56,53,58,B"

# Estimasi overhead topik MQTT: "kampus/gedungFTI/lt1/labTKTI/udara" (34 byte) + header tetap (~2-4 byte)
TOPIC_BYTES = len("kampus/gedungFTI/lt1/labTKTI/udara")
MQTT_HEADER_BYTES = 4

PESAN_10S_PER_HARI = 86400 // 10   # 8.640 pesan/hari
PESAN_1M_PER_HARI = 86400 // 60    # 1.440 pesan/hari

skenario = [
    ("Mentah 10s - JSON", payload_mentah_json, PESAN_10S_PER_HARI),
    ("Mentah 10s - Ringkas", payload_mentah_ringkas, PESAN_10S_PER_HARI),
    ("Agregat 1m - JSON", payload_agregat_json, PESAN_1M_PER_HARI),
    ("Agregat 1m - Ringkas", payload_agregat_ringkas, PESAN_1M_PER_HARI),
]

print(f"{'Skenario':<24} | {'Payload':>7} | {'Total/Psg':>9} | {'Psg/Hari':>8} | {'1 Node (MB)':>11} | {'100 Node (MB)':>13} | {'1000 Node (GB)':>14}")
print("-" * 104)

for nama, pl, psg_hari in skenario:
    pl_bytes = len(pl.encode("utf-8"))
    total_bytes_psg = pl_bytes + TOPIC_BYTES + MQTT_HEADER_BYTES
    mb_1_node = (total_bytes_psg * psg_hari) / (1024 ** 2)
    mb_100_node = mb_1_node * 100
    gb_1000_node = (mb_1_node * 1000) / 1024
    print(f"{nama:<24} | {pl_bytes:>5} B | {total_bytes_psg:>7} B | {psg_hari:>8,} | {mb_1_node:>11.2f} | {mb_100_node:>13.2f} | {gb_1000_node:>14.2f}")