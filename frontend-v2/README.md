# Traffic RAG Frontend V2

Frontend độc lập cho bản demo công khai tại `pl.tuanpq.com`.

## Phạm vi

- Không đăng nhập, không JWT, không Supabase.
- Mỗi tab trình duyệt có một `tab_id` riêng trong `sessionStorage`.
- Hội thoại dùng URL `/chat/<uuid>`.
- Backend lưu lịch sử mã hóa và tự hết hạn sau 7 ngày.
- Frontend tự tạo lại phiên bảo mật khi hết hạn hoặc mất kết nối tạm thời.
- Chỉ backend quản lý context hội thoại; frontend không gửi lại context tự dựng.

## Chạy local

```bash
npm install
npm run dev
```

Tạo `.env.local` từ `.env.example`, sau đó đổi API base nếu chạy backend local:

```env
VITE_TRAFFIC_RAG_API_BASE=http://127.0.0.1:8000
VITE_TRAFFIC_RAG_MOCK=false
```

## Kiểm tra

```bash
npm test
npm run lint
npm run build
```

## Deploy Vercel

- Root Directory: `frontend-v2`
- Build Command: `npm run build`
- Output Directory: `dist`
- Production API: `https://apipl.tuanpq.com`

Không đưa khóa Gemini, secret định danh, khóa mã hóa hoặc biến môi trường backend vào Vercel.
