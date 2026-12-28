# SlideCraft Frontend

Vue 3 + TypeScript + Vite frontend for SlideCraft. The current page verifies
communication with the FastAPI health endpoint and shows loading, success, and
failure states.

## Local development

Run the backend on port `8000`, then start the frontend from this directory:

```powershell
npm install
npm run dev
```

The Vite development server proxies `/api` requests to
`http://127.0.0.1:8000`.

Production build check:

```powershell
npm run build
```
