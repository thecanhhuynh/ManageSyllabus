# Bộ Kiểm Thử Hiệu Năng SSE (k6 + `xk6-sse` + Prometheus/Grafana)

## 1. Chuẩn bị môi trường (SUT + Monitoring)

### Bước 1: Khởi chạy Redis & Monitoring Stack (Prometheus, Grafana, Redis Exporter, cAdvisor)
```powershell
docker compose up -d redis
docker compose -f infra/docker-compose.monitoring.yml up -d
```
- **Prometheus:** http://localhost:9090
- **Grafana:** http://localhost:3001 (tài khoản `admin` / `admin`, mở sẵn dashboard **ManageSyllabus - SSE Performance & Resource Monitoring**)

### Bước 2: Khởi chạy Django bằng ASGI Uvicorn (KHÔNG dùng `manage.py runserver`)
```powershell
cd syllabusapis\syllabusapp
.\.venv\Scripts\uvicorn.exe syllabusapp.asgi:application --host 0.0.0.0 --port 8000
```
Kiểm tra endpoint metrics nội bộ: http://localhost:8000/metrics/

### Bước 3: Tạo OAuth2 Tokens cho Virtual Users (VUs)
```powershell
cd syllabusapis\syllabusapp
.\.venv\Scripts\python.exe manage.py seed_sse_perf_tokens --count 500 --output ..\..\infra\perf-tests\sse\scripts\tokens.json
```

### Bước 4: Build Docker Image `k6` tích hợp `xk6-sse` (chỉ cần chạy 1 lần)
```powershell
docker build -f infra/perf-tests/sse/Dockerfile.k6 -t managesyllabus-k6-sse infra/perf-tests/sse
```

---

## 2. Chạy Các Kịch Bản Kiểm Thử

> Thêm `-e SMOKE=1` để chạy nhanh (~30 giây) kiểm tra kịch bản trước khi chạy full load.
> Thêm `--out experimental-prometheus-rw` để đẩy trực tiếp metrics của k6 lên Prometheus/Grafana.

### Kịch bản 1: Baseline & Target Load (100 → 300 → 500 SSE clients)
```powershell
docker run --rm -i --add-host=host.docker.internal:host-gateway `
  -v "${PWD}/infra/perf-tests/sse/scripts:/scripts:ro" `
  -e BASE_URL=http://host.docker.internal:8000 `
  -e K6_PROMETHEUS_RW_SERVER_URL=http://host.docker.internal:9090/api/v1/write `
  managesyllabus-k6-sse run --out experimental-prometheus-rw /scripts/01_load_baseline.js
```

### Kịch bản 2: Broadcast Fan-out E2E Latency (Không bị Clock Skew)
Đo `t_received - t_triggered` bằng cùng đồng hồ trên Load Generator + đo riêng `sse_server_trigger_latency_ms` và kiểm tra tỷ lệ nhận sự kiện theo `event_id`:
```powershell
docker run --rm -i --add-host=host.docker.internal:host-gateway `
  -v "${PWD}/infra/perf-tests/sse/scripts:/scripts:ro" `
  -e BASE_URL=http://host.docker.internal:8000 `
  -e SUBSCRIBER_VUS=200 `
  -e K6_PROMETHEUS_RW_SERVER_URL=http://host.docker.internal:9090/api/v1/write `
  managesyllabus-k6-sse run --out experimental-prometheus-rw /scripts/02_broadcast_latency.js
```

### Kịch bản 3: Stepped Stress Test & Reconnect Storm
```powershell
docker run --rm -i --add-host=host.docker.internal:host-gateway `
  -v "${PWD}/infra/perf-tests/sse/scripts:/scripts:ro" `
  -e BASE_URL=http://host.docker.internal:8000 `
  -e K6_PROMETHEUS_RW_SERVER_URL=http://host.docker.internal:9090/api/v1/write `
  managesyllabus-k6-sse run --out experimental-prometheus-rw /scripts/03_stress_reconnect_storm.js
```

### Kịch bản 4: Soak / Endurance Test (4 giờ, 300 VUs, kiểm tra Leak)
```powershell
docker run --rm -i --add-host=host.docker.internal:host-gateway `
  -v "${PWD}/infra/perf-tests/sse/scripts:/scripts:ro" `
  -e BASE_URL=http://host.docker.internal:8000 `
  -e SOAK_VUS=300 -e SOAK_DURATION=4h `
  -e K6_PROMETHEUS_RW_SERVER_URL=http://host.docker.internal:9090/api/v1/write `
  managesyllabus-k6-sse run --out experimental-prometheus-rw /scripts/04_soak_endurance.js
```

---

## 3. Dọn Dẹp Dữ Liệu Test Sau Khi Chạy
```powershell
cd syllabusapis\syllabusapp
.\.venv\Scripts\python.exe manage.py seed_sse_perf_tokens --cleanup
```

---

## 4. Ngưỡng SLA Đánh Giá (PASS/FAIL)
| Metric | Ngưỡng PASS |
|---|---|
| Connection Setup Time (P95 / P99) | `< 500 ms` / `< 1000 ms` |
| E2E Event Delivery Latency (P50 / P95 / P99) | `< 250 ms` / `< 500 ms` / `< 1000 ms` |
| Event Delivery Rate | `>= 99.9%` (Drop rate `< 0.1%`) |
| Connection Error Rate | `< 0.5%` |
| Active SSE Connections sau Ramp-down | Về đúng `0` trên Grafana (`sse_active_connections`) |
