export function calculateQuantityOutcome(requiredQuantity, actualPreparation) {
  if (
    !Number.isFinite(requiredQuantity) ||
    requiredQuantity < 0 ||
    !Number.isFinite(actualPreparation) ||
    actualPreparation < 0
  ) {
    throw new RangeError("Quantities must be finite and non-negative.");
  }

  return {
    required_quantity: requiredQuantity,
    actual_preparation: actualPreparation,
    quantity_demand: Math.max(requiredQuantity - actualPreparation, 0),
    quantity_excess: Math.max(actualPreparation - requiredQuantity, 0),
  };
}

export function calculatePlanOutcome(plannedQuantity, recommendedQuantity) {
  if (
    !Number.isFinite(plannedQuantity) ||
    plannedQuantity < 0 ||
    !Number.isFinite(recommendedQuantity) ||
    recommendedQuantity < 0
  ) {
    throw new RangeError("Quantities must be finite and non-negative.");
  }

  const difference = recommendedQuantity - plannedQuantity;
  return {
    difference,
    estimated_excess: Math.max(-difference, 0),
    unmet_demand: Math.max(difference, 0),
  };
}

export function summarizePredictionTotals(records) {
  const latestRecords = new Map();
  for (const record of records) {
    const key = JSON.stringify([
      record.date,
      record.meal_period,
      record.food_item,
    ]);
    const current = latestRecords.get(key);
    if (!current || Number(record.id) > Number(current.id)) {
      latestRecords.set(key, record);
    }
  }

  const totals = {
    kg: { prepared: 0, estimated_excess: 0, unmet_demand: 0 },
    pieces: { prepared: 0, estimated_excess: 0, unmet_demand: 0 },
  };

  for (const record of latestRecords.values()) {
    if (record.unit !== "kg" && record.unit !== "pieces") {
      throw new RangeError(`Unsupported measurement unit: ${record.unit}`);
    }
    const finalQuantity = Number(record.final_quantity);
    const plannedQuantity = Number(record.planned_quantity);
    const recommendedQuantity = Number(record.predicted_quantity);
    if (
      !Number.isFinite(finalQuantity) ||
      finalQuantity < 0 ||
      !Number.isFinite(plannedQuantity) ||
      plannedQuantity < 0 ||
      !Number.isFinite(recommendedQuantity) ||
      recommendedQuantity < 0
    ) {
      throw new RangeError("Prediction quantities must be finite and non-negative.");
    }

    const outcome = calculatePlanOutcome(
      plannedQuantity,
      recommendedQuantity,
    );
    totals[record.unit].prepared += finalQuantity;
    totals[record.unit].estimated_excess += outcome.estimated_excess;
    totals[record.unit].unmet_demand += outcome.unmet_demand;
  }

  return totals;
}
