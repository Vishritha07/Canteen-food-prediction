# Canteen Food Preparation Prediction System

## 1. Project Overview

The Canteen Food Preparation Prediction System is a machine learning-based web application designed to help college canteens plan how much of a particular food item should be prepared for a selected date and meal period.

The system uses historical canteen data and trained **Random Forest Regression** models to predict the recommended food preparation quantity.

Users provide the date, meal period, food item, initially planned quantity and event details. The system automatically determines the weekday and uses historical attendance and canteen visit patterns during prediction.

The application compares the initially planned quantity with the recommended preparation quantity to estimate possible excess or unmet demand. Administrators can then confirm the final preparation quantity and record actual wastage or unmet demand after the meal.

The main objective is to reduce food wastage while ensuring sufficient food availability for students.

## 2. Project Objectives

- Predict the recommended quantity of food to prepare for a selected food item.
- Use historical canteen data for model training.
- Estimate student attendance and canteen visits automatically using historical records.
- Consider weekdays, meal periods and college events when making predictions.
- Estimate possible excess or unmet demand based on the initially planned quantity.
- Allow administrators to confirm the final preparation quantity.
- Record actual wastage and unmet demand after meals.
- Display date-wise preparation and prediction outcome summaries.
- Reduce unnecessary food preparation and improve canteen planning.

## 3. User Inputs

The application accepts the following inputs:

| Input | Description |
|---|---|
| Date | Date selected by the administrator. |
| Weekday | Automatically calculated from the selected date. |
| Event Type | Normal, Exam, Sports or Cultural. |
| Exam Type | IA or SEE, displayed only when Exam is selected. |
| Meal Period | Breakfast, Lunch or Snacks. |
| Food Item | Selected from the available food items dropdown. |
| Initially Planned Quantity | Quantity the administrator initially intends to prepare. |
| Measurement Unit | Automatically determined based on the selected food item (kg or pieces). |

Users do not need to manually enter attendance or canteen visit information.

The date and event details are managed separately and saved for the selected date. Predictions use the saved event information.

## 4. Dataset Description

The project uses two CSV datasets.

### 4.1 food_preparation_training_dataset.csv

The main dataset used for training the food preparation prediction models.

It contains:

- Date and day
- Meal type
- Event type and exam type
- Engineering attendance
- Engineering canteen visits
- Degree student visits
- PU student visits
- Diploma student visits
- Food item
- Product type
- Historical popularity
- Quantity available
- Quantity sold
- Quantity wasted
- Unmet demand
- Time sold out
- Previous operating day's quantity wasted

**Target Variable:** `Quantity_Available`

### 4.2 daily_attendance_dataset.csv

This dataset contains one record per operating date.

It includes:

- Date
- Day
- Event type
- Exam type
- Engineering attendance
- Engineering canteen visits
- Degree student visits
- PU student visits
- Diploma student visits

It is used to estimate attendance and canteen visits for the date selected by the user.

## 5. Data Cleaning and Preparation

The revised dataset has undergone the following changes:

1. Removed the three weather columns:
   - `Weather_9AM`
   - `Weather_12PM`
   - `Weather_3PM`
2. Removed `Event_Duration_Hours`.
3. Removed `Data_Source`.
4. Removed all rows corresponding to Sundays.
5. Recalculated the day from the date.
6. Set missing `Quantity_Available` values to zero for food items that were not prepared.
7. Applied the demand and wastage correction:
   - When `Unmet_Demand` is greater than `Quantity_Wasted`, and wastage is greater than zero, subtract wastage from unmet demand.
   - Set `Quantity_Wasted` to zero.
   - Set `Time_Sold_Out` to `Sold out`.
8. Added `Previous_Operating_Day_Quantity_Wasted` for each food item. The first available record for each item has a value of zero.

The original CSV datasets are retained as the source datasets for the trained prediction models.

## 6. Machine Learning Approach

The project uses **Random Forest Regression** as the prediction algorithm.

- **Algorithm:** Random Forest Regressor
- **Prediction Target:** `Quantity_Available`
- **Training Data:** `food_preparation_training_dataset.csv`
- **Attendance Reference:** `daily_attendance_dataset.csv`
- **Data Splitting:** Chronological train-test splitting
- **Evaluation Metrics:** MAE, RMSE and R²

Separate trained models are used for food items measured in kilograms and pieces.

The model predicts the recommended food preparation quantity rather than directly predicting food wastage.

The initially planned quantity is compared with the recommended preparation quantity to estimate possible excess or unmet demand.

Same-day outcome columns such as `Quantity_Sold`, `Quantity_Wasted`, `Unmet_Demand` and `Time_Sold_Out` are not used as future prediction inputs.

## 7. Attendance and Canteen Visit Estimation

Since users do not provide attendance and canteen visit information, the system estimates these values automatically.

The estimation process uses historical daily records and considers:

- Day of the week
- Event type
- Exam type

Historical matching records are used to estimate expected attendance and canteen visits.

This estimation is performed using historical statistical information rather than a separate machine learning model.

During model evaluation, only historical records available before the prediction date should be used to avoid future data leakage.

## 8. System Workflow

### 8.1 Date and Event Management

1. The administrator selects a date.
2. The system automatically determines the weekday.
3. The system checks whether event details are already saved for that date.
4. If event details exist, they are displayed.
5. The administrator can edit existing event details.
6. If no event details exist, the administrator selects the event type.
7. If the event is an exam, the administrator selects IA or SEE.
8. Event details are saved only after clicking the Submit button.
9. Predictions use the saved event details for the selected date.

### 8.2 Food Preparation Prediction

1. The administrator selects the meal period.
2. The administrator selects a food item.
3. The system automatically determines the measurement unit.
4. The administrator enters the initially planned quantity.
5. The system uses the selected date, weekday, meal period, food item and event details.
6. The backend estimates attendance and canteen visits using historical records.
7. The required features are passed to the trained prediction model.
8. The model predicts the recommended food preparation quantity.
9. The system compares the initially planned quantity with the recommended preparation quantity.
10. The prediction result is displayed with estimated excess or unmet demand.
11. The administrator reviews the recommendation and confirms the final preparation quantity.

### 8.3 Prediction Result

The prediction result displays:

- Food item
- Waste Prediction (estimated excess or unmet demand)
- ML Suggested Preparation
- Final Preparation Quantity (administrator decision)
- Why this much preparation?

The administrator can confirm the final preparation quantity after reviewing the prediction.

The initially planned quantity, recommended preparation quantity and final preparation quantity are separate values.

### 8.4 Prediction Explanation

The application provides predefined, human-friendly explanations based on the selected event type and prediction outcome.

The explanations are selected according to the following patterns:

| Event Type | General Food Preparation Pattern |
|---|---|
| Sports | Food requirements are generally higher. |
| Cultural | Food requirements are generally higher. |
| Exam | Food requirements are generally lower. |
| Normal | Food demand can vary. |

Separate explanations are provided for estimated excess and unmet demand.

The explanations help administrators understand the possible reasons for food wastage or insufficient preparation and provide guidance on the recommended preparation quantity.

### 8.5 Final Preparation Confirmation

The administrator confirms the quantity actually prepared after reviewing the prediction.

- Final preparation quantity is initially unconfirmed.
- The administrator enters and confirms the final quantity.
- Previously confirmed quantities can be edited.
- The confirmed quantity is stored for the corresponding prediction.
- Only confirmed final preparation quantities contribute to the Total Prepared values in Overview.

### 8.6 Actual Outcomes

After the meal, the administrator can enter the actual outcome.

The available outcome types are:

- Actual Wastage
- Actual Unmet Demand

Administrators can:

- Enter actual wastage or unmet demand.
- Edit previously entered outcomes.
- Clear an existing outcome.
- Save the updated outcome.

Only one actual outcome can be positive for the same prediction. Actual wastage and actual unmet demand cannot both be positive simultaneously.

**Important:** Estimated excess and estimated unmet demand displayed during prediction are not actual outcomes. Actual outcomes must be entered separately after the meal.

### 8.7 Prediction Accuracy Calculation

The application evaluates predictions using the confirmed final preparation quantity and the actual outcome.

**When actual wastage is entered:**

Correct Preparation = Final Prepared − Actual Wastage

**When actual unmet demand is entered:**

Correct Preparation = Final Prepared + Actual Unmet Demand

The difference is calculated as:

Difference = Predicted Quantity − Correct Preparation

Interpretation:

- Positive difference: Estimated excess.
- Negative difference: Unmet demand.
- Zero difference: Exact prediction.
- No actual outcome entered: Pending.

Pending outcomes are not treated as zero and are excluded from outcome-based calculations.

### 8.8 Overview

The Overview page displays date-specific preparation information and prediction outcomes.

It includes six summary cards:

| Summary | Unit |
|---|---|
| Total Prepared | kg |
| Total Prepared | pieces |
| Total Estimated Excess / Wastage | kg |
| Total Estimated Excess / Wastage | pieces |
| Total Unmet Demand | kg |
| Total Unmet Demand | pieces |

The food-wise table displays:

| Column | Description |
|---|---|
| Food Item | Name of the food item. |
| Unit | kg or pieces. |
| Predicted | Recommended preparation quantity. |
| Actual Prepared | Administrator-confirmed final preparation quantity. |
| Actual Wastage | Actual wastage entered after the meal. |
| Actual Demand | Actual unmet demand entered after the meal. |
| Prediction Accuracy | Excess, demand, exact prediction or pending status. |

The Overview page includes a date selector. All six totals and the food-wise table update according to the selected date.

Pending actual outcomes are excluded from excess and unmet-demand totals. Confirmed preparation quantities are included in Total Prepared even when the actual outcome is still pending.

Kilograms and pieces are calculated and displayed separately.

## 9. Project Structure

```text
FDP_ME/
│
├── backend/
│   ├── main.py
│   ├── persistence.py
│   ├── model_loader.py
│   ├── attendance_estimator.py
│   └── ...
│
├── dataset/
│   ├── food_preparation_training_dataset.csv
│   └── daily_attendance_dataset.csv
│
├── frontend/
│   ├── src/
│   │   ├── App.jsx
│   │   ├── App.css
│   │   └── index.css
│   ├── package.json
│   └── ...
│
├── models/
│   └── food_preparation_model.pkl
│
├── notebooks/
│   ├── 01_data_analysis.py
│   ├── 02_preprocessing.py
│   ├── 03_train_test_split.py
│   ├── 04_train_evaluate.py
│   ├── 05_model_diagnostics.py
│   └── 06_pattern_analysis.py
│
├── reports/
│   ├── test_predictions.csv
│   ├── model_evaluation.csv
│   └── feature_importance.csv
│
└── README.md
```

*Note: The structure is illustrative. Retain the actual filenames and directories present in the repository.*

## 10. Implementation Steps

1. Update Python scripts to work with the revised datasets.
2. Perform exploratory data analysis.
3. Implement data preprocessing and feature engineering.
4. Implement attendance and canteen visit estimation.
5. Perform chronological train-test splitting.
6. Train the Random Forest Regression model.
7. Evaluate the model using MAE, RMSE and R².
8. Perform model diagnostics and feature importance analysis.
9. Save the trained model using Joblib.
10. Develop backend APIs and prediction logic.
11. Develop the frontend input fields and prediction result display.
12. Implement date and event management.
13. Implement final preparation confirmation and actual outcome recording.
14. Integrate the frontend and backend.
15. Implement date-wise Overview calculations.
16. Test the complete website.
17. Deploy the frontend and backend separately.

## 11. Technologies Used

- **Programming Languages:** Python, JavaScript
- **Data Processing:** Pandas, NumPy
- **Machine Learning:** Scikit-learn
- **Model Storage:** Joblib
- **Backend:** FastAPI
- **Frontend:** React, HTML, CSS, JavaScript
- **Frontend Build Tool:** Vite
- **Database:** PostgreSQL (Supabase)
- **Local Database:** SQLite, where configured
- **Backend Deployment:** Render Web Service
- **Frontend Deployment:** Separate frontend hosting service
- **Version Control:** Git and GitHub

## 12. Deployment

The application frontend and backend are deployed separately.

### 12.1 Backend Deployment

The FastAPI backend is deployed as a Render Web Service.

**Start Command:**

```bash
uvicorn backend.main:app --host 0.0.0.0 --port $PORT
```

The backend deployment requires:

- Correct Python version.
- Backend dependencies.
- Required environment variables.
- Database connection configuration.
- Trained model artifacts required for prediction.

### 12.2 Frontend Deployment

The React frontend is deployed separately using its configured hosting service.

The frontend production build is generated using:

```bash
npm run build
```

The frontend must use the correct deployed backend API URL through its environment configuration.

### 12.3 Redeployment

When application changes are made:

1. Complete and test the changes on the development branch.
2. Commit the approved changes.
3. Merge the changes into the appropriate deployment branch through GitHub.
4. Push the updated branch.
5. Deploy the updated backend through the existing Render Web Service.
6. Deploy the updated frontend through its existing hosting service.
7. Verify that both deployments are working together.

**Important:** Frontend and backend must both be redeployed when changes affect both applications. Do not create new hosting services for routine updates.

Database credentials and environment variables must be configured securely in the respective hosting services. Never commit `.env` files or secrets to GitHub.

## 13. Expected Outcome

The final application helps college canteen administrators make better food preparation decisions using historical data and machine learning.

It provides:

- Recommended food preparation quantities.
- Estimated excess and unmet demand.
- Event-based preparation explanations.
- Administrator-confirmed final preparation quantities.
- Actual wastage and unmet demand recording.
- Date-wise preparation summaries.
- Separate kilogram and pieces calculations.

The system aims to reduce food wastage, avoid food shortages and improve daily canteen food preparation planning.

## GitHub Repository

[ Canteen Food Preparation Prediction System ](https://github.com/Vishritha07/Canteen-food-prediction)
