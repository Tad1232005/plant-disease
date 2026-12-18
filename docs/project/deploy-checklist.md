# Checklist deploy (làm sau — ghi chú từ test LAN Oct 2026)

Test LAN nhanh vì BE + DB + model chung 1 máy, cùng mạng nội bộ.
Deploy free-tier sẽ chậm hơn, chuẩn bị các mục sau trước khi deploy.

## 1. Cold start (việc đầu tiên sẽ vấp)
- Free-tier (Render/Railway) tắt máy khi idle → request đầu mất 30–60s+ để bật lại.
- Axios FE timeout chỉ 20s (`api/client.js`) → rớt trước khi server tỉnh.
- Xử lý: ping giữ máy thức (cron gọi `/health/live` mỗi <15p) hoặc lên gói trả phí rẻ;
  đồng thời nâng `timeout` FE cho `POST /predict` lên ≥60s.

## 2. Tài nguyên server
- Inference 3 model (advanced) trên CPU share yếu hơn laptop dev nhiều;
  giữ `MAX_CONCURRENT_INFERENCES=1` hoặc tăng nếu RAM cho phép, theo dõi OOM.
- Bundle JS ~470KB + ảnh upload đều đi internet — đo lại tốc độ sau khi lên server.

## 3. Dữ liệu và file (free-tier disk mất khi restart)
- Postgres host riêng (Supabase/Neon/Railway): chạy `alembic upgrade head` + seed
  (`scripts/seed_week2.py`), đổi `POSTGRES_*` trong `.env` production.
- Uploads (`UPLOAD_DIR`): dùng disk persistent hoặc object storage, không để local container.
- Copy 3 `model.pt` + `ood_threshold.json` lên `app/ml_assets/models/` rồi mới seed
  (seed verify sha256/manifest, thiếu là fail).

## 4. Config production
- `APP_ENV=production`, `SECRET_KEY` ≥ 32 bytes tự sinh, `COOKIE_SECURE=true`,
  origin HTTPS trong `CORS_ORIGINS` + `PUBLIC_API_ORIGIN` (config tự validate, sai là crash lúc start).
- FE/Admin build với `VITE_API_URL` trỏ domain BE production (bake lúc build, đổi là rebuild).
- `SECRET_KEY`, `POSTGRES_PASSWORD` qua biến môi trường của host, không commit.

## 5. Thứ tự deploy gợi ý
1. DB Postgres → migrate + seed thử. 2. BE lên trước, check `/health/ready` + 1 predict thật.
3. FE/Admin build với URL production → deploy Vercel/Netlify. 4. Test E2E đủ 5 role.
5. Bật CI required checks (đã có workflow) trước khi merge code deploy.
