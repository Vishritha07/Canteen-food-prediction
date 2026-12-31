import math


def calculate_quantity_outcome(required_quantity, actual_preparation):
    quantities = (required_quantity, actual_preparation)
    if any(
        not isinstance(value, (int, float))
        or isinstance(value, bool)
        or not math.isfinite(value)
        or value < 0
        for value in quantities
    ):
        raise ValueError("Quantities must be finite and non-negative.")

    return {
        "quantity_demand": max(
            required_quantity - actual_preparation, 0.0
        ),
        "quantity_excess": max(
            actual_preparation - required_quantity, 0.0
        ),
    }
