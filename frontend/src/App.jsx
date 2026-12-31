import { useEffect, useMemo, useState } from "react";
import "./App.css";

const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

const localToday = () => {
  const date = new Date();
  const offset = date.getTimezoneOffset();
  return new Date(date.getTime() - offset * 60000).toISOString().slice(0, 10);
};

const fmt = (value) =>
  Number(value || 0).toLocaleString("en-IN", {
    maximumFractionDigits: 2,
  });

const EXPLANATIONS = {
  Sports: {
    excess:
      "Sports days usually mean more food is needed. But preparing more than customers actually need can leave extra food on the counter. A smaller preparation closer to the recommended quantity can help reduce wastage.",
    unmet:
      "Food demand is usually higher during sports events. Preparing more helps ensure that everyone gets enough food. The recommended quantity can help avoid running out.",
  },
  Cultural: {
    excess:
      "On college days, food sales are generally higher. Still, preparing more than necessary can result in leftovers. Following the recommended quantity can help prevent unnecessary food waste.",
    unmet:
      "College day celebrations usually increase the need for food in the canteen. If preparation is too limited, some customers may not get what they want. Consider preparing the recommended quantity.",
  },
  "College Day": {
    excess:
      "On college days, food sales are generally higher. Still, preparing more than necessary can result in leftovers. Following the recommended quantity can help prevent unnecessary food waste.",
    unmet:
      "College day celebrations usually increase the need for food in the canteen. If preparation is too limited, some customers may not get what they want. Consider preparing the recommended quantity.",
  },
  Exam: {
    excess:
      "During exams, many students spend less time at the canteen. Preparing the usual larger quantities can leave food unused. Preparing closer to the recommended quantity can help reduce waste.",
    unmet:
      "Even though canteen visits are generally lower during exams, this food may still be in demand. Make sure enough is prepared by following the recommended quantity.",
  },
  Normal: {
    excess:
      "Food sales can go up or down on a normal day. Preparing more than customers need may leave extra food at the end of the meal. Consider the recommended quantity to avoid unnecessary leftovers.",
    unmet:
      "Demand on a normal day is not always the same. If too little is prepared, customers may miss out on this food. Preparing the recommended quantity can help meet their needs.",
  },
};

function getPredictionExplanation(
  eventType,
  plannedQuantity,
  predictedQuantity,
  unit,
) {
  if (plannedQuantity === predictedQuantity) {
    return `Your planned quantity of ${fmt(plannedQuantity)} ${unit} matches the recommended preparation.`;
  }

  const normalizedEventType =
    eventType === "Cultural" ? "Cultural" : eventType;
  const eventExplanations =
    EXPLANATIONS[normalizedEventType] || EXPLANATIONS.Normal;

  return plannedQuantity > predictedQuantity
    ? eventExplanations.excess
    : eventExplanations.unmet;
}

async function api(path, options = {}) {
  const response = await fetch(`${API}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || data.message || "Request failed");
  }
  return data;
}

function App() {
  const [page, setPage] = useState("Overview");
  const [options, setOptions] = useState(null);
  const [foods, setFoods] = useState([]);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busy, setBusy] = useState(false);

  const [overviewDate, setOverviewDate] = useState(localToday());
  const [overview, setOverview] = useState({
    totals: {
      kg: { prepared: 0, estimated_excess: 0, unmet_demand: 0 },
      pieces: { prepared: 0, estimated_excess: 0, unmet_demand: 0 },
    },
    table: [],
  });

  const [form, setForm] = useState({
    date: localToday(),
    meal_period: "Lunch",
    food_item: "",
    planned_quantity: "",
    event_type: "Normal",
    exam_type: "None",
  });
  const [eventDetails, setEventDetails] = useState({
    exists: false,
    event_type: "Normal",
    exam_type: "None",
  });
  const [eventEditing, setEventEditing] = useState(false);
  const [prediction, setPrediction] = useState(null);
  const [finalQuantity, setFinalQuantity] = useState("");
  const [savedPredictionId, setSavedPredictionId] = useState(null);
  const [savedRecords, setSavedRecords] = useState([]);
  const [drafts, setDrafts] = useState({});

  const mealFoods = useMemo(
    () =>
      foods.filter(
        (item) =>
          item.active &&
          item.meal_period === form.meal_period &&
          item.model_supported,
      ),
    [foods, form.meal_period],
  );

  const selectedFood = foods.find(
    (item) =>
      item.name === form.food_item &&
      item.meal_period === form.meal_period,
  );

  const loadOverview = async (date) => {
    try {
      const data = await api(`/api/overview?date=${date}`);
      setOverview(data);
      setError("");
    } catch (err) {
      setError(err.message);
    }
  };

  const loadPredictions = async (date) => {
    try {
      const records = await api(`/api/predictions?date=${date}`);
      setSavedRecords(records);
      setDrafts((current) => {
        const next = {};
        records.forEach((record) => {
          next[record.id] = current[record.id] || {
            final_quantity:
              record.final_quantity == null
                ? ""
                : String(record.final_quantity),
            outcome:
              record.actual_wastage != null
                ? "Wastage"
                : record.actual_unmet_demand != null
                  ? "Demand"
                  : "None",
            amount:
              record.actual_wastage != null
                ? String(record.actual_wastage)
                : record.actual_unmet_demand != null
                  ? String(record.actual_unmet_demand)
                  : "",
          };
        });
        return next;
      });
    } catch (err) {
      setError(err.message);
    }
  };

  const loadDateDetails = async (date) => {
    try {
      const event = await api(`/api/daily-events/${date}`);
      setEventDetails(event);
      setForm((current) => ({
        ...current,
        event_type: event.event_type,
        exam_type: event.exam_type,
      }));
      setEventEditing(!event.exists);
      await loadPredictions(date);
      setError("");
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    Promise.all([api("/api/options"), api("/api/food-items")])
      .then(([optionData, foodData]) => {
        setOptions(optionData);
        setFoods(foodData);
      })
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    loadOverview(overviewDate);
  }, [overviewDate]);

  useEffect(() => {
    loadDateDetails(form.date);
  }, [form.date]);

  const updateForm = (key, value) =>
    setForm((current) => ({
      ...current,
      [key]: value,
      ...(key === "meal_period" ? { food_item: "" } : {}),
    }));

  const submitEventDetails = async () => {
    if (form.event_type === "Exam" && (!form.exam_type || form.exam_type === "None")) {
      setError("Select an exam type.");
      return;
    }
    try {
      setBusy(true);
      const saved = await api(`/api/daily-events/${form.date}`, {
        method: "PUT",
        body: JSON.stringify({
          event_type: form.event_type,
          exam_type: form.event_type === "Exam" ? form.exam_type : "None",
        }),
      });
      setEventDetails({ ...saved, exists: true });
      setEventEditing(false);
      setSuccess("Event details saved.");
      setError("");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const runPrediction = async (event) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    setSuccess("");
    setPrediction(null);
    setFinalQuantity("");
    setSavedPredictionId(null);

    try {
      const savedEvent = await api(`/api/daily-events/${form.date}`);
      const modelEvent = savedEvent.event_type === "Normal"
        ? "None"
        : savedEvent.event_type;
      if (!savedEvent.exists) {
        throw new Error("Submit Event Details for this date before creating a prediction.");
      }

      const result = await api("/api/predict", {
        method: "POST",
        body: JSON.stringify({
          date: form.date,
          meal_type: form.meal_period,
          food_item: form.food_item,
          product_type: selectedFood.category,
          event_type: modelEvent,
          exam_type: savedEvent.event_type === "Exam" ? savedEvent.exam_type : "None",
        }),
      });

      const saved = await api("/api/predictions", {
        method: "POST",
        body: JSON.stringify({
          date: form.date,
          meal_period: form.meal_period,
          food_item: form.food_item,
          unit: result.measurement_unit,
          planned_quantity: Number(form.planned_quantity),
          predicted_quantity: result.predicted_quantity,
          event_type: savedEvent.event_type,
          exam_type: savedEvent.event_type === "Exam" ? savedEvent.exam_type : "None",
        }),
      });

      setPrediction(result);
      setFinalQuantity(String(saved.final_quantity == null ? "" : saved.final_quantity));
      setSavedPredictionId(saved.id);
      setSuccess("Prediction generated and saved. Confirm the final preparation quantity.");
      await loadPredictions(form.date);
      await loadOverview(form.date);
      setDrafts((current) => ({
        ...current,
        [saved.id]: {
          final_quantity: "",
          outcome: "None",
          amount: "",
        },
      }));
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const updateDraft = (recordId, key, value) => {
    setDrafts((current) => ({
      ...current,
      [recordId]: {
        final_quantity: "",
        outcome: "None",
        amount: "",
        ...(current[recordId] || {}),
        [key]: value,
      },
    }));
  };

  const confirmFinal = async (recordId) => {
    const draft = drafts[recordId];
    if (draft?.final_quantity === "" || draft?.final_quantity == null) {
      setError("Enter a final preparation quantity before confirming.");
      return;
    }

    try {
      await api(`/api/predictions/${recordId}/confirm`, {
        method: "PATCH",
        body: JSON.stringify({
          final_quantity: Number(draft.final_quantity),
        }),
      });
      setSuccess("Final preparation quantity confirmed.");
      await loadPredictions(form.date);
      await loadOverview(form.date);
    } catch (err) {
      setError(err.message);
    }
  };

  const confirmCardFinal = async () => {
    if (savedPredictionId == null || finalQuantity === "" || finalQuantity == null) {
      setError("Enter a final preparation quantity before confirming.");
      return;
    }
    try {
      await api(`/api/predictions/${savedPredictionId}/confirm`, {
        method: "PATCH",
        body: JSON.stringify({ final_quantity: Number(finalQuantity) }),
      });
      setSuccess("Final preparation quantity confirmed.");
      await loadPredictions(form.date);
      await loadOverview(form.date);
    } catch (err) {
      setError(err.message);
    }
  };

  const saveOutcome = async (recordId) => {
    const draft = drafts[recordId];
    const outcome = draft?.outcome || "None";
    let actualWastage = null;
    let actualDemand = null;

    if (outcome !== "None") {
      if (draft?.amount === "" || draft?.amount == null) {
        setError(`Enter the actual ${outcome === "Wastage" ? "wastage" : "unmet demand"} quantity.`);
        return;
      }
      if (outcome === "Wastage") actualWastage = Number(draft.amount);
      if (outcome === "Demand") actualDemand = Number(draft.amount);
    }

    try {
      await api(`/api/predictions/${recordId}/outcome`, {
        method: "PATCH",
        body: JSON.stringify({
          actual_wastage: actualWastage,
          actual_unmet_demand: actualDemand,
        }),
      });
      setSuccess(outcome === "None" ? "Outcome cleared." : "Actual outcome saved.");
      await loadPredictions(form.date);
      await loadOverview(form.date);
    } catch (err) {
      setError(err.message);
    }
  };

  const go = (nextPage) => {
    setPage(nextPage);
    setError("");
    setSuccess("");
  };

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
          {["Overview", "Predictions"].map((item, index) => (
            <button
              key={item}
              className={page === item ? "nav-item active" : "nav-item"}
              onClick={() => go(item)}
            >
              <span>{["⌂", "✳"][index]}</span>
              {item}
            </button>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <span className="status-dot" /> Canteen admin workspace
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div>Workspace <span>/</span> {page}</div>
          <div className="admin-chip"><b>A</b> Administrator</div>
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
              <PageHead
                eyebrow="CANTEEN OPERATIONS"
                title="Overview Dashboard"
                desc="Date-filtered preparation and prediction accuracy."
              />
              <div className="panel">
                <Field label="Overview Date">
                  <input
                    type="date"
                    value={overviewDate}
                    onChange={(event) => setOverviewDate(event.target.value)}
                  />
                </Field>
              </div>

              <div className="section-heading">
                <div>
                  <p className="eyebrow">SELECTED DATE · {overviewDate}</p>
                  <h2>Daily summary</h2>
                </div>
              </div>

              <div className="metric-grid">
                <Metric label="Total Prepared" value={fmt(overview.totals.kg.prepared)} unit="kg" icon="▣" />
                <Metric label="Total Prepared" value={fmt(overview.totals.pieces.prepared)} unit="pieces" icon="▣" />
                <Metric label="Total Estimated Excess / Wastage" value={fmt(overview.totals.kg.estimated_excess)} unit="kg" icon="♧" />
                <Metric label="Total Estimated Excess / Wastage" value={fmt(overview.totals.pieces.estimated_excess)} unit="pieces" icon="♧" />
              </div>
              <div className="metric-grid">
                <Metric label="Total Unmet Demand" value={fmt(overview.totals.kg.unmet_demand)} unit="kg" icon="↗" />
                <Metric label="Total Unmet Demand" value={fmt(overview.totals.pieces.unmet_demand)} unit="pieces" icon="↗" />
              </div>

              <section className="panel">
                <h2>Food-wise Prediction Accuracy</h2>
                <div className="table-wrap">
                  <table>
                    <thead>
                      <tr>
                        <th>Food Item</th>
                        <th>Unit</th>
                        <th>Predicted</th>
                        <th>Actual Prepared</th>
                        <th>Actual Wastage</th>
                        <th>Actual Demand</th>
                        <th>Prediction Accuracy</th>
                      </tr>
                    </thead>
                    <tbody>
                      {overview.table.map((row) => (
                        <tr key={row.id}>
                          <td><b>{row.food_item}</b></td>
                          <td>{row.unit}</td>
                          <td>{fmt(row.predicted)}</td>
                          <td>{row.actual_prepared == null ? "—" : fmt(row.actual_prepared)}</td>
                          <td>{row.actual_wastage == null ? "—" : fmt(row.actual_wastage)}</td>
                          <td>{row.actual_demand == null ? "—" : fmt(row.actual_demand)}</td>
                          <td>{row.prediction_accuracy}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {overview.table.length === 0 && (
                    <p className="empty">No predictions saved for this date.</p>
                  )}
                </div>
              </section>
            </>
          )}

          {page === "Predictions" && (
            <>
              <PageHead
                eyebrow="MORNING PLANNING"
                title="Create Prediction"
                desc="Generate a recommendation, confirm final preparation, and enter the actual outcome."
              />

              <section className="panel">
                <div className="form-grid">
                  <Field label="Date">
                    <input
                      type="date"
                      required
                      value={form.date}
                      onChange={(event) => updateForm("date", event.target.value)}
                    />
                  </Field>
                  <Field label="Weekday">
                    <input
                      readOnly
                      value={
                        form.date
                          ? new Date(`${form.date}T00:00:00`).toLocaleDateString("en-IN", { weekday: "long" })
                          : ""
                      }
                    />
                  </Field>
                  {eventEditing ? (
                    <>
                      <Field label="Event Type">
                        <select
                          value={form.event_type}
                          onChange={(event) =>
                            updateForm(
                              "event_type",
                              event.target.value,
                            )
                          }
                        >
                          {["Normal", "Sports", "Cultural", "Exam"].map((item) => (
                            <option key={item}>{item}</option>
                          ))}
                        </select>
                      </Field>
                      {form.event_type === "Exam" && (
                        <Field label="Exam Type">
                          <select
                            value={form.exam_type}
                            onChange={(event) => updateForm("exam_type", event.target.value)}
                          >
                            {(options?.exam_types || ["IA", "SEE"]).map((item) => (
                              <option key={item}>{item}</option>
                            ))}
                          </select>
                        </Field>
                      )}
                    </>
                  ) : (
                    <>
                      <Field label="Event Type">
                        <input readOnly value={eventDetails.event_type} />
                      </Field>
                      {eventDetails.event_type === "Exam" && (
                        <Field label="Exam Type">
                          <input readOnly value={eventDetails.exam_type} />
                        </Field>
                      )}
                    </>
                  )}
                </div>
                {eventEditing ? (
                  <button
                    type="button"
                    className="primary-button"
                    disabled={busy}
                    onClick={submitEventDetails}
                  >
                    {busy ? "Saving…" : "Submit Event Details"}
                  </button>
                ) : (
                  <button
                    type="button"
                    className="secondary-button"
                    onClick={() => setEventEditing(true)}
                  >
                    Edit Event Details
                  </button>
                )}
              </section>

              <form className="panel" onSubmit={runPrediction}>
                <div className="form-grid">
                  <Field label="Meal Period">
                    <select
                      value={form.meal_period}
                      onChange={(event) => updateForm("meal_period", event.target.value)}
                    >
                      {(options?.meal_types || ["Breakfast", "Lunch", "Snacks"]).map((item) => (
                        <option key={item}>{item}</option>
                      ))}
                    </select>
                  </Field>
                  <Field label="Food Item">
                    <select
                      required
                      value={form.food_item}
                      onChange={(event) => updateForm("food_item", event.target.value)}
                    >
                      <option value="">Select a food item</option>
                      {mealFoods.map((item) => (
                        <option key={item.name}>{item.name}</option>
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
                      onChange={(event) =>
                        updateForm("planned_quantity", event.target.value)
                      }
                      placeholder="Enter planned quantity"
                    />
                  </Field>
                  <Field label="Measurement Unit">
                    <input readOnly value={selectedFood?.unit || "Auto-filled"} />
                  </Field>
                </div>
                <button
                  className="primary-button"
                  disabled={
                    busy ||
                    !form.food_item ||
                    !form.planned_quantity
                  }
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
                      label={
                        Number(form.planned_quantity) > Number(prediction.predicted_quantity)
                          ? "Waste Prediction"
                          : Number(form.planned_quantity) < Number(prediction.predicted_quantity)
                            ? "Demand Prediction"
                            : "No Estimated Excess or Unmet Demand"
                      }
                      value={fmt(
                        Math.abs(
                          Number(form.planned_quantity) -
                          Number(prediction.predicted_quantity),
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
                  <Field label="Final Preparation Quantity (administrator decision)">
                    <input
                      type="number"
                      min="0"
                      step={prediction.measurement_unit === "pieces" ? "1" : "0.01"}
                      value={finalQuantity}
                      onChange={(event) => setFinalQuantity(event.target.value)}
                    />
                  </Field>
                  <div className="explanation">
                    <b>Why this much preparation?</b>
                    <p>
                      {getPredictionExplanation(
                        eventDetails.event_type,
                        Number(form.planned_quantity),
                        Number(prediction.predicted_quantity),
                        prediction.measurement_unit,
                      )}
                    </p>
                  </div>
                  <button
                    type="button"
                    className="primary-button"
                    disabled={
                      !finalQuantity ||
                      savedPredictionId == null
                    }
                    onClick={confirmCardFinal}
                  >
                    Confirm & Save
                  </button>
                </div>
              )}

              {savedRecords.length > 0 && (
                <section className="panel">
                  <h2>Actual Outcomes</h2>
                  <p className="subheading">
                    Enter, edit or clear actual wastage or unmet demand after the meal.
                  </p>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Food Item</th>
                          <th>Actual Wastage / Demand</th>
                          <th>Amount</th>
                          <th>Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {savedRecords.map((record) => {
                          const draft = drafts[record.id] || {
                            outcome: "None",
                            amount: "",
                          };
                          return (
                            <tr key={record.id}>
                              <td><b>{record.food_item}</b></td>
                              <td>
                                <select
                                  aria-label={`${record.food_item} actual outcome`}
                                  value={draft.outcome}
                                  onChange={(event) =>
                                    updateDraft(record.id, "outcome", event.target.value)
                                  }
                                >
                                  <option value="None">None / Pending</option>
                                  <option value="Wastage">Actual Wastage</option>
                                  <option value="Demand">Actual Unmet Demand</option>
                                </select>
                              </td>
                              <td>
                                {draft.outcome === "None" ? (
                                  "—"
                                ) : (
                                  <input
                                    aria-label={`${record.food_item} actual outcome amount`}
                                    type="number"
                                    min="0"
                                    step="0.01"
                                    value={draft.amount}
                                    onChange={(event) =>
                                      updateDraft(record.id, "amount", event.target.value)
                                    }
                                  />
                                )}
                              </td>
                              <td>
                                <button
                                  type="button"
                                  className="text-button"
                                  onClick={() => saveOutcome(record.id)}
                                >
                                  Save Outcome
                                </button>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </section>
              )}
            </>
          )}
        </div>
      </main>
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

export default App;
