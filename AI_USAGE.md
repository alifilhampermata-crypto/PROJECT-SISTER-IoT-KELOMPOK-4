# Pengungkapan Penggunaan AI (AI Usage)


| Tanggal | Alat AI | Keperluan / Bentuk Bantuan | Berkas / Bagian Terdampak |
| :--- | :--- | :--- | :--- |
|17-19 Desember 2026 | Gemini | Panduan langkah pengerjaan proyek secara keseluruhan (tahapan integrasi sistem, persiapan demo, dan pemenuhan luaran wajib) | Alur kerja, dokumentasi, dan perencanaan proyek (`README.md`) |
|17-19 Desember 2026 | Gemini | Penjelasan konsep dan fungsi konfigurasi kode Node 1, Node 2 (termasuk NVS & counter `seq`), dan Node 3 virtual | `firmware/node1_lkj/node1_lkj.ino`, `firmware/node2_digikom/kodenode2neww.ino`, `backend/node3_virtual.py` |
|20-23 Desember 2026 | Gemini | Penjelasan konsep dan fungsi konfigurasi InfluxDB (bucket `udara_1m`, manajemen data uji) serta Grafana (query Flux, variabel lokasi, dan ekspor JSON) | `backend/mqtt_to_influx.py`, `dashboard/grafana_dashboard.json`, konfigurasi InfluxDB & Grafana |
|20-24 Desember 2026 | Gemini | Penjelasan konsep dan fungsi konfigurasi broker EMQX Cloud (TLS 8883, autentikasi, aturan ACL per topik) serta pengujian dengan MQTTX | Konfigurasi EMQX Cloud (`node1`, `node2`, `node3`, `dashboard_reader`) & pengujian MQTTX |

