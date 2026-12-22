import assert from "node:assert/strict";
import test from "node:test";

import {
  calculatePlanOutcome,
  calculateQuantityOutcome,
  summarizePredictionTotals,
} from "./quantityAnalysis.js";

test("lower actual quantity produces unmet demand", () => {
  assert.deepEqual(calculateQuantityOutcome(5, 4), {
    required_quantity: 5,
    actual_preparation: 4,
    quantity_demand: 1,
    quantity_excess: 0,
  });
});

test("equal quantities produce no demand or excess", () => {
  assert.deepEqual(calculateQuantityOutcome(5, 5), {
    required_quantity: 5,
    actual_preparation: 5,
    quantity_demand: 0,
    quantity_excess: 0,
  });
});

test("higher actual quantity produces excess without demand", () => {
  assert.deepEqual(calculateQuantityOutcome(5, 6), {
    required_quantity: 5,
    actual_preparation: 6,
    quantity_demand: 0,
    quantity_excess: 1,
  });
});

test("negative and non-finite quantities are rejected", () => {
  assert.throws(() => calculateQuantityOutcome(5, -1), RangeError);
  assert.throws(() => calculateQuantityOutcome(5, Number.NaN), RangeError);
  assert.throws(() => calculateQuantityOutcome(5, Number.POSITIVE_INFINITY), RangeError);
});

test("planned quantity below recommendation reports unmet demand", () => {
  assert.deepEqual(calculatePlanOutcome(4, 5), {
    difference: 1,
    estimated_excess: 0,
    unmet_demand: 1,
  });
});

test("planned quantity above recommendation reports estimated excess", () => {
  assert.deepEqual(calculatePlanOutcome(6, 5), {
    difference: -1,
    estimated_excess: 1,
    unmet_demand: 0,
  });
});

test("equal plan and recommendation report no excess or demand", () => {
  assert.deepEqual(calculatePlanOutcome(5, 5), {
    difference: 0,
    estimated_excess: 0,
    unmet_demand: 0,
  });
});

test("overview totals recalculate after update and keep units separate", () => {
  const updatedRecord = {
    id: 2,
    date: "2026-12-15",
    meal_period: "Lunch",
    food_item: "Rice",
    unit: "kg",
    planned_quantity: 6,
    predicted_quantity: 7,
    final_quantity: 5,
  };
  const records = [
    {
      id: 1,
      date: "2026-12-15",
      meal_period: "Lunch",
      food_item: "Rice",
      unit: "kg",
      planned_quantity: 9,
      predicted_quantity: 7,
      final_quantity: 8,
    },
    updatedRecord,
    {
      id: 3,
      date: "2026-12-15",
      meal_period: "Snacks",
      food_item: "Rice",
      unit: "kg",
      planned_quantity: 8,
      predicted_quantity: 5,
      final_quantity: 7,
    },
    {
      id: 4,
      date: "2026-12-15",
      meal_period: "Lunch",
      food_item: "Idli",
      unit: "pieces",
      planned_quantity: 40,
      predicted_quantity: 35,
      final_quantity: 39,
    },
  ];

  assert.deepEqual(summarizePredictionTotals(records), {
    kg: { prepared: 12, estimated_excess: 3, unmet_demand: 1 },
    pieces: { prepared: 39, estimated_excess: 5, unmet_demand: 0 },
  });

  updatedRecord.planned_quantity = 4;
  updatedRecord.final_quantity = 6;

  assert.deepEqual(summarizePredictionTotals(records), {
    kg: { prepared: 13, estimated_excess: 3, unmet_demand: 3 },
    pieces: { prepared: 39, estimated_excess: 5, unmet_demand: 0 },
  });
});
