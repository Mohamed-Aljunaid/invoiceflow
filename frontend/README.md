# InvoiceFlow frontend

React + TypeScript (Vite). Talks to the FastAPI backend at `VITE_API_URL` (default `http://localhost:8000`).

```powershell
uv run uvicorn api.main:app     # in the project root: start the API first
cd frontend
npm install
npm run dev                     # http://localhost:5173
npm run build                   # type-check and build to dist/
```
