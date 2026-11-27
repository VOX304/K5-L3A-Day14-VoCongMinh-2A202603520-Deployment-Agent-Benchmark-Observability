# Deployment Information — Production AI Agent

> **LƯU Ý QUAN TRỌNG (Dành cho người triển khai):**  
> URL dưới đây là **placeholder**. Sau khi deploy lên Railway / Render / Cloud Run thành công, hãy thay thế placeholder bằng URL thực tế do platform cấp (ví dụ: `https://ai-agent-production-xxxx.up.railway.app`).

## Public URL
`https://ai-agent-placeholder.up.railway.app`

*(Placeholder rõ ràng: Cần thay bằng URL thật sau khi chạy `railway up` / tạo domain)*

## Platform
- **Hosting Platform:** Railway
- **Runtime:** Docker (Multi-stage build, Python 3.11-slim, Non-root user)
- **Database / Cache:** Railway Redis (Redis 7)

---

## Test Commands (Kiểm tra dịch vụ sau khi deploy)

### 1. Health Check (Liveness Probe)
Kiểm tra agent process còn sống (luôn trả HTTP 200 kể cả khi Redis chưa sẵn sàng):
```bash
curl -sS https://ai-agent-placeholder.up.railway.app/health
```
**Expected Response:**
```json
{"status":"ok"}
```
*(HTTP Status: `200 OK`)*

---

### 2. Readiness Check (Startup / Traffic Probe)
Kiểm tra agent đã sẵn sàng nhận traffic (kết nối Redis thành công):
```bash
curl -sS https://ai-agent-placeholder.up.railway.app/ready
```
**Expected Response:**
```json
{"status":"ready"}
```
*(HTTP Status: `200 OK`; nếu mất kết nối Redis sẽ trả `503 Service Unavailable`)*

---

### 3. API Test — Thiếu hoặc sai API Key (Authentication Guard)
Gọi endpoint `/ask` không truyền hoặc truyền sai `X-API-Key`:
```bash
curl -sS -i -X POST https://ai-agent-placeholder.up.railway.app/ask \
  -H "Content-Type: application/json" \
  -d '{"question": "What is containerization?"}'
```
**Expected Response:**
```http
HTTP/1.1 401 Unauthorized
content-type: application/json

{"detail":"Missing or invalid X-API-Key"}
```

---

### 4. API Test — Đầy đủ Authentication (Valid Request)
Gọi endpoint `/ask` với API Key hợp lệ:
```bash
curl -sS -X POST https://ai-agent-placeholder.up.railway.app/ask \
  -H "X-API-Key: YOUR_AGENT_API_KEY_HERE" \
  -H "Content-Type: application/json" \
  -d '{"question": "What is containerization?"}'
```
**Expected Response:**
```json
{
  "question": "What is containerization?",
  "answer": "Container là cách đóng gói app để chạy ở mọi nơi. Build once, run anywhere!"
}
```
*(HTTP Status: `200 OK`)*

---

### 5. Rate Limiting Test (Sliding Window 10 req/min)
Gửi liên tiếp >10 requests với cùng một API Key:
```bash
for i in {1..12}; do
  curl -sS -o /dev/null -w "Req $i: HTTP %{http_code}\n" \
    -X POST https://ai-agent-placeholder.up.railway.app/ask \
    -H "X-API-Key: YOUR_AGENT_API_KEY_HERE" \
    -H "Content-Type: application/json" \
    -d '{"question": "test"}'
done
```
**Expected Response:**
- 10 requests đầu: `HTTP 200`
- Request thứ 11 trở đi: `HTTP 429` kèm header `Retry-After: <seconds>`

---

## Environment Variables Configuration

Các biến môi trường cần thiết lập trên Railway Dashboard (Settings → Variables) hoặc qua Railway CLI:

| Biến | Giá trị mẫu / Mô tả | Secret? |
|------|---------------------|---------|
| `PORT` | Cấp tự động bởi Railway (mặc định 8000 trong container) | Không |
| `ENVIRONMENT` | `production` | Không |
| `AGENT_API_KEY` | Tạo chuỗi ngẫu nhiên bảo mật (vd: `railway_live_...`) | **Có** |
| `REDIS_URL` | Tham chiếu tới biến Redis nội bộ (`${{Redis.REDIS_URL}}`) | **Có** |
| `RATE_LIMIT_PER_MINUTE` | `10` | Không |
| `DAILY_BUDGET_USD` | `10.0` | Không |
| `MONTHLY_BUDGET_USD` | `100.0` | Không |

---

## Tự kiểm tra với checker script sau khi deploy
```bash
cd 06-lab-complete
python check_production_ready.py --public-url https://ai-agent-placeholder.up.railway.app
```
