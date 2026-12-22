
import pandas as pd


def predict_food_quantity(
    request,
    models,
    feature_columns,
    food_details,
    attendance_estimates=None,
):
    food_item = request.food_item

    # Identify the correct measurement unit.
    if food_item not in food_details:
        raise ValueError("Unknown food item.")

    unit = food_details[food_item]["measurement_unit"]

    # Select the corresponding model.
    model = models[unit]

    # Extract date features.
    selected_date = request.date

    input_data = {
        "DayOfMonth": selected_date.day,
        "Month": selected_date.month,
        "DayOfWeek": selected_date.weekday(),
        "Meal_Type": request.meal_type,
        "Event_Type": request.event_type,
        "Exam_Type": request.exam_type,
        "Food_Item": food_item
    }
    if attendance_estimates is not None:
        input_data.update(attendance_estimates)

    # Use the exact feature order saved during training.
    columns = feature_columns[unit]

    missing = [
        column for column in columns
        if column not in input_data
    ]

    if missing:
        raise ValueError(
            f"Missing model input features: {missing}"
        )

    input_df = pd.DataFrame(
        [input_data],
        columns=columns
    )

    # Generate prediction.
    raw_prediction = float(model.predict(input_df)[0])

    # Quantities cannot be negative.
    raw_prediction = max(0.0, raw_prediction)

    if unit == "pieces":
        display_quantity = int(round(raw_prediction))
    else:
        display_quantity = round(raw_prediction, 2)

    return {
        "food_item": food_item,
        "measurement_unit": unit,
        "predicted_quantity": display_quantity
    }
