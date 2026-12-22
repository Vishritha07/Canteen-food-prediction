import { useEffect, useMemo, useState } from "react";
import "./App.css";
import "./mobileNav.css";
import {
  calculatePlanOutcome,
  calculateQuantityOutcome,
  summarizePredictionTotals,
} from "./quantityAnalysis.js";
const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
const PAGES = [
  "Overview",
  "Predictions",
  "Food Items",
  "Daily Records",
  "Historical Records",
];
const PAGE_ICONS = ["⌂", "✳", "▤", "◷", "▥"];
const ATTENDANCE_DISPLAY = [
  {
    key: "Engineering_Attendance",
    label: "Estimated Engineering Attendance",
    unit: "people",
  },
  {
    key: "Engineering_Canteen_Visits",
    label: "Estimated Engineering Canteen Visits",
    unit: "visits",
  },
  {
    key: "Degree_Student_Visits",
    label: "Estimated Degree Student Visits",
    unit: "visits",
  },
  {
    key: "PU_Student_Visits",
    label: "Estimated PU Student Visits",
    unit: "visits",
  },
  {
    key: "Diploma_Student_Visits",
    label: "Estimated Diploma Student Visits",
    unit: "visits",
  },
];
const emptyForm = {
  date: new Date().toISOString().slice(0, 10),
  meal_type: "Lunch",
  food_item: "",
  planned_quantity: "",
  event_type: "Normal",
  exam_type: "None",
};
const n = (v) => Number(v || 0);
const isValidQuantity = (value, unit) => {
  const parsed = Number(value);
  return (
    value !== "" &&
    Number.isFinite(parsed) &&
    parsed >= 0 &&
    (unit !== "pieces" || Number.isInteger(parsed))
  );
};
const fmt = (v) =>
  Number(v || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 });
async function api(path, options = {}) {
  const res = await fetch(`${API}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || data.message || "Request failed");
  return data;
}
function App() {
  const [page, setPage] = useState("Overview"),
    [options, setOptions] = useState(null),
    [foods, setFoods] = useState([]),
    [predictions, setPredictions] = useState([]),
    [daily, setDaily] = useState([]),
    [records, setRecords] = useState([]),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [search, setSearch] = useState(""),
    [selected, setSelected] = useState(null),
    [success, setSuccess] = useState(""),
    [prediction, setPrediction] = useState(null),
    [savedPrediction, setSavedPrediction] = useState(null);
  const [form, setForm] = useState(emptyForm),
    [finalQty, setFinalQty] = useState(""),
    [actualPreparation, setActualPreparation] = useState(""),
    [savedOutcome, setSavedOutcome] = useState(null),
    [dailyForm, setDailyForm] = useState({
      prepared_quantity: "",
      sold_quantity: "",
      wasted_quantity: "",
    });
  const [foodModal, setFoodModal] = useState(false),
    [foodEditing, setFoodEditing] = useState(false),
    [foodForm, setFoodForm] = useState({
      name: "",
      meal_period: "Breakfast",
      category: "Go-to-order",
      unit: "kg",
    });
  const [from, setFrom] = useState(""),
    [to, setTo] = useState(""),
    [mealFilter, setMealFilter] = useState("All"),
    [foodFilter, setFoodFilter] = useState("All");
  const refresh = async () => {
    try {
      const [o, f, p, d, r] = await Promise.all([
        api("/api/options"),
        api("/api/food-items"),
        api("/api/predictions"),
        api("/api/daily-records"),
        api("/api/records"),
      ]);
      setOptions(o);
      setFoods(f);
      setPredictions(p);
      setDaily(d);
      setRecords(r);
      setError("");
    } catch (e) {
      setError(`${e.message}. Start the FastAPI backend and refresh.`);
    }
  };
  useEffect(() => {
    let cancelled = false;
    const loadInitialData = async () => {
      try {
        const [o, f, p, d, r] = await Promise.all([
          api("/api/options"),
          api("/api/food-items"),
          api("/api/predictions"),
          api("/api/daily-records"),
          api("/api/records"),
        ]);
        if (cancelled) return;
        setOptions(o);
        setFoods(f);
        setPredictions(p);
        setDaily(d);
        setRecords(r);
        setError("");
      } catch (e) {
        if (cancelled) return;
        setError(`${e.message}. Start the FastAPI backend and refresh.`);
      }
    };
    loadInitialData();
    return () => {
      cancelled = true;
    };
  }, []);
  const mealFoods = useMemo(
    () =>
      foods.filter(
        (x) =>
          x.active && x.meal_period === form.meal_type && x.model_supported,
      ),
    [foods, form.meal_type],
  );
  const selectedFood = foods.find(
    (x) => x.name === form.food_item && x.meal_period === form.meal_type,
  );
  const filteredRecords = useMemo(
    () =>
      records.filter(
        (r) =>
          (mealFilter === "All" || r.meal_period === mealFilter) &&
          (foodFilter === "All" || r.food_item === foodFilter) &&
          (!from || r.date >= from) &&
          (!to || r.date <= to),
      ),
    [records, mealFilter, foodFilter, from, to],
  );
  const legacyOnlyActuals = daily.filter(
    (entry) =>
      !records.some((record) => record.daily_record_id === entry.id),
  );
  const actuals = [...records, ...legacyOnlyActuals].filter(
    (x) =>
      x.prepared_quantity != null &&
      (!from || x.date >= from) &&
      (!to || x.date <= to),
  );
  const total = (key) => actuals.reduce((s, x) => s + n(x[key]), 0);
  const overviewTotals = useMemo(
    () => summarizePredictionTotals(predictions),
    [predictions],
  );
  const wastePct = total("prepared_quantity")
    ? (100 * total("wasted_quantity")) / total("prepared_quantity")
    : 0;
  const go = (p) => {
    setPage(p);
    setSuccess("");
    setError("");
  };
  const updateForm = (k, v) => {
    setForm((s) => ({
      ...s,
      [k]: v,
      ...(k === "meal_type" ? { food_item: "" } : {}),
      ...(k === "event_type" && v !== "Exam" ? { exam_type: "None" } : {}),
    }));
    setPrediction(null);
    setSavedPrediction(null);
    setSavedOutcome(null);
    setActualPreparation("");
  };
  const actualPreparationNumber =
    actualPreparation.trim() === "" ? null : Number(actualPreparation);
  const planOutcome = prediction
    ? calculatePlanOutcome(
        Number(form.planned_quantity),
        Number(prediction.predicted_quantity),
      )
    : null;
  const quantityOutcome = useMemo(() => {
    if (
      !prediction ||
      actualPreparationNumber === null ||
      !Number.isFinite(actualPreparationNumber) ||
      (prediction.measurement_unit === "pieces" &&
        !Number.isInteger(actualPreparationNumber))
    ) {
      return null;
    }

    try {
      return calculateQuantityOutcome(
        Number(prediction.predicted_quantity),
        actualPreparationNumber,
      );
    } catch {
      return null;
    }
  }, [prediction, actualPreparationNumber]);
  const runPrediction = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    setPrediction(null);
    setSavedPrediction(null);
    setSavedOutcome(null);
    setActualPreparation("");
    try {
      const data = await api("/api/predict", {
        method: "POST",
        body: JSON.stringify({
          date: form.date,
          meal_type: form.meal_type,
          food_item: form.food_item,
          product_type: selectedFood.category,
          event_type: form.event_type,
          exam_type: form.event_type === "Exam" ? form.exam_type : "None",
        }),
      });
      setPrediction(data);
      setFinalQty(String(data.predicted_quantity));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };
  const confirmPrediction = async () => {
    if (
      !prediction ||
      !isValidQuantity(form.planned_quantity, prediction.measurement_unit) ||
      !isValidQuantity(finalQty, prediction.measurement_unit)
    ) {
      setError(
        prediction?.measurement_unit === "pieces"
          ? "Planned and final piece quantities must be whole numbers."
          : "Planned and final quantities must be valid non-negative numbers.",
      );
      return;
    }

    setBusy(true);
    try {
      const data = await api("/api/predictions", {
        method: "POST",
        body: JSON.stringify({
          date: form.date,
          meal_period: form.meal_type,
          food_item: form.food_item,
          unit: prediction.measurement_unit,
          planned_quantity: n(form.planned_quantity),
          predicted_quantity: n(prediction.predicted_quantity),
          final_quantity: n(finalQty),
          event_type: form.event_type,
          exam_type: form.exam_type,
        }),
      });
      setSavedPrediction(data);
      setSavedOutcome(null);
      setSuccess("Prediction confirmed and saved.");
      await refresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };
  const saveActualOutcome = async () => {
    if (!savedPrediction || !quantityOutcome) return;

    setBusy(true);
    setError("");
    try {
      await api("/api/daily-records", {
        method: "POST",
        body: JSON.stringify({
          date: savedPrediction.date,
          event_type: savedPrediction.event_type,
          exam_type: savedPrediction.exam_type,
          entries: [
            {
              prediction_id: savedPrediction.id,
              food_item: savedPrediction.food_item,
              quantity_available: quantityOutcome.actual_preparation,
            },
          ],
        }),
      });

      const dailyRecord = await api(
        `/api/daily-records?date=${encodeURIComponent(savedPrediction.date)}`,
      );
      const persistedOutcome = dailyRecord.entries.find(
        (entry) => entry.name === savedPrediction.food_item,
      );
      if (
        !persistedOutcome?.recorded ||
        persistedOutcome.actual_preparation !==
          quantityOutcome.actual_preparation
      ) {
        throw new Error("Saved actual preparation could not be verified.");
      }

      setSavedOutcome(persistedOutcome);
      setSuccess("Actual preparation and outcome saved and verified.");
      await refresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };
  const saveDaily = async (e) => {
    e.preventDefault();
    if (
      n(dailyForm.sold_quantity) + n(dailyForm.wasted_quantity) >
      n(dailyForm.prepared_quantity)
    ) {
      setError("Sold plus wasted cannot exceed the prepared quantity.");
      return;
    }
    try {
      await api("/api/daily-records", {
        method: "POST",
        body: JSON.stringify({
          prediction_id: savedPrediction?.id || selected?.id || null,
          date: savedPrediction?.date || selected?.date,
          meal_period: savedPrediction?.meal_period || selected?.meal_period,
          food_item: savedPrediction?.food_item || selected?.food_item,
          unit: savedPrediction?.unit || selected?.unit,
          prepared_quantity: n(dailyForm.prepared_quantity),
          sold_quantity: n(dailyForm.sold_quantity),
          wasted_quantity: n(dailyForm.wasted_quantity),
        }),
      });
      setSuccess("Daily record saved.");
      setDailyForm({
        prepared_quantity: "",
        sold_quantity: "",
        wasted_quantity: "",
      });
      await refresh();
    } catch (e) {
      setError(e.message);
    }
  };
  const saveFood = async (e) => {
    e.preventDefault();
    try {
      await api("/api/food-items", {
        method: "POST",
        body: JSON.stringify(foodForm),
      });
      setFoodModal(false);
      setFoodEditing(false);
      setFoodForm({
        name: "",
        meal_period: "Breakfast",
        category: "Go-to-order",
        unit: "kg",
      });
      await refresh();
      setSuccess(
        "Food item saved. New food items are not ML-predictable until the model is retrained.",
      );
    } catch (e) {
      setError(e.message);
    }
  };
  const deactivate = async (name) => {
    if (!confirm(`Deactivate ${name}?`)) return;
    try {
      await api(`/api/food-items/${encodeURIComponent(name)}`, {
        method: "PATCH",
      });
      await refresh();
    } catch (e) {
      setError(e.message);
    }
  };
  const mealOptions = options?.meal_types || ["Breakfast", "Lunch", "Snacks"];
  const chartBars = (items, key) => {
    const max = Math.max(1, ...items.map((x) => n(x[key])));
    return (
      <div className="bars">
        {items.map((x, i) => (
          <div className="bar-row" key={`${x.label}-${i}`}>
            <span>{x.label}</span>
            <div>
              <i style={{ width: `${(100 * n(x[key])) / max}%` }} />
            </div>
            <b>{fmt(x[key])}</b>
          </div>
        ))}
      </div>
    );
  };
  const title = page === "Predictions" ? "Create Prediction" : page;
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">CF</div>
          <div>
            <strong>Canteen Desk</strong>
            <span>Food waste intelligence</span>
          </div>
        </div>
        <p className="side-label">WORKSPACE</p>
        <nav>
          {PAGES.map((p, i) => (
            <button
              key={p}
              className={page === p ? "nav-item active" : "nav-item"}
              onClick={() => go(p)}
            >
              <span>{PAGE_ICONS[i]}</span>
              {p}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <span className="status-dot" /> Canteen admin workspace
        </div>
      </aside>
      <main className="main-area">
        <header className="topbar">
          <div>
            Workspace <span>/</span> {title}
          </div>
          <div className="admin-chip">
            <b>A</b> Administrator
          </div>
        </header>
        <div className="page-content">
          {error && (
            <div className="alert error">
              {error}
              <button onClick={() => setError("")}>×</button>
            </div>
          )}
          {success && (
            <div className="alert success">
              {success}
              <button onClick={() => setSuccess("")}>×</button>
            </div>
          )}
          {page === "Overview" && (
            <>
              <div className="welcome-row">
                <div>
                  <p className="eyebrow">CANTEEN OPERATIONS</p>
                  <h1>Overview Dashboard</h1>
                  <p className="subheading">
                    Plan preparation, record actual outcomes and understand food
                    waste.
                  </p>
                </div>
                <button
                  className="primary-button"
                  onClick={() => {
                    setForm(emptyForm);
                    setPrediction(null);
                    setSavedPrediction(null);
                    go("Predictions");
                  }}
                >
                  ＋ Create Prediction
                </button>
              </div>
              <div className="metric-grid">
                <Metric
                  label="Total Prepared (kg)"
                  value={fmt(overviewTotals.kg.prepared)}
                  unit="kg"
                  icon="▣"
                />
                <Metric
                  label="Total Prepared (pieces)"
                  value={fmt(overviewTotals.pieces.prepared)}
                  unit="pieces"
                  icon="▣"
                />
                <Metric
                  label="Total Estimated Excess / Wastage (kg)"
                  value={fmt(overviewTotals.kg.estimated_excess)}
                  unit="kg · estimate, not measured waste"
                  icon="♧"
                />
                <Metric
                  label="Total Estimated Excess / Wastage (pieces)"
                  value={fmt(overviewTotals.pieces.estimated_excess)}
                  unit="pieces · estimate, not measured waste"
                  icon="♧"
                />
                <Metric
                  label="Total Unmet Demand (kg)"
                  value={fmt(overviewTotals.kg.unmet_demand)}
                  unit="kg"
                />
                <Metric
                  label="Total Unmet Demand (pieces)"
                  value={fmt(overviewTotals.pieces.unmet_demand)}
                  unit="pieces"
                />
              </div>
              <p className="footnote">
                Prepared totals use each latest administrator-confirmed
                quantity. Estimated excess and demand compare the initial plan
                with the ML recommendation.
              </p>
              <div className="section-heading">
                <div>
                  <p className="eyebrow">QUICK ACTIONS</p>
                  <h2>Manage canteen operations</h2>
                </div>
              </div>
              <div className="quick-grid">
                {[
                  [
                    "Predictions",
                    "Create a demand-based preparation recommendation.",
                    "✳",
                  ],
                ].map(([p, d, ic]) => (
                  <button className="quick-card" key={p} onClick={() => go(p)}>
                    <span>{ic}</span>
                    <b>{p}</b>
                    <small>{d}</small>
                    <em>Open page →</em>
                  </button>
                ))}
              </div>
              <p className="footnote">
                Dashboard totals use saved end-of-day records only. Empty
                records are shown as zero; no sample statistics are inserted.
              </p>
            </>
          )}
          {page === "Predictions" && (
            <>
              <PageHead
                eyebrow="MORNING PLANNING"
                title="Create Prediction"
                desc="Compare the initial plan with the trained model recommendation. The administrator makes the final decision."
              />
              <form className="panel" onSubmit={runPrediction}>
                <div className="form-grid">
                  <Field label="Date">
                    <input
                      type="date"
                      required
                      value={form.date}
                      onChange={(e) => updateForm("date", e.target.value)}
                    />
                  </Field>
                  <Field label="Weekday">
                    <input
                      readOnly
                      value={
                        form.date
                          ? new Date(
                              `${form.date}T00:00:00`,
                            ).toLocaleDateString("en-IN", { weekday: "long" })
                          : "Auto-calculated"
                      }
                    />
                  </Field>
                  <Field label="Meal Period">
                    <select
                      value={form.meal_type}
                      onChange={(e) => updateForm("meal_type", e.target.value)}
                    >
                      {mealOptions.map((x) => (
                        <option key={x}>{x}</option>
                      ))}
                    </select>
                  </Field>
                  <Field label="Food Item">
                    <select
                      required
                      value={form.food_item}
                      onChange={(e) => updateForm("food_item", e.target.value)}
                    >
                      <option value="">Select a food item</option>
                      {mealFoods.map((x) => (
                        <option key={x.name}>{x.name}</option>
                      ))}
                    </select>
                  </Field>
                  <Field label="Initially Planned Quantity">
                    <input
                      type="number"
                      min="0"
                      step={selectedFood?.unit === "pieces" ? "1" : "0.01"}
                      required
                      value={form.planned_quantity}
                      onChange={(e) =>
                        updateForm("planned_quantity", e.target.value)
                      }
                      placeholder="Enter planned quantity"
                    />
                  </Field>
                  <Field label="Measurement Unit">
                    <input
                      readOnly
                      value={selectedFood?.unit || "Auto-filled"}
                    />
                  </Field>
                  <Field label="Event Type">
                    <select
                      value={form.event_type}
                      onChange={(e) => updateForm("event_type", e.target.value)}
                    >
                      {(
                        options?.event_types || [
                          "None",
                          "Exam",
                          "Sports",
                          "Cultural",
                        ]
                      ).map((x) => (
                        <option key={x} value={x}>
                          {x === "None" ? "Normal Day" : x}
                        </option>
                      ))}
                    </select>
                  </Field>
                  {form.event_type === "Exam" && (
                    <Field label="Exam Type">
                      <select
                        value={form.exam_type}
                        onChange={(e) =>
                          updateForm("exam_type", e.target.value)
                        }
                      >
                        {(options?.exam_types || ["None", "IA", "SEE"]).map(
                          (x) => (
                            <option key={x}>{x}</option>
                          ),
                        )}
                      </select>
                    </Field>
                  )}
                </div>
                <button
                  className="primary-button"
                  disabled={busy || !form.food_item || !form.planned_quantity}
                >
                  {busy ? "Generating…" : "Create Prediction →"}
                </button>
              </form>
              {prediction && (
                <div className="panel result-panel">
                  <p className="eyebrow">FOOD ITEM</p>
                  <h2>{form.food_item}</h2>
                  <div className="compare-grid">
                    <Metric
                      label="Your Planned Quantity"
                      value={fmt(form.planned_quantity)}
                      unit={prediction.measurement_unit}
                    />
                    <Metric
                      label={
                        planOutcome.estimated_excess > 0
                          ? "Estimated Excess"
                          : planOutcome.unmet_demand > 0
                            ? "Unmet Demand"
                            : "No Estimated Excess or Unmet Demand"
                      }
                      value={fmt(
                        Math.max(
                          planOutcome.estimated_excess,
                          planOutcome.unmet_demand,
                        ),
                      )}
                      unit={prediction.measurement_unit}
                    />
                    <Metric
                      label="ML Suggested Preparation"
                      value={fmt(prediction.predicted_quantity)}
                      unit={prediction.measurement_unit}
                    />
                  </div>
                  <div className="explanation">
                    <b>Recommendation explanation</b>
                    <p>
                      The trained Random Forest model estimates preparation
                      quantity using date, weekday, meal period, event type,
                      exam type and food item, plus historical attendance
                      estimates when selected by evaluation. A plan above the
                      recommendation shows estimated excess; a plan below it
                      shows unmet demand. These are planning estimates, not
                      measured or guaranteed food waste.
                    </p>
                  </div>
                  {prediction.attendance_estimates && (
                    <section className="attendance-estimates">
                      <h3>Historical attendance estimates</h3>
                      <p className="footnote">
                        Estimated from earlier records with similar weekday,
                        event and exam conditions. These are estimates, not
                        actual recorded attendance.
                      </p>
                      <div className="compare-grid">
                        {ATTENDANCE_DISPLAY.map(({ key, label, unit }) => (
                          <Metric
                            key={key}
                            label={label}
                            value={fmt(prediction.attendance_estimates[key])}
                            unit={unit}
                          />
                        ))}
                      </div>
                    </section>
                  )}
                  <Field label="Final Preparation Quantity (administrator decision)">
                    <input
                      type="number"
                      min="0"
                      step={prediction.measurement_unit === "pieces" ? "1" : "0.01"}
                      value={finalQty}
                      onChange={(e) => setFinalQty(e.target.value)}
                    />
                  </Field>
                  <button
                    className="primary-button"
                    disabled={
                      busy ||
                      !isValidQuantity(
                        form.planned_quantity,
                        prediction.measurement_unit,
                      ) ||
                      !isValidQuantity(finalQty, prediction.measurement_unit)
                    }
                    onClick={confirmPrediction}
                  >
                    Confirm & Save
                  </button>
                  <div className="outcome-entry">
                    <Field label={`Actual Preparation (${prediction.measurement_unit})`}>
                      <input
                        type="number"
                        min="0"
                        step={prediction.measurement_unit === "pieces" ? "1" : "0.01"}
                        required
                        value={actualPreparation}
                        onChange={(e) => {
                          setActualPreparation(e.target.value);
                          setSavedOutcome(null);
                        }}
                        placeholder="Enter the physical quantity prepared"
                      />
                    </Field>
                    {actualPreparation !== "" &&
                      prediction.measurement_unit === "pieces" &&
                      !Number.isInteger(actualPreparationNumber) && (
                        <p className="validation-note">
                          Piece quantities must be whole numbers.
                        </p>
                      )}
                    {quantityOutcome && (
                      <div className="compare-grid">
                        <Metric
                          label="Required Quantity"
                          value={fmt(quantityOutcome.required_quantity)}
                          unit={prediction.measurement_unit}
                        />
                        <Metric
                          label="Actual Prepared"
                          value={fmt(quantityOutcome.actual_preparation)}
                          unit={prediction.measurement_unit}
                        />
                        <Metric
                          label="Unmet Demand"
                          value={fmt(quantityOutcome.quantity_demand)}
                          unit={prediction.measurement_unit}
                        />
                        <Metric
                          label="Calculated Excess"
                          value={fmt(quantityOutcome.quantity_excess)}
                          unit={prediction.measurement_unit}
                        />
                      </div>
                    )}
                    <p className="footnote">
                      Excess is the amount above the model requirement; it is
                      stored separately from measured physical wastage.
                    </p>
                    <button
                      type="button"
                      className="primary-button"
                      disabled={
                        busy || !savedPrediction || !quantityOutcome
                      }
                      onClick={saveActualOutcome}
                    >
                      {busy
                        ? "Saving…"
                        : savedPrediction
                          ? "Save Actual Outcome"
                          : "Confirm Prediction to Save Outcome"}
                    </button>
                    {savedOutcome && (
                      <div className="success-panel persisted-outcome">
                        <b>Verified saved outcome</b>
                        <p>
                          Actual prepared:{" "}
                          {fmt(savedOutcome.actual_preparation)}{" "}
                          {prediction.measurement_unit}; unmet demand:{" "}
                          {fmt(savedOutcome.quantity_demand)}{" "}
                          {prediction.measurement_unit}; calculated excess:{" "}
                          {fmt(savedOutcome.quantity_excess)}{" "}
                          {prediction.measurement_unit}.
                        </p>
                      </div>
                    )}
                  </div>
                </div>
              )}
              {savedPrediction && (
                <div className="panel success-panel">
                  <b>Prediction saved successfully</b>
                  <p>Your preparation recommendation has been saved.</p>
                </div>
              )}
            </>
          )}
          {page === "Food Items" && (
            <>
              <PageHead
                eyebrow="MENU REFERENCE"
                title="Food Items"
                desc="Model-supported menu items and their meal periods, categories and measurement units."
              />
              <div className="toolbar">
                <input
                  placeholder="Search food items…"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
                <button
                  className="primary-button"
                  onClick={() => {
                    setFoodEditing(false);
                    setFoodForm({
                      name: "",
                      meal_period: "Breakfast",
                      category: "Go-to-order",
                      unit: "kg",
                    });
                    setFoodModal(true);
                  }}
                >
                  ＋ Add Food Item
                </button>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Food Item</th>
                      <th>Meal Period</th>
                      <th>Category</th>
                      <th>Unit</th>
                      <th>Status</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {foods
                      .filter((x) =>
                        x.name.toLowerCase().includes(search.toLowerCase()),
                      )
                      .map((x, i) => (
                        <tr key={`${x.name}-${x.meal_period}-${i}`}>
                          <td>
                            <b>{x.name}</b>
                          </td>
                          <td>{x.meal_period}</td>
                          <td>{x.category}</td>
                          <td>{x.unit}</td>
                          <td>
                            <span className="status">
                              {x.model_supported
                                ? "Model supported"
                                : "Admin entry"}
                            </span>
                          </td>
                          <td>
                            <button
                              className="text-button"
                              onClick={() => {
                                setFoodEditing(true);
                                setFoodForm({
                                  name: x.name,
                                  meal_period: x.meal_period,
                                  category: x.category,
                                  unit: x.unit,
                                });
                                setFoodModal(true);
                              }}
                            >
                              Edit
                            </button>
                            <button
                              className="text-button"
                              onClick={() => deactivate(x.name)}
                            >
                              Deactivate
                            </button>
                          </td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
              <p className="footnote">
                Only Go-to-order menu items are intended for this workflow.
                Newly added items are stored as menu records; the existing ML
                model cannot predict them until it is retrained with those
                items.
              </p>
            </>
          )}
          {page === "Daily Records" && (
            <>
              <PageHead
                eyebrow="END-OF-DAY ENTRY"
                title="Daily Records"
                desc="Record actual preparation, sales and measured wastage after the meal."
              />
              <div className="panel">
                <div className="record-context">
                  <b>
                    {selected?.food_item ||
                      savedPrediction?.food_item ||
                      "Select a saved prediction"}
                  </b>
                  <span>
                    {selected?.date ||
                      savedPrediction?.date ||
                      "Choose a prediction below"}{" "}
                    ·{" "}
                    {selected?.meal_period ||
                      savedPrediction?.meal_period ||
                      "—"}
                  </span>
                </div>
                {!selected && !savedPrediction && (
                  <div className="field">
                    <label>Saved prediction</label>
                    <select
                      onChange={(e) =>
                        setSelected(
                          predictions.find(
                            (x) => String(x.id) === e.target.value,
                          ) || null,
                        )
                      }
                    >
                      <option value="">Select prediction</option>
                      {predictions.map((x) => (
                        <option key={x.id} value={x.id}>
                          {x.date} · {x.meal_period} · {x.food_item}
                        </option>
                      ))}
                    </select>
                  </div>
                )}
                <form onSubmit={saveDaily}>
                  <div className="form-grid">
                    {[
                      ["prepared_quantity", "Actual Quantity Prepared"],
                      ["sold_quantity", "Quantity Sold"],
                      ["wasted_quantity", "Quantity Wasted"],
                    ].map(([k, l]) => (
                      <Field key={k} label={l}>
                        <input
                          type="number"
                          min="0"
                          step="0.01"
                          required
                          value={dailyForm[k]}
                          onChange={(e) =>
                            setDailyForm((s) => ({ ...s, [k]: e.target.value }))
                          }
                        />
                      </Field>
                    ))}
                  </div>
                  <button className="primary-button">Save Daily Record</button>
                </form>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Food Item</th>
                      <th>Prepared</th>
                      <th>Sold</th>
                      <th>Wasted</th>
                    </tr>
                  </thead>
                  <tbody>
                    {daily.map((x) => (
                      <tr key={x.id}>
                        <td>{x.date}</td>
                        <td>{x.food_item}</td>
                        <td>
                          {fmt(x.prepared_quantity)} {x.unit}
                        </td>
                        <td>{fmt(x.sold_quantity)}</td>
                        <td>{fmt(x.wasted_quantity)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <button
                className="text-button"
                onClick={() => go("Historical Records")}
              >
                View Historical Records →
              </button>
            </>
          )}
          {page === "Historical Records" && (
            <>
              <PageHead
                eyebrow="SAVED OPERATIONS"
                title="Historical Records"
                desc="Compare morning plans and ML recommendations with actual end-of-day outcomes."
              />
              <Filters
                meals={mealOptions}
                foods={foods}
                meal={mealFilter}
                setMeal={setMealFilter}
                food={foodFilter}
                setFood={setFoodFilter}
                from={from}
                setFrom={setFrom}
                to={to}
                setTo={setTo}
              />
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Date / Day</th>
                      <th>Meal</th>
                      <th>Food</th>
                      <th>Initial Plan</th>
                      <th>ML Predicted</th>
                      <th>Final Confirmed</th>
                      <th>Actual Prepared</th>
                      <th>Sold</th>
                      <th>Actual Wasted</th>
                      <th>Potential Excess*</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredRecords.map((x) => (
                      <tr
                        key={x.id}
                        onClick={() => setSelected(x)}
                        className="click-row"
                      >
                        <td>
                          {x.date}
                          <small>{x.weekday}</small>
                        </td>
                        <td>{x.meal_period}</td>
                        <td>{x.food_item}</td>
                        <td>
                          {fmt(x.planned_quantity)} {x.unit}
                        </td>
                        <td>{fmt(x.predicted_quantity)}</td>
                        <td>{fmt(x.final_quantity)}</td>
                        <td>
                          {x.prepared_quantity == null
                            ? "—"
                            : fmt(x.prepared_quantity)}
                        </td>
                        <td>
                          {x.sold_quantity == null ? "—" : fmt(x.sold_quantity)}
                        </td>
                        <td>
                          {x.wasted_quantity == null
                            ? "—"
                            : fmt(x.wasted_quantity)}
                        </td>
                        <td>{fmt(x.potential_excess)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {filteredRecords.length === 0 && (
                  <p className="empty">No saved records match these filters.</p>
                )}
              </div>
              <p className="footnote">
                *Potential excess is initial plan minus ML recommendation
                (floored at zero). It is not actual waste. Actual wastage is
                entered by the administrator.
              </p>
              {selected && (
                <div className="panel detail-panel">
                  <button className="close" onClick={() => setSelected(null)}>
                    ×
                  </button>
                  <h3>Record details · {selected.food_item}</h3>
                  <p>
                    {selected.date} · {selected.meal_period}
                  </p>
                  <p>
                    Potential excess: {fmt(selected.potential_excess)}{" "}
                    {selected.unit} · Actual waste:{" "}
                    {selected.wasted_quantity == null
                      ? "Not recorded"
                      : `${fmt(selected.wasted_quantity)} ${selected.unit}`}
                  </p>
                </div>
              )}
            </>
          )}
          {page === "Data Analytics" && (
            <>
              <PageHead
                eyebrow="DATA INSIGHTS"
                title="Data Analytics"
                desc="Analytics are calculated from saved end-of-day records and confirmed predictions."
              />
              <div className="filters">
                <Field label="From">
                  <input
                    type="date"
                    value={from}
                    onChange={(e) => setFrom(e.target.value)}
                  />
                </Field>
                <Field label="To">
                  <input
                    type="date"
                    value={to}
                    onChange={(e) => setTo(e.target.value)}
                  />
                </Field>
                <Field label="Meal Period">
                  <select
                    value={mealFilter}
                    onChange={(e) => setMealFilter(e.target.value)}
                  >
                    <option>All</option>
                    {mealOptions.map((x) => (
                      <option key={x}>{x}</option>
                    ))}
                  </select>
                </Field>
              </div>
              <div className="metric-grid">
                <Metric
                  label="Total Prepared"
                  value={fmt(total("prepared_quantity"))}
                  unit="units"
                />
                <Metric
                  label="Total Sold"
                  value={fmt(total("sold_quantity"))}
                  unit="units"
                />
                <Metric
                  label="Actual Wasted"
                  value={fmt(total("wasted_quantity"))}
                  unit="units"
                />
                <Metric
                  label="Waste Percentage"
                  value={`${wastePct.toFixed(1)}%`}
                  unit="waste / prepared"
                />
              </div>
              <div className="analytics-grid">
                <section className="panel">
                  <h3>Prepared vs Sold</h3>
                  {chartBars(
                    [
                      { label: "Prepared", value: total("prepared_quantity") },
                      { label: "Sold", value: total("sold_quantity") },
                    ],
                    "value",
                  )}
                </section>
                <section className="panel">
                  <h3>Meal-wise Actual Wastage</h3>
                  {chartBars(
                    mealOptions.map((m) => ({
                      label: m,
                      value: actuals
                        .filter((x) => x.meal_period === m)
                        .reduce((s, x) => s + n(x.wasted_quantity), 0),
                    })),
                    "value",
                  )}
                </section>
                <section className="panel">
                  <h3>Most Wasted Food Items</h3>
                  {chartBars(
                    [...new Set(actuals.map((x) => x.food_item))]
                      .map((f) => ({
                        label: f,
                        value: actuals
                          .filter((x) => x.food_item === f)
                          .reduce((s, x) => s + n(x.wasted_quantity), 0),
                      }))
                      .sort((a, b) => b.value - a.value)
                      .slice(0, 6),
                    "value",
                  )}
                </section>
                <section className="panel">
                  <h3>Daily Wastage Trend</h3>
                  {chartBars(
                    [...new Set(actuals.map((x) => x.date))]
                      .sort()
                      .slice(-10)
                      .map((d) => ({
                        label: d,
                        value: actuals
                          .filter((x) => x.date === d)
                          .reduce((s, x) => s + n(x.wasted_quantity), 0),
                      })),
                    "value",
                  )}
                </section>
                <section className="panel">
                  <h3>Calculated Excess by Food Item</h3>
                  {chartBars(
                    [...new Set(actuals.map((x) => x.food_item))]
                      .map((food) => ({
                        label: food,
                        value: actuals
                          .filter((x) => x.food_item === food)
                          .reduce(
                            (sum, x) => sum + n(x.quantity_excess),
                            0,
                          ),
                      }))
                      .sort((a, b) => b.value - a.value)
                      .slice(0, 6),
                    "value",
                  )}
                  <p className="footnote">
                    Calculated excess is the amount above the saved model
                    requirement; it is not confirmed physical waste.
                  </p>
                </section>
              </div>
              <div className="panel">
                <h3>Initial Plan vs ML Prediction vs Actual Prepared</h3>
                {chartBars(
                  filteredRecords.map((x) => ({
                    label: `${x.date} · ${x.food_item}`,
                    value:
                      x.prepared_quantity == null
                        ? x.predicted_quantity
                        : x.prepared_quantity,
                  })),
                  "value",
                )}
                <p className="footnote">
                  This comparison uses the latest saved record per prediction.
                  No model accuracy or estimated actual waste is fabricated.
                  Potential plan excess and calculated preparation excess are
                  not model outputs of confirmed waste.
                </p>
              </div>
            </>
          )}
        </div>
      </main>
      {foodModal && (
        <div className="modal-backdrop">
          <form className="modal panel" onSubmit={saveFood}>
            <button
              type="button"
              className="close"
              onClick={() => setFoodModal(false)}
            >
              ×
            </button>
            <h2>{foodEditing ? "Edit Food Item" : "Add Food Item"}</h2>
            <div className="form-grid">
              <Field label="Food Name">
                <input
                  required
                  readOnly={foodEditing}
                  value={foodForm.name}
                  onChange={(e) =>
                    setFoodForm((s) => ({ ...s, name: e.target.value }))
                  }
                />
              </Field>
              <Field label="Meal Period">
                <select
                  value={foodForm.meal_period}
                  onChange={(e) =>
                    setFoodForm((s) => ({ ...s, meal_period: e.target.value }))
                  }
                >
                  {mealOptions.map((x) => (
                    <option key={x}>{x}</option>
                  ))}
                </select>
              </Field>
              <Field label="Category">
                <select
                  value={foodForm.category}
                  onChange={(e) =>
                    setFoodForm((s) => ({ ...s, category: e.target.value }))
                  }
                >
                  <option>Go-to-order</option>
                  <option>Prepared Food</option>
                  <option>Made to Order</option>
                </select>
              </Field>
              <Field label="Measurement Unit">
                <select
                  value={foodForm.unit}
                  onChange={(e) =>
                    setFoodForm((s) => ({ ...s, unit: e.target.value }))
                  }
                >
                  <option>kg</option>
                  <option>pieces</option>
                </select>
              </Field>
            </div>
            <button className="primary-button">Save Food Item</button>
          </form>
        </div>
      )}
    </div>
  );
}
function Metric({ label, value, unit, icon }) {
  return (
    <article className="metric-card">
      <span>{icon || "◈"}</span>
      <small>{label}</small>
      <strong>{value}</strong>
      <em>{unit}</em>
    </article>
  );
}
function PageHead({ eyebrow, title, desc }) {
  return (
    <div className="page-heading">
      <p className="eyebrow">{eyebrow}</p>
      <h1>{title}</h1>
      <p className="subheading">{desc}</p>
    </div>
  );
}
function Field({ label, children }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  );
}
function Filters({
  meals,
  foods,
  meal,
  setMeal,
  food,
  setFood,
  from,
  setFrom,
  to,
  setTo,
}) {
  return (
    <div className="filters">
      <Field label="From">
        <input
          type="date"
          value={from}
          onChange={(e) => setFrom(e.target.value)}
        />
      </Field>
      <Field label="To">
        <input type="date" value={to} onChange={(e) => setTo(e.target.value)} />
      </Field>
      <Field label="Meal Period">
        <select value={meal} onChange={(e) => setMeal(e.target.value)}>
          <option>All</option>
          {meals.map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </Field>
      <Field label="Food Item">
        <select value={food} onChange={(e) => setFood(e.target.value)}>
          <option>All</option>
          {[...new Set(foods.map((x) => x.name))].map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </Field>
    </div>
  );
}
export default App;
