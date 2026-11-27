# Day 14 Lab - Mission Answers

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found

Đối chiếu trực tiếp `01-localhost-vs-production/develop/app.py` với bản `production/`:

1. **Hardcode thông tin nhạy cảm:** khai báo API key mẫu và URL database chứa credentials ngay trong source ([app.py:17](01-localhost-vs-production/develop/app.py#L17), dòng 17–18). Đổi môi trường phải sửa code; credentials có thể lọt vào lịch sử Git. Không chép lại các giá trị này vào bài nộp.
2. **Config cố định:** `DEBUG = True`, `MAX_TOKENS = 500` ([app.py:21](01-localhost-vs-production/develop/app.py#L21), dòng 21–22); thiếu cấu hình tập trung và validation. Riêng `DEBUG` chưa được nối vào `FastAPI(debug=...)`, còn `MAX_TOKENS` chưa được truyền vào lời gọi mock.
3. **Log làm lộ dữ liệu:** dùng `print()` ghi nguyên câu hỏi, API key và câu trả lời ([app.py:33](01-localhost-vs-production/develop/app.py#L33), dòng 33–38). Không có level/thời gian/field có cấu trúc; dòng 34 đưa key vào log.
4. **Thiếu health/readiness endpoint:** chỉ khai báo `/` và `/ask` ([app.py:25](01-localhost-vs-production/develop/app.py#L25), dòng 25–39; ghi chú dòng 42–43). Platform không có probe chuyên dụng để phân biệt process còn sống và app sẵn sàng nhận tải.
5. **Bind vào localhost:** `host="localhost"` ([app.py:51](01-localhost-vs-production/develop/app.py#L51)) chỉ nhận kết nối loopback, không phục vụ được traffic từ bên ngoài container như khi bind `0.0.0.0`.
6. **Port cố định:** `port=8000` ([app.py:52](01-localhost-vs-production/develop/app.py#L52)), không đọc `PORT` do cloud inject.
7. **Bật reload khi chạy:** `reload=True` ([app.py:53](01-localhost-vs-production/develop/app.py#L53)) dành cho phát triển, thêm process theo dõi file và nguy cơ restart ngoài ý muốn.
8. **Thiếu lifecycle cleanup của ứng dụng:** không có lifespan startup/shutdown hoặc logic đóng tài nguyên trong toàn bộ file dòng 13–54. Điều này không có nghĩa Uvicorn hoàn toàn không hỗ trợ graceful shutdown; phần còn thiếu là quản lý tài nguyên riêng của app.

### Exercise 1.2: Chạy basic version

Đọc code cho thấy phiên bản basic chưa production-ready vì các vấn đề trên. Có một khác biệt với lệnh mẫu trong lab: `ask_agent(question: str)` ở [app.py:31](01-localhost-vs-production/develop/app.py#L31) nhận **query parameter**, không phải JSON body. Lệnh phù hợp với code hiện tại là:

```bash
curl -X POST "http://localhost:8000/ask?question=Hello"
```

Chỉ gửi `{"question":"Hello"}` trong body sẽ thiếu query parameter và nhận 422. Đây là kết luận từ source, chưa phải kết quả chạy HTTP trong ticket này.

### Exercise 1.3: Comparison table

| Feature | Develop | Production | Why Important? |
|---------|---------|------------|----------------|
| Config | Key/database URL, debug và token limit viết trong source; host/port/reload cố định (`develop/app.py:17–22,49–53`). | `Settings` đọc env cho host, port, debug, model, key, origins; yêu cầu `AGENT_API_KEY` khi `ENVIRONMENT=production` (`production/config.py:17–45`). `uvicorn.run` dùng settings (`production/app.py:194–198`). | Một source dùng cho nhiều môi trường; cloud chọn port; tránh đưa secret vào code và phát hiện sớm config thiếu. |
| Health check | Không có `/health` hoặc `/ready` (`develop/app.py:25–43`). | `/health` trả trạng thái, uptime, version, timestamp; `/ready` trả 503 nếu `is_ready=False` (`production/app.py:135–161`). | Liveness hỗ trợ giám sát/restart; readiness giúp load balancer chỉ chuyển request khi app sẵn sàng. Bản này dùng cờ lifecycle, chưa kiểm tra database hoặc tình trạng quá tải thật. |
| Logging | `print()` cả key và nội dung request/response (`develop/app.py:33–38`). | Dùng `logging`, level theo debug, format hướng JSON và event với độ dài dữ liệu thay cho secret (`production/app.py:27–32,110–122`). | Dễ lọc, tổng hợp và điều tra sự cố; giảm lộ dữ liệu. Tuy nhiên format hiện tại chưa bảo đảm mọi dòng là JSON hợp lệ, xem ghi chú bên dưới. |
| Shutdown | Không có cleanup của app; phần dừng server dựa vào Uvicorn (`develop/app.py:13–54`). | Lifespan đặt readiness false rồi chạy cleanup mô phỏng; có handler SIGTERM ghi log (`production/app.py:39–67,180–189`). | Hỗ trợ đóng kết nối và triển khai/restart ít gián đoạn; Uvicorn chịu trách nhiệm chờ request đang xử lý trong giới hạn timeout. |

**Giới hạn quan sát được trong bản production:**

- Format ở `production/app.py:30` chèn `%(message)s` trực tiếp vào chuỗi JSON. Các lệnh `logger.info(json.dumps(...))` có dấu ngoặc kép không được escape cho lớp JSON ngoài, nên chưa thể coi đây là structured logging hợp lệ cho mọi dòng. Cần formatter serialize toàn bộ record một lần.
- Handler SIGTERM ở `production/app.py:180–189` chỉ ghi log, không gọi handler trước đó hoặc yêu cầu server thoát. Hành vi thực tế còn phụ thuộc handler mà Uvicorn cài khi chạy; không thể lấy riêng đoạn này làm bằng chứng đã drain request thành công. `time.sleep(0.1)` cũng chỉ mô phỏng cleanup, không chứng minh chờ hết request.
- `Settings` kiểm tra key tồn tại nhưng `/ask` chưa xác thực key; config validation không đồng nghĩa API đã có authentication.

## Part 2: Docker

### Exercise 2.1: Dockerfile questions

1. **Base image:** bản develop dùng `python:3.11` ([Dockerfile:8](02-docker/develop/Dockerfile#L8)). Bản production dùng `python:3.11-slim` cho cả `builder` và `runtime` ([Dockerfile:16](02-docker/production/Dockerfile#L16), dòng 16, 36). Đây là các tag trong source, không phải kích thước đã đo.
2. **Working directory:** `/app` (`develop/Dockerfile:11`; `production/Dockerfile:18,42`). Đây là thư mục làm việc trong container cho các lệnh tiếp theo và nơi copy source; khác với build context trên máy host. Cả hai Dockerfile Python dùng đường dẫn `COPY` tính từ **repo root**, nên phải build với context `.` tại repo root.
3. **Vì sao COPY requirements trước:** develop copy requirements ở dòng 14, cài pip ở dòng 17, rồi mới copy app/utils ở dòng 20–24. Khi chỉ đổi source và requirements không đổi, Docker có thể dùng lại layer cài dependencies. Nếu copy toàn bộ source trước pip, thay đổi source sẽ làm mất cache bước cài dependencies. `--no-cache-dir` tắt cache tải package của pip, không tắt Docker layer cache. Production áp dụng cùng nguyên tắc ở dòng 28–29 và 48–52.
4. **CMD vs ENTRYPOINT:** `CMD` cung cấp lệnh/đối số mặc định, dễ thay bằng lệnh sau tên image trong `docker run`; `ENTRYPOINT` chọn executable chính, còn các đối số chạy thường được nối vào executable đó. Nếu kết hợp exec-form `ENTRYPOINT` và `CMD`, `CMD` là bộ đối số mặc định; `--entrypoint` có thể thay executable. Hai Dockerfile Python ở đây chỉ khai báo `CMD` (develop dòng 30: `python app.py`; production dòng 72: `uvicorn main:app ... --workers 2`), không khai báo `ENTRYPOINT` riêng. Exec-form tránh thêm shell trung gian, giúp tiến trình chính nhận signal trực tiếp.

**Đối chiếu `02-docker/layer-order/`:**

| File | Thứ tự thật trong source | Khi sửa `main.go` |
|------|-------------------------|-------------------|
| `Dockerfile:15–18` | `COPY . .` → `go build` | COPY và build phải chạy lại khi nội dung đầu vào đổi. |
| `Dockerfile.deps-first:5–11` | COPY `go.mod` → `go mod download` → COPY `main.go` → build | Layer tải dependencies có thể dùng lại nếu `go.mod` không đổi; copy source và build chạy lại. |
| `Dockerfile.source-first:5–9` | COPY `go.mod` → COPY `main.go` → build | Build chạy lại. File thực tế **không có** lệnh `go mod download` riêng, dù sơ đồ trong README mô tả có lệnh đó. |

Đây là phân tích cache từ thứ tự lệnh, chưa đo thời gian build hoặc quan sát output `CACHED` do Docker engine chưa chạy.

### Exercise 2.2: Build và run

Các lệnh build đúng context, chạy từ repo root:

```bash
docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .
docker build -f 02-docker/production/Dockerfile -t my-agent:advanced .
docker run --rm -p 8000:8000 my-agent:develop
```

Kiểm tra develop bằng `curl http://localhost:8000/health` và `curl -X POST "http://localhost:8000/ask?question=What%20is%20Docker"`: `02-docker/develop/app.py` cũng khai báo `question: str` là query parameter. Chưa xác nhận build/run thành công trong ticket này.

### Exercise 2.3: Image size comparison

**Stage 1 — builder:** `production/Dockerfile:16–29` dùng Python slim, cài `gcc` và `libpq-dev`, rồi `pip install --user` vào `/root/.local`.

**Stage 2 — runtime:** `production/Dockerfile:36–72` bắt đầu từ Python slim mới, tạo `appuser`, copy packages từ builder vào `/home/appuser/.local`, copy `main.py` và mock utils, chuyển sang non-root, đặt PATH/PYTHONPATH, thêm HEALTHCHECK rồi chạy hai Uvicorn worker.

**Vì sao dự kiến nhỏ hơn:** runtime không kế thừa layer cài compiler/header của builder; chỉ nhận các artifact cần chạy. Việc đổi từ Python full sang slim cũng góp phần giảm kích thước, nên chênh lệch Python không chỉ đến từ multi-stage. Cả hai requirements hiện đều chứa cùng hai dependency trực tiếp FastAPI và Uvicorn. Mục tiêu `< 500 MB` trong comment chưa phải kết quả kiểm chứng.

**Ví dụ Go trong `02-docker/multi-stages/`:** single-stage giữ toàn bộ `golang:1.22` cùng source/compiler (`Dockerfile:10–22`); multi-stage build binary với `CGO_ENABLED=0`, rồi chuyển sang `alpine:3.19`, tạo non-root user và chỉ copy binary `myapp` (`Dockerfile-multistage:5–37`). Runtime không chứa Go toolchain từ builder; Alpine vẫn có package manager của base image. Các con số ước lượng trong README không được dùng thay số đo.

**Bảng chờ đo — ticket 04 bổ sung, không có giá trị kích thước đã đo:**

| Phép so sánh | Image / đại lượng | Kết quả | Trạng thái |
|-------------|-------------------|---------|------------|
| Python develop | `my-agent:develop` | TODO-MEASURE MB | Chưa build/inspect được |
| Python production | `my-agent:advanced` | TODO-MEASURE MB | Chưa build/inspect được |
| Python giảm kích thước | `(develop - production) / develop × 100` | TODO-MEASURE % | Chờ hai số đo Python |
| Go single-stage | `myapp-single` | TODO-MEASURE MB | Chưa build/inspect được |
| Go multi-stage | `myapp-multi` | TODO-MEASURE MB | Chưa build/inspect được |
| Go giảm kích thước | `(single - multi) / single × 100` | TODO-MEASURE % | Chờ hai số đo Go |

Ngày kiểm tra 2026-11-27: chạy `docker info --format '{{.ServerVersion}}'` trả exit code 1, không kết nối được pipe `dockerDesktopLinuxEngine` vì không tìm thấy pipe. Vì vậy chưa có số đo MB, phần trăm giảm, hay bằng chứng chạy container; không suy diễn từ comment/README.

Sau khi engine hoạt động, ticket 04 có thể dùng các lệnh sau từ repo root (đây là hướng dẫn đo, chưa phải lệnh đã chạy thành công):

```bash
docker build -f 02-docker/develop/Dockerfile -t my-agent:develop .
docker build -f 02-docker/production/Dockerfile -t my-agent:advanced .
docker image inspect my-agent:develop my-agent:advanced --format '{{.RepoTags}} {{.Size}}'
docker build -f 02-docker/multi-stages/Dockerfile -t myapp-single 02-docker/multi-stages
docker build -f 02-docker/multi-stages/Dockerfile-multistage -t myapp-multi 02-docker/multi-stages
docker image inspect myapp-single myapp-multi --format '{{.RepoTags}} {{.Size}}'
```

`.Size` trả bytes: dùng MB thập phân = bytes / 1.000.000 cho tất cả image, rồi tính phần trăm từ bytes chưa làm tròn. Ghi cùng platform/architecture để so sánh nhất quán. Nếu build hoặc health test thất bại, giữ trạng thái chưa xác minh thay vì báo đạt.

### Exercise 2.4: Docker Compose stack

Sơ đồ từ cấu hình, chưa phải topology đã chạy:

```mermaid
flowchart LR
    Client -->|HTTP :80| Nginx
    Nginx -->|agent:8000| Agent
    Agent -.->|REDIS_URL, cấu hình| Redis[Redis :6379]
    Agent -.->|QDRANT_URL, cấu hình| Qdrant[Qdrant :6333]
```

Compose khai báo bốn service `agent`, `redis`, `qdrant`, `nginx` trên network bridge `internal`; Redis/Qdrant có volume riêng (`production/docker-compose.yml:22–114`). Agent chờ Redis/Qdrant healthy và nhận URL qua DNS service name; Nginx proxy sang `agent:8000` (`production/nginx/nginx.conf:14–15,42–62`). `main.py` hiện chỉ gọi mock LLM, chưa sử dụng các URL Redis/Qdrant, nên hai mũi tên nét đứt biểu diễn cấu hình dự kiến.

Comment nói “2 replicas”, nhưng Compose không khai báo replicas; Dockerfile chạy **hai worker trong một container**, khác với hai container. Port 443 được publish nhưng Nginx chỉ `listen 80`, nên chưa có HTTPS hoạt động. HEALTHCHECK đánh dấu healthy/unhealthy; Docker không tự restart chỉ vì unhealthy như comment trong Dockerfile mô tả. `restart: unless-stopped` xử lý việc process/container thoát, không thay thế cơ chế xử lý health failure. File `.env.local` là đầu vào cấu hình cần có trước khi chạy Compose; chưa xác nhận stack khởi động thành công.

<!-- Parts 3-6 appended by ticket 06 -->
