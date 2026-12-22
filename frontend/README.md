# Canteen Prediction Frontend

This React/Vite frontend connects to the FastAPI backend. Its visible navigation
contains **Overview**, **Predictions** and **Data Analytics**; legacy records
and food-management APIs remain in the backend but are not exposed as frontend
sections.

From this directory:

```powershell
npm ci
npm run dev
```

The API base URL defaults to `http://127.0.0.1:8000`. Set
`VITE_API_BASE_URL` in the frontend environment when using another backend URL.

The prediction flow calls `POST /api/predict`, saves confirmed recommendations
through `POST /api/predictions`, then saves and reads back physical actual
preparation through `POST /api/daily-records` and
`GET /api/daily-records?date=YYYY-MM-DD`. The frontend checks that the saved
physical quantity matches the amount entered. Calculated demand and excess are
shown separately from measured wastage.

Run checks from this directory:

```powershell
npm run lint
npm run build
node --test src/quantityAnalysis.test.js
```

Overview totals show kg and pieces separately, use the administrator-confirmed
`final_quantity` for preparation, and derive estimated excess/unmet demand from
the initial plan versus the ML recommendation. Existing duplicate prediction
rows are not deleted; only the latest record per date, meal period and food
item contributes to those totals.

See the repository-root README for the backend contract, model methodology,
evaluation results and required manual PostgreSQL schema step.
