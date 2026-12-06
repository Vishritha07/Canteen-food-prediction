# Canteen Food Preparation Prediction System — Frontend replacement

This ZIP contains replacement files for the React + Vite frontend in the team repository.

## Included
- `src/App.jsx`
- `src/App.css`
- `src/index.css`

## Install
1. Make a backup of your current `frontend/src` folder.
2. Extract this ZIP into the repository's `frontend` folder, allowing it to replace the three files inside `src`.
3. Open a terminal in `frontend` and run:
   ```bash
   npm install
   npm run dev
   ```

## Dataset-driven menu
The food names and product categories in `App.jsx` were extracted from the uploaded workbook's `Dataset` sheet:
- 31 distinct food items
- Product categories: `Prepared Food`, `Made to Order`
- Meal types: `Breakfast`, `Lunch`, `Snacks`
- Event types in the workbook: `Exam`, `Cultural`, `Sports` (blank event is represented in the UI as `Normal Day`)
- Exam types: `IA`, `SEE`

## Backend integration status — important
The repository's currently published `backend/main.py` and `backend/schemas.py` still implement the older food-wastage prediction API. They accept `date`, `meal`, `canteen_section`, and `food_category`, and return `predicted_wastage_kg`.

This frontend is for the newer food-preparation workflow and sends:
```json
{
  "date": "YYYY-MM-DD",
  "day": "Monday",
  "meal_type": "Lunch",
  "food_item": "Idli",
  "product_type": "Prepared Food",
  "event_type": null,
  "exam_type": null
}
```
It expects a response containing `predicted_preparation_quantity` (or `predicted_quantity` / `quantity_to_prepare`).

Therefore, the interface can be run now, but live predictions will work only after the backend team updates its schema and `/predict` endpoint to this new contract. The frontend does not invent prediction values or show dummy metrics.

Set `VITE_API_BASE_URL` if the backend is hosted somewhere other than `http://127.0.0.1:8000`.
