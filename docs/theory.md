# Jawaban defence

## 1. RED dan USE

RED berarti Rate, Errors, Duration. Praktik ini mengukur jumlah request per detik, proporsi 5xx, dan distribusi latency aplikasi. USE berarti Utilization, Saturation, Errors pada sumber daya seperti CPU, memori, disk dan network. Pada Track A, kube-prometheus-stack memasang node-exporter untuk metrik host dan kube-state-metrics untuk state Kubernetes. Saturation CPU misalnya run queue atau throttling, bukan sekadar CPU utilisation. Track B ini berfokus pada RED dan belum memasang node-exporter.

## 2. Counter, rate, dan restart

http_requests_total adalah akumulasi sejak proses dimulai; nilai 10.000 sendiri tidak menyatakan beban saat ini. rate(counter[1m]) memperkirakan kenaikan per detik dalam window satu menit dan menyesuaikan reset counter saat proses restart. rate perlu setidaknya dua sampel dan tidak dapat mengembalikan request yang tidak pernah terscrape. Untuk banyak pod, hitung rate per series terlebih dahulu, lalu sum; sum sebelum rate dapat menyembunyikan reset.

## 3. Error-ratio query

Numerator menjumlahkan rate semua request berstatus 5xx untuk job lab14-app; denominator menjumlahkan rate semua request job tersebut. Hasil 0.1 berarti 10%, tanpa satuan. Rasio membedakan satu error dari sepuluh request (10%) dengan satu error dari seribu request (0.1%). Sebelum 5xx pertama, child counter status 503 belum ada, sehingga numerator kosong, bukan otomatis nol. Window tanpa traffic dapat menghasilkan NaN atau series kosong; alert tambahan rate >0.5 mencegah paging pada traffic yang terlalu kecil.

## 4. Histogram dan p95

rate(bucket[1m]) menghitung laju sampel di setiap cumulative bucket. sum by (le) mempertahankan batas bucket sambil menggabungkan seluruh instance. histogram_quantile(0.95, ...) memperkirakan nilai yang mencakup 95% pengamatan. Rata-rata p95 per pod bukan p95 seluruh request: pod dapat memiliki traffic dan distribusi yang sangat berbeda. Bucket menentukan ketelitian interpolasi. Dengan batas 0.5 dan 0.75 detik, hasil dekat threshold 0.5 tetap merupakan estimasi. alert_p95_ms harus dikonversi menjadi detik saat dibandingkan dengan histogram ini; 500 ms = 0.5 s. Untuk ketelitian lebih tinggi dekat target, tambahkan bucket di sekitar threshold.

## 5. for: 1m dan jeda notifikasi

Ekspresi yang mulai true membuat alert pending. Ia harus tetap true untuk label set yang sama selama satu menit sebelum firing. Jika false, timer pending di-reset. Selain for, ada penundaan sampai scrape berikutnya (5s), evaluasi rule berikutnya (5s), pengaruh rolling window 1m, pengiriman ke Alertmanager, dan group_wait 10s. Notifikasi pembaruan dapat menunggu group_interval 1m. Pending dan firing diputuskan Prometheus; waktu webhook datang bukan waktu awal error.

## 6. Prometheus dan Alertmanager

Prometheus scrape, menyimpan series, menghitung query/rule dan menentukan firing. Alertmanager merutekan, mengelompokkan, menduplikasi, serta menekan notifikasi. Grouping menggabungkan alert dengan label group_by yang sama. Inhibition menekan symptom saat source alert yang terkait firing, misalnya AppDown menekan HighLatencyP95 dengan job sama. Silence adalah penekanan manual berdasarkan matcher dan jangka waktu, misalnya maintenance. Keduanya tidak mengubah alert firing di Prometheus. send_resolved: true meminta notifikasi saat alert pulih.

## 7. Discovery Track A

Walaupun implementasi lokal ini Track B, alur Track A adalah: operator memilih ServiceMonitor; ServiceMonitor memilih Service; Service memilih pod. ServiceMonitor selector harus cocok dengan label Service; endpoint port harus sama dengan nama port Service (http); selector Service harus cocok dengan label pod. Metadata release: monitoring harus cocok dengan serviceMonitorSelector pada Prometheus milik Helm release monitoring; namespace selector juga harus mengizinkan namespace lab14. Label release yang sama pada PrometheusRule membuat rule ditemukan. Track B memakai static target lab14-app:8000 di prometheus.yml.

## 8. request_id dan cardinality

Setiap request memiliki ID hampir unik. Memakainya sebagai label Loki akan membentuk stream berjumlah sangat besar, membebani index, dan menghilangkan manfaat label kecil yang stabil. Pada Prometheus, cardinality tinggi juga membuat terlalu banyak time series. Simpan request_id sebagai field JSON, gunakan label stabil service/project untuk memilih stream, lalu parse/filter pada query. Cara follow: ambil X-Request-ID atau salin ID pada log 503, lalu jalankan {service="lab14-app"} | json | __error__="" | request_id="ID". Kasus 503 memiliki satu pesan error dan satu summary request.

## 9. Dashboard as code

Sumber dashboard adalah dashboards/lab14.json, UID lab14-red. File provisioning memberitahu Grafana untuk membaca folder itu setiap 10 detik. Container Grafana yang dihapus/dibuat ulang akan memuat datasource dan dashboard dari file yang sama. Volume grafana-data menyimpan state lain, tetapi sumber dashboard tetap JSON. Perubahan hanya di UI dapat ditolak atau hilang saat provisioning berikutnya; ubah atau export JSON lalu commit. Password berada di .env lokal yang diabaikan Git.

## 10. Penggunaan ulang untuk final project

Dokumen praktik menyebut pola campus-app: RED metrics dengan method/route/status, ServiceMonitor, PrometheusRule, dashboard sebagai ConfigMap, Loki/Alloy, alert yang diuji, runbook, dan pelacakan satu request_id. File yang dapat dipakai ulang adalah instrumentasi app, queries, dashboard JSON, alert/recording rules, dua runbook dan config Loki/Alloy. Untuk Kubernetes, adaptasikan konfigurasi Compose ke Helm values, PrometheusRule, ServiceMonitor dan dashboard ConfigMap sebagaimana Track A. Rubrik final project terpisah tidak diberikan, sehingga persyaratan persis di baris rubrik tersebut perlu dibandingkan dengan dokumen final project, bukan diasumsikan dari praktik ini.

# Stretch: silence untuk maintenance

Pilihan stretch yang disiapkan adalah silence 15 menit, bukan SLO atau USE tambahan.

```sh
docker compose exec alertmanager amtool --alertmanager.url=http://localhost:9093 silence add alertname=AppDown --duration=15m --comment="planned restart" --author=local-student
docker compose exec alertmanager amtool --alertmanager.url=http://localhost:9093 silence query
```

Catat ID silence dari output. Saat app dihentikan, AppDown tetap dapat pending/firing di Prometheus tetapi notifikasi Alertmanager ditahan sampai silence berakhir atau dihapus:

```sh
docker compose exec alertmanager amtool --alertmanager.url=http://localhost:9093 silence expire SILENCE_ID
```

Jangan aktifkan silence sebelum demonstrasi FIRING AppDown utama, karena akan menghilangkan notifikasi yang diperlukan. Status eksekusi stretch harus dilihat pada laporan; perintah ini sendiri bukan bukti bahwa eksperimen sudah dijalankan.

Tambahan konsep SLO: target 99% memberi budget error 1%. Ambang 14.4 kali budget = 14.4% error. Rasio 20% melewati ambang, sedangkan 5% tidak, jika kedua window 5m dan 1h benar-benar menunjukkan rasio tersebut. Setelah perubahan mendadak, window 1h belum tentu langsung melewati ambang. Ini contoh burn rate, bukan pembuktian SLO yang telah diuji.
