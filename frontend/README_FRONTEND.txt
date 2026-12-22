Canteen Food Preparation Prediction System - Frontend

This React/Vite frontend connects to the FastAPI backend. Its visible navigation
contains Overview, Predictions and Data Analytics. Legacy record and food-item
APIs remain available in the backend but are not exposed as frontend sections.

Development:

1. Run npm ci in the frontend directory.
2. Set VITE_API_BASE_URL if the API is not at http://127.0.0.1:8000.
3. Run npm run dev.

The prediction flow calls POST /api/predict, saves a confirmed result using
POST /api/predictions, then saves and reads back physical actual preparation
using POST /api/daily-records and GET /api/daily-records?date=YYYY-MM-DD.
Actual preparation is persisted as entered. Demand and calculated excess are
separate from measured wastage.

Overview totals keep kg and pieces separate. Total Prepared sums the
administrator-confirmed final_quantity; estimated excess and unmet demand
compare planned_quantity with predicted_quantity. Only the latest prediction
per date, meal period and food item contributes to Overview totals. Duplicate
historical rows are preserved.

Run npm run lint, npm run build and node --test src/quantityAnalysis.test.js
from the frontend directory. See the repository-root README for API details,
model methodology, evaluation results and the required manual PostgreSQL schema
change.
