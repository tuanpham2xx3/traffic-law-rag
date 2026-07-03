# Traffic RAG Frontend Vercel Deployment Checklist

Date: 2026-07-03

## Muc tieu

Deploy frontend tu private GitHub monorepo `GP` len Vercel:

- Git repository: `GP`
- Frontend directory: `frontend`
- Production frontend: `https://hoidapgiaothong.pqt69.site`
- Production API: `https://apihoidapgiaothong.pqt69.site`
- Operations host: `https://opshoidapgiaothong.pqt69.site`

Khong can tach `frontend` thanh repository rieng. Vercel se dung `frontend` lam Root Directory.

## Trang thai tong

- [ ] Hoan tat kiem tra source code
- [x] Day monorepo len private GitHub repository
- [x] Tao va cau hinh Vercel project
- [x] Cau hinh production environment variables
- [ ] Cau hinh custom domain va DNS
- [x] Deploy production frontend
- [ ] Hoan tat smoke test
- [ ] Xac nhan rollback procedure

## 1. Kiem tra source code

- [x] Xac nhan `GP` la Git repository root.
- [x] Xac nhan frontend nam tai `GP/frontend`.
- [ ] Kiem tra thay doi chua commit bang `git status`.
- [ ] Dam bao khong commit `.env.local` hoac file chua secret.
- [x] Dam bao frontend co SPA fallback cho cac route:
  - `/chat`
  - `/history`
  - `/chat/:id`
  - `/chat/:id/sources/:citationId`
- [x] Them `frontend/vercel.json`:

```json
{
  "rewrites": [
    {
      "source": "/(.*)",
      "destination": "/index.html"
    }
  ]
}
```

- [ ] Cai dependencies:

```powershell
cd frontend
npm ci
```

- [ ] Chay lint:

```powershell
npm run lint
```

- [ ] Chay unit/integration tests:

```powershell
npm test
```

- [x] Build production:

```powershell
npm run build
```

- [x] Xac nhan thu muc `frontend/dist` duoc tao thanh cong.

## 2. Tao private GitHub repository

- [x] Tao private repository tren GitHub: `tuanpham2xx3/GP_TRAFFIC_RAG_PHAMQUANGTUAN`.
- [x] Khong khoi tao them README hoac `.gitignore` neu local repository da co.
- [x] Them GitHub remote cho local repository.
- [x] Push production branch `main`.
- [x] Mo GitHub va xac nhan source da day du.
- [x] Loai thu muc log Playwright khoi Git.
- [ ] Xac nhan `.env.local`, credentials va secrets khong xuat hien trong repository.

Vi du lenh khi repository chua co remote:

```powershell
git remote add origin https://github.com/<owner>/<repo>.git
git push -u origin main
```

## 3. Tao Vercel project

- [x] Dang nhap Vercel bang tai khoan `tuanpham2xx3`.
- [ ] Cai dat hoac cap quyen Vercel GitHub App cho private repository `GP`.
- [x] Tao Vercel project `tuanpham2xx3s-projects/traffic-rag-frontend`.
- [ ] Ket noi project voi GitHub repository `GP`.
- [x] Cau hinh local project tu thu muc `frontend`:

| Setting | Value |
| --- | --- |
| Framework Preset | `Vite` |
| Root Directory | `frontend` |
| Install Command | `npm ci` |
| Build Command | `npm run build` |
| Output Directory | `dist` |
| Production Branch | `main` |

- [ ] Chua bam production deploy neu cac environment variables ben duoi chua duoc cau hinh.

## 4. Cau hinh Vercel environment variables

Them cac bien sau cho moi truong **Production**:

- [x] `VITE_TRAFFIC_RAG_API_BASE=https://apihoidapgiaothong.pqt69.site`
- [x] `VITE_TRAFFIC_RAG_PUBLIC_HOST=hoidapgiaothong.pqt69.site`
- [x] `VITE_TRAFFIC_RAG_OPS_HOST=opshoidapgiaothong.pqt69.site`
- [x] `VITE_TRAFFIC_RAG_MOCK=false`
- [x] `VITE_DEV_AUTH_BYPASS=false`
- [x] `VITE_TURNSTILE_SITE_KEY=<public-site-key>`
- [x] `VITE_SUPABASE_URL=<supabase-project-url>`
- [x] `VITE_SUPABASE_PUBLISHABLE_KEY=<supabase-publishable-key>`
- [x] De GA4 tat trong lan deploy dau, tru khi da san sang kiem thu analytics.

Khong dua cac secret sau vao Vercel frontend:

- [ ] Khong co Gemini API key.
- [ ] Khong co Supabase service-role key.
- [ ] Khong co database credentials.
- [ ] Khong co R2 secret.
- [ ] Khong co Turnstile secret key.
- [ ] Khong co session secret.
- [ ] Khong co Telegram bot token.

Moi bien bat dau bang `VITE_` deu co the bi dua vao JavaScript bundle va nguoi dung co the doc duoc.

## 5. Cau hinh backend lien quan

Frontend production chi hoat dong day du khi backend cho phep dung origin va host.

- [ ] Backend da public tai `https://apihoidapgiaothong.pqt69.site`.
- [ ] Backend production co:

```dotenv
TRAFFIC_RAG_ALLOWED_ORIGIN=https://hoidapgiaothong.pqt69.site
TRAFFIC_RAG_PUBLIC_HOST=hoidapgiaothong.pqt69.site
TRAFFIC_RAG_API_HOST=apihoidapgiaothong.pqt69.site
TRAFFIC_RAG_OPS_HOST=opshoidapgiaothong.pqt69.site
```

- [ ] CORS cho phep cac HTTP methods frontend dang su dung, bao gom `PATCH`.
- [ ] Session cookie dung `Secure`, `HttpOnly` va `SameSite=Lax`.
- [ ] Turnstile allowed hostname la `hoidapgiaothong.pqt69.site`.
- [ ] OAuth redirect/callback URLs da dung production domain.

## 6. Cau hinh custom domain va DNS

- [x] Trong Vercel project, mo **Settings > Domains**.
- [x] Them `hoidapgiaothong.pqt69.site`.
- [ ] Tao DNS record theo gia tri Vercel hien thi.
- [ ] Cho DNS propagation hoan tat.
- [ ] Xac nhan Vercel cap SSL certificate thanh cong.
- [ ] Xac nhan `https://hoidapgiaothong.pqt69.site` mo duoc qua HTTPS.

Khong dung `*.vercel.app` lam production smoke-test domain cho auth/session. Preview domain khac registrable site voi API va co the lam cookie/SSE khong hoat dong dung.

## 7. Production deploy

- [x] Kiem tra lai production environment variables.
- [x] Deploy production bang Vercel CLI.
- [x] Theo doi Vercel build logs.
- [x] Xac nhan production build thanh cong.
- [ ] Xac nhan deployment duoc gan voi custom domain.
- [ ] Luu deployment URL va Git commit SHA vao release note.

## 8. Smoke test production

Thuc hien tren `https://hoidapgiaothong.pqt69.site`, khong dung preview URL:

- [ ] Trang chu tai thanh cong, khong co blank screen.
- [ ] Refresh truc tiep `/chat` khong bi 404.
- [ ] Refresh truc tiep `/history` khong bi 404.
- [ ] Dang nhap thanh cong.
- [ ] Session van con sau khi refresh trang.
- [ ] Gui mot cau hoi giao thong thanh cong.
- [ ] SSE/progress stream cap nhat trong luc xu ly.
- [ ] Cau tra loi va citation hien thi dung.
- [ ] Mo citation/source route thanh cong.
- [ ] History hien thi va mo lai hoi thoai thanh cong.
- [ ] Sign out thanh cong.
- [ ] Turnstile hoat dong tren production hostname.
- [ ] Browser console khong co CORS, cookie, CSP hoac mixed-content error.
- [ ] Network requests chi goi production API domain.
- [ ] `/ops-preview` khong truy cap duoc tren production.
- [ ] Kiem tra tren desktop viewport.
- [ ] Kiem tra tren mobile viewport.

## 9. CI/CD cho cac release tiep theo

- [ ] Moi pull request tao Vercel Preview Deployment.
- [ ] Preview chi dung de kiem tra UI/build khi auth cookie cross-site chua duoc ho tro.
- [ ] Merge vao `main` chi sau khi lint, test va build thanh cong.
- [ ] Push/merge vao `main` tu dong tao Production Deployment.
- [ ] Bat Vercel deployment protection neu preview chua duoc phep public.
- [ ] Cau hinh Ignored Build Step neu muon bo qua deploy khi commit khong anh huong frontend.

Suggested Ignored Build Step:

```powershell
git diff --quiet HEAD^ HEAD -- frontend
```

Can kiem tra lai hanh vi cua lenh nay tren Vercel truoc khi bat chinh thuc, dac biet voi commit dau tien hoac merge commit.

## 10. Rollback

- [ ] Mo **Vercel Project > Deployments**.
- [ ] Xac dinh production deployment gan nhat da smoke-test thanh cong.
- [ ] Dung **Promote to Production** de quay lai deployment on dinh.
- [ ] Chay lai smoke test toi thieu: load app, login, session, ask, SSE va citation.
- [ ] Neu loi do API contract, rollback backend ve version tuong thich hoac rollback FE cung luc.
- [ ] Ghi lai incident, deployment URL, commit SHA va nguyen nhan.

## Release record

| Field | Value |
| --- | --- |
| Release date | |
| Git repository | `https://github.com/tuanpham2xx3/GP_TRAFFIC_RAG_PHAMQUANGTUAN` |
| Branch | `main` |
| Commit SHA | `9b1b53d` |
| Vercel deployment URL | `https://traffic-rag-frontend.vercel.app` |
| Production domain | `https://hoidapgiaothong.pqt69.site` |
| Deployer | |
| Smoke-test result | |
| Rollback deployment | |
| Notes | |
