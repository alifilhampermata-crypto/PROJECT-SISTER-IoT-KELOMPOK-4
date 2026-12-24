# Sistem Pemantauan Kualitas Udara Multi-Ruang Berbasis MQTT pada Laboratorium Komputer 
ANGGOTA :
1. Hanifah Salsabila Zuheri - 2411513016
2. ALif Ilham Permata - 2411511012
3. Muhammad Yusuf - 2411512010

Sistem pemantauan kualitas udara (CO2, Suhu, Kelembapan) secara *real-time* menggunakan **ESP32**, **MQTT over TLS (EMQX Cloud)**, **InfluxDB 2.x**, dan **Grafana**. Proyek ini mengimplementasikan agregasi data di *edge*, keamanan berlapis (autentikasi, TLS port `8883`, ACL per topik, dan anti-*replay* berbasis `seq` di NVS), serta pengujian skalabilitas hingga 1.000 node.

## Arsitektur & Node
* **Node 1 (Fisik):** ESP32 + MH-Z19C + DHT22 + LED RGB → `kampus/gedungFTI/lt2/labLKJ/udara`
* **Node 2 (Fisik):** ESP32 + MQ-135 (voltage divider 10k/20k) + DHT22 + LED RGB → `kampus/gedungFTI/lt2/labDIGIKOM/udara`
* **Node 3 (Virtual):** Python (`node3_virtual.py`) → `kampus/gedungFTI/lt1/labTKTI/udara`
* **Broker MQTT:** EMQX Cloud (`TLS`, port `8883`)
* **Penyimpanan:** InfluxDB 2.x (bucket utama: `udara_1m`)
* **Visualisasi & Alerting:** Grafana

## Struktur Repositori
```text
├── firmware/
│   ├── kodenode1.ino           # Firmware ESP32 Node 1 (MH-Z19C + DHT22 + NVS seq)
│   └── kodenode2.ino           # Firmware ESP32 Node 2 (MQ-135 + DHT22 + NVS seq)
├── backend/
│   ├── mqtt_to_influx.py       # Subscriber wildcard + validasi anti-replay (seq)
│   └── node3_virtual.py        # Simulator Node 3 virtual
├── experiments/
│   ├── e1_beban_jaringan.py    # Eksperimen E1: Agregasi & ukuran payload
│   ├── e2_kardinalitas.py      # Eksperimen E2: Uji kardinalitas tag 1.000 node
│   └── e3_retention_query.py   # Eksperimen E3: Estimasi retention & benchmark query
├── docs/                       # Screenshot bukti uji keamanan & konfigurasi
└── README.md
```
Cara Menjalankan Sistem
1. Jalankan InfluxDB & Grafana
Jalankan server InfluxDB lokal melalui terminal/PowerShell:

PowerShell
C:\influxdb\influxd.exe
Pastikan bucket udara_1m (serta uji_e2_benar dan uji_e2_keliru untuk E2) sudah dibuat di dashboard InfluxDB (http://localhost:8086), dan layanan Grafana sudah aktif.

2. Jalankan Backend (mqtt_to_influx.py)
Buka terminal baru pada direktori proyek, lalu jalankan:

PowerShell
python mqtt_to_influx.py
Backend akan berlangganan ke wildcard kampus/gedungFTI/+/+/udara, memvalidasi nomor urut seq (anti-replay), lalu menyimpan data yang valid ke InfluxDB.

3. Upload Firmware ESP32 (Node 1 & Node 2)
Buka kodenode1.ino (Node 1 — MH-Z19C) atau kodenode2.ino (Node 2 — MQ-135) di Arduino IDE.

Sesuaikan nilai WIFI_SSID, WIFI_PASS, MQTT_BROKER, MQTT_USER, dan MQTT_PASS.

Upload ke masing-masing board ESP32 dan pantau Serial Monitor pada baud rate 115200.

Untuk mengubah lokasi/topik node melalui memori NVS tanpa upload ulang firmware, kirim perintah berikut melalui Serial Monitor:

Plaintext
SET|gedungFTI|lt3|labBARU
4. Jalankan Node 3 Virtual
Untuk mensimulasikan node ketiga (labTKTI), buka terminal baru dan jalankan:

PowerShell
python node3_virtual.py
Menjalankan Eksperimen Utama (E1–E3)
Pastikan InfluxDB lokal sedang berjalan (untuk E2 dan E3), lalu jalankan skrip secara berurutan:

PowerShell
python e1_beban_jaringan.py
python e2_kardinalitas.py
python e3_retention_query.py
Ringkasan Hasil Eksperimen
E1 (Beban Jaringan): Agregasi 1 menit menurunkan jumlah pesan dari 8.640 menjadi 1.440 pesan/hari (83,3%). Proyeksi 1.000 node/hari turun dari 0,83 GB (mentah 10s JSON) menjadi 0,27 GB (agregat 1m JSON) dan 0,11 GB (agregat 1m ringkas).

E2 (Kardinalitas 1.000 Node): Skema tag benar menghasilkan 1.000 series (waktu tulis 0,39 dtk), sedangkan tag keliru (msg_id) melonjak 10,0× menjadi 10.000 series (waktu tulis 0,41 dtk).

E3 (Retention & Query): Downsampling bertingkat menghemat penyimpanan 1 tahun (1.000 node) sebesar 96,43% (105.262,76 MB → 3.753,09 MB). Median waktu query 7 hari (20 ulangan) adalah 11,60 ms (min 10,27 ms, max 31,78 ms).

Verifikasi Keamanan
Uji 1A (Autentikasi): Kredensial tidak valid ditolak broker (Bad User Name or Password).

Uji 1B (TLS Port 8883): Lalu lintas terenkripsi (TLSv1.3 Application Data) terverifikasi di Wireshark.

Uji 2 (ACL): node1 ditolak saat publish ke topik node2 (Not authorized).

Uji 3 (Anti-Replay): Pengiriman ulang seq=100 otomatis ditolak oleh mqtt_to_influx.py ([REPLAY DITOLAK]).
