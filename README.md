# Canteen Food Preparation Prediction System

## 1. Project Overview

The Canteen Food Preparation Prediction System is a machine learning-based web application designed to help canteens predict how much of a particular food item should be prepared for a selected date.

The system uses historical canteen data and a **Random Forest Regression** model to predict the required food preparation quantity (`Quantity_Available`).

Users only need to provide the date, food item, and event details. Attendance and canteen visits are estimated automatically using historical records.

## 2. Project Objectives

- Predict the quantity of food that should be prepared for a selected food item.
- Use historical canteen data for model training.
- Estimate student attendance and canteen visits automatically.
- Consider weekdays and college events when making predictions.
- Provide a simple frontend for users to obtain food preparation predictions.
- Reduce unnecessary food preparation and help canteens plan quantities more effectively.

## 3. User Inputs

The planned website accepts the following inputs:

| Input | Description |
|---|---|
| Date | Date selected by the user (DD/MM/YYYY). |
| Day | Automatically calculated from the selected date. |
| Food Item | Selected from the available food items dropdown. |
| Food Category | Automatically determined from the selected food item. |
| Event | None, Exam, Sports, or Cultural. |
| Exam Type | IA or SEE, displayed only when Exam is selected. |

Users do not need to enter attendance or canteen visit information.

## 4. Dataset Description

The project uses two CSV datasets.

### 4.1 food_preparation_training_dataset.csv

The main dataset used for training the food preparation prediction model.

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

## 6. Machine Learning Approach

The project uses **Random Forest Regression** as the final prediction algorithm.

- **Algorithm:** Random Forest Regressor
- **Prediction Target:** `Quantity_Available`
- **Training Data:** `food_preparation_training_dataset.csv`
- **Attendance Reference:** `daily_attendance_dataset.csv`
- **Data Splitting:** Chronological train-test splitting
- **Evaluation Metrics:** MAE, RMSE, and R²

The model predicts the quantity of food to prepare rather than predicting food wastage.

Same-day outcome columns such as `Quantity_Sold`, `Quantity_Wasted`, `Unmet_Demand`, and `Time_Sold_Out` will not be used as future prediction inputs.

## 7. Attendance and Canteen Visit Estimation

Since users do not provide attendance and canteen visit information, the system estimates these values automatically.

The estimation process uses historical daily records and considers:
- Day of the week
- Event type
- Exam type

Historical matching records are used to estimate the expected attendance and visits.

This estimation is performed using historical statistical information rather than a separate machine learning model.

During model evaluation, only historical records available before the prediction date should be used.

## 8. System Workflow

1. The user enters the date.
2. The system automatically determines the day of the week.
3. The user selects a food item.
4. The system determines the food category.
5. The user selects an event type.
6. If the event is an exam, the user selects IA or SEE.
7. The backend estimates attendance and canteen visits.
8. The estimated values and other required features are passed to the trained Random Forest Regression model.
9. The model predicts `Quantity_Available`.
10. The predicted food preparation quantity is displayed on the website.

## 9. Project Structure

```text
FDP_ME/
│
├── backend/
│   ├── main.py
│   └── schemas.py
│
├── dataset/
│   ├── food_preparation_training_dataset.csv
│   └── daily_attendance_dataset.csv
│
├── frontend/
│   └── src/
│       ├── App.jsx
│       ├── App.css
│       └── index.css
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

## 10. Implementation Steps

1. Update Python scripts to work with the revised datasets.
2. Perform exploratory data analysis.
3. Implement data preprocessing and feature engineering.
4. Implement attendance and canteen visit estimation.
5. Perform chronological train-test splitting.
6. Train the Random Forest Regression model.
7. Evaluate the model using MAE, RMSE, and R².
8. Perform model diagnostics and feature importance analysis.
9. Save the trained model using Joblib.
10. Update backend APIs and prediction logic.
11. Update the frontend input fields and output display.
12. Integrate the frontend and backend.
13. Test the complete website.

## 11. Technologies Used

- **Programming Language:** Python, JavaScript
- **Data Processing:** Pandas, NumPy
- **Machine Learning:** Scikit-learn
- **Model Storage:** Joblib
- **Backend:** FastAPI
- **Frontend:** React, HTML, CSS, JavaScript

## 12. Expected Outcome

The final application will allow canteen users to select a date, food item, and event details and receive an estimated preparation quantity.

The system aims to support better food preparation planning through historical data analysis and machine learning.
