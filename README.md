# lab14-observability

Solusi lokal Assignment 6 / Practice 14, Track B (Docker Compose). Aplikasi Flask mengekspor RED metrics dan JSON logs. Prometheus menjalankan recording rules dan alert; Alertmanager mengirim notifikasi ke webhook; Grafana memuat dashboard dari JSON; Alloy mengirim log semua container proyek ini ke Loki.

Belum ada repository GitHub yang dibuat atau diunggah. Tautan `runbook_url` masih berupa path lokal, sesuai permintaan. Setelah repository tersedia, gunakan langkah GitHub di bawah.

## Menjalankan

Di Windows, gunakan Ubuntu WSL2 dengan integrasi Docker Desktop seperti ketentuan soal. PowerShell juga dapat menjalankan perintah Compose berikut. Pastikan Docker Desktop aktif. Di Ubuntu, gunakan `python3`; di Windows gunakan `python` atau `py`.

1. Buka terminal di folder proyek ini.
2. Jalankan `python3 scripts/init-env.py`. Password dibuat acak dalam `.env`; jangan unggah file itu.
3. Jalankan `docker compose config --quiet`.
4. Jalankan `docker compose up -d --build`.
5. Periksa `docker compose ps`: tujuh layanan harus Up.
6. Jalankan `python3 scripts/traffic.py` di terminal kedua. Biarkan berjalan saat eksperimen.

| Layanan | Alamat lokal |
|---|---|
| App / metrics | http://127.0.0.1:8000/metrics |
| Prometheus | http://127.0.0.1:9090 |
| Alertmanager | http://127.0.0.1:9093 |
| Grafana | http://127.0.0.1:3000/d/lab14-red |
| Loki readiness | http://127.0.0.1:3100/ready |
| Alloy | http://127.0.0.1:12345 |

Login Grafana: user `admin`, password dari `.env` (baca lokal dengan `cat .env` atau `Get-Content .env`). Jangan masukkan password ke laporan. Semua port dibatasi ke 127.0.0.1.

## Pemeriksaan konfigurasi

```sh
docker compose exec -T prometheus promtool check config /etc/prometheus/prometheus.yml
docker compose exec -T prometheus promtool check rules /etc/prometheus/rules.yml
docker compose exec -T alertmanager amtool check-config /etc/alertmanager/alertmanager.yml
docker compose exec -T alloy alloy validate /etc/alloy/config.alloy
docker compose run --rm --no-deps -v "$PWD/tests:/tests:ro" lab14-app python -m unittest discover -s /tests -v
```

Promtool harus menemukan enam rule: tiga recording rules dan tiga alert. Alloy validate yang sukses tidak menulis output. Di PowerShell, penulisan mount tes yang aman adalah `-v "${PWD}/tests:/tests:ro"`.

## Isi proyek

- `app/`: Flask, dependencies dan Dockerfile, berjalan sebagai appuser.
- `compose.yaml`: tujuh layanan, versi image mengikuti soal.
- `monitoring/`: Prometheus, alert rules, Alertmanager, Loki, Alloy, receiver webhook, provisioning Grafana.
- `dashboards/lab14.json`: enam panel, UID `lab14-red`, termasuk TODO 2 "p95 by route".
- `runbooks/`: high-error-rate, app-down, dan high-latency.
- `queries/`: query PromQL dan LogQL siap disalin.
- `docs/theory.md`: jawaban sepuluh pertanyaan defence dan satu stretch.
- `scripts/record-evidence.py`: eksperimen otomatis dengan penyimpanan bukti nyata.
- `evidence/`: hasil eksekusi lokal; tidak dimasukkan ke Git secara default.

## TODO yang telah diisi

TODO 1: `HighLatencyP95` memakai recording rule p95 > 0.5 detik selama 1m, `severity: ticket`, summary dengan `humanizeDuration`, dan runbook.
TODO 2: panel "p95 by route" memakai histogram_quantile dengan agregasi `sum by (route, le)`, satuan detik, legend `{{route}}`.

Perubahan kecil dari contoh: validasi parameter chaos, X-Request-ID juga pada /metrics, filter `msg="request"` untuk menghitung request tanpa menggandakan pesan database timeout, filter parser error dalam LogQL, volume persisten Grafana/Alloy/Alertmanager, dan inhibition dibatasi ke job yang sama. Tiga recording rules inti tetap mengikuti soal.

## Eksperimen manual dan screenshot

Biarkan traffic tetap berjalan. Di PowerShell, gunakan `curl.exe` bila `curl` adalah alias Invoke-WebRequest.

```sh
curl -s -X POST "http://127.0.0.1:8000/chaos?error_rate=0.1"
docker compose logs -f webhook
```

Pantau Prometheus Alerts: HighErrorRate pending lalu firing; tunggu webhook FIRING. Syarat traffic adalah >0.5 request/detik. Jika traffic terlalu rendah, error ratio tinggi tetap tidak memicu alert. Plot tiga query di `queries/promql.txt`, ambil screenshot dan jelaskan satuannya.

```sh
curl -s -X POST "http://127.0.0.1:8000/chaos?error_rate=0"
```

Tunggu alert inactive dan webhook RESOLVED. Lalu uji latency:

```sh
curl -s -X POST "http://127.0.0.1:8000/chaos?slow_ms=600"
```

Tunggu HighLatencyP95 pending, firing, dan webhook FIRING. Untuk membuktikan inhibition, stop app saat HighLatencyP95 masih firing:

```sh
docker compose stop lab14-app
```

Tunggu AppDown firing. Buka Alertmanager dan tampilkan inhibited alerts. HighLatencyP95 akan suppressed selama masih ada overlap. Bila symptom sudah hilang karena metrik stale, jelaskan kondisi tersebut; tidak boleh membuat screenshot palsu. HighErrorRate juga termasuk target inhibition, tetapi tidak akan ada untuk di-inhibit jika sudah pulih pada langkah sebelumnya.

```sh
docker compose start lab14-app
curl -s -X POST "http://127.0.0.1:8000/chaos?error_rate=0&slow_ms=0"
```

State chaos berada dalam memori sehingga restart app juga mengembalikannya ke default. Pastikan app kembali UP dan webhook menerima RESOLVED.

Di Grafana Explore pilih Loki, jalankan `queries/logql.txt`. Kirim request bertanda:

```sh
curl -si -H "X-Request-ID: demo-local-1" http://127.0.0.1:8000/api/orders
```

Cari `request_id="demo-local-1"`. Untuk kasus gagal, salin request_id dari baris 503: akan ada pesan "database timeout" dan summary request untuk ID yang sama.

Dashboard berasal dari `dashboards/lab14.json` dan datasource berasal dari provisioning. Edit JSON, lalu tunggu maksimal sekitar 10 detik. UID datasource harus `prometheus` dan `loki`. Unit p95 metrik adalah detik, sedangkan p95 log adalah milidetik.

## Eksperimen otomatis

```sh
python3 scripts/record-evidence.py
```

Script ini mengubah chaos, stop/start hanya layanan lab14-app, menjalankan traffic, dan menulis timeline UTC, state alert, notifikasi, hasil PromQL/LogQL ke `evidence/`. Durasi beberapa menit karena `for: 1m` dan rolling window. Jangan jalankan bersamaan dengan eksperimen manual atau traffic tambahan yang tidak diperlukan. Script menyimpan bukti API/command output; screenshot UI pada paket ini direkam terpisah. Jika menjalankan ulang, arsipkan evidence lama terlebih dahulu agar waktu tiap run tidak bercampur.

## GitHub, setelah repository Anda tersedia

```sh
python3 scripts/set-repo.py https://github.com/USERNAME/lab14-observability
git init -b main
git add .gitignore README.md app monitoring dashboards runbooks queries scripts tests docs compose.yaml
git status --short
git commit -m "Complete observability lab with RED metrics, alerts, dashboard and logs"
git remote add origin https://github.com/USERNAME/lab14-observability.git
git push -u origin main
```

Ganti USERNAME dan URL sesuai repository sebenarnya. Bila repo dibuat dengan README awal, clone repo tersebut lalu salin proyek ke dalamnya agar tidak terjadi konflik history. Sebelum commit, pastikan `.env` tidak ada dalam staging. Setelah URL runbook diubah:

```sh
curl -X POST http://127.0.0.1:9090/-/reload
```

Status GitHub dan pengumpulan Canvas sengaja belum diselesaikan pada tahap lokal ini.

## Berhenti

Hentikan traffic dengan Ctrl+C, lalu `docker compose stop` untuk menyimpan data dan `docker compose start` untuk melanjutkan. Gunakan `docker compose down` untuk menghapus container dan network. `docker compose down -v` juga menghapus data, hanya gunakan saat Anda memang ingin membersihkan hasil lab.
