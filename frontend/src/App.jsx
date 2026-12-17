import { useCallback, useEffect, useMemo, useState } from "react";
import "./App.css";
const API = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
const PAGES = [
  "Overview",
  "Predictions",
  "Food Items",
  "Daily Records",
  "Historical Records",
  "Data Analytics",
];
const localToday = () => {
  const d = new Date();
  const offset = d.getTimezoneOffset();
  return new Date(d.getTime() - offset * 60000).toISOString().slice(0, 10);
};
const emptyForm = {
  date: localToday(),
  meal_type: "Lunch",
  food_item: "",
  planned_quantity: "",
  event_type: "None",
  exam_type: "None",
};
const n = (v) => Number(v || 0);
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
    [records, setRecords] = useState([]),
    [historicalRecords, setHistoricalRecords] = useState([]),
    [historicalPage, setHistoricalPage] = useState(1),
    [historicalTotalPages, setHistoricalTotalPages] = useState(1),
    [historicalLoading, setHistoricalLoading] = useState(false),
    [dailyDate, setDailyDate] = useState(localToday()),
    [dailyData, setDailyData] = useState({ entries: [] }),
    [todayData, setTodayData] = useState({ entries: [] }),
    [dailyValues, setDailyValues] = useState({}),
    [dailyEvent, setDailyEvent] = useState("None"),
    [dailyExam, setDailyExam] = useState("None"),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [search, setSearch] = useState(""),
    [success, setSuccess] = useState(""),
    [prediction, setPrediction] = useState(null);
  const [form, setForm] = useState(emptyForm);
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
  const loadDailyDate = async (date) => {
    try {
      const data = await api(`/api/daily-records?date=${date}`);
      setDailyData(data);
      if (date === localToday()) setTodayData(data);
      setDailyEvent(data.event_type || "None");
      setDailyExam(data.exam_type || "None");
      const values = {};
      (data.entries || []).forEach((item) => {
        const name = item.food_item || item.name;
        if (!name) return;
        const outcome = n(item.quantity_demand) > 0
          ? "Demand"
          : n(item.quantity_wasted) > 0
            ? "Wastage"
            : "Normal";
        values[name] = {
          quantity_available: item.quantity_available == null ? "" : String(item.quantity_available),
          outcome,
          quantity_wasted: item.quantity_wasted ? String(item.quantity_wasted) : "",
          quantity_demand: item.quantity_demand ? String(item.quantity_demand) : "",
        };
      });
      setDailyValues(values);
    } catch (e) {
      setError(e.message);
    }
  };
  const loadHistoricalRecords = useCallback(async (pageNumber = 1) => {
    setHistoricalLoading(true);
    try {
      const data = await api(
        `/api/historical-records?page=${pageNumber}&page_size=100`,
      );
      setHistoricalRecords(Array.isArray(data.records) ? data.records : []);
      setHistoricalPage(Number(data.page) || pageNumber);
      setHistoricalTotalPages(Math.max(1, Number(data.total_pages) || 1));
      setError("");
    } catch (e) {
      setHistoricalRecords([]);
      setError(`Unable to load historical records: ${e.message}`);
    } finally {
      setHistoricalLoading(false);
    }
  }, []);

  useEffect(() => {
    if (page === "Historical Records") {
      loadHistoricalRecords(historicalPage);
    }
  }, [page, historicalPage, loadHistoricalRecords]);

  const refresh = async () => {
    try {
      const [o, f, r] = await Promise.all([
        api("/api/options"),
        api("/api/food-items"),
        api("/api/records"),
      ]);
      setOptions(o);
      setFoods(f);
      setRecords(r);
      await loadDailyDate(localToday());
      setDailyDate(localToday());
      setError("");
    } catch (e) {
      setError(`${e.message}. Start the FastAPI backend and refresh.`);
    }
  };
  useEffect(() => {
    refresh();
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
    () => records.filter((r) =>
      (mealFilter === "All" || r.meal_period === mealFilter) &&
      (foodFilter === "All" || r.food_item === foodFilter) &&
      (!from || r.date >= from) && (!to || r.date <= to),
    ),
    [records, mealFilter, foodFilter, from, to],
  );
  const todayItems = todayData.entries || [];
  const dailyItems = dailyData.entries || [];
  const unitTotal = (unit, key) => todayItems
    .filter((item) => (item.unit || item.measurement_unit || "").toLowerCase() === unit)
    .reduce((sum, item) => sum + n(item[key]), 0);
  const todayKg = {
    prepared: unitTotal("kg", "quantity_available"),
    waste: unitTotal("kg", "quantity_wasted"),
    demand: unitTotal("kg", "quantity_demand"),
  };
  const todayPieces = {
    prepared: unitTotal("pieces", "quantity_available"),
    waste: unitTotal("pieces", "quantity_wasted"),
    demand: unitTotal("pieces", "quantity_demand"),
  };
  const todayRecorded = todayItems.filter((item) => item.recorded);
  const go = (p) => {
    setPage(p);
    setSuccess("");
    setError("");
  };
  const updateForm = (k, v) =>
    setForm((s) => ({
      ...s,
      [k]: v,
      ...(k === "meal_type" ? { food_item: "" } : {}),
    }));
  const runPrediction = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    setPrediction(null);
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
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };
  const updateDailyValue = (foodItem, key, value) => {
    setDailyValues((current) => ({
      ...current,
      [foodItem]: { quantity_available: "", outcome: "Normal", quantity_wasted: "", quantity_demand: "", ...(current[foodItem] || {}), [key]: value },
    }));
  };
  const saveDaily = async (e) => {
    e.preventDefault();
    const entries = dailyItems.map((item) => {
      const foodItem = item.food_item || item.name;
      const value = dailyValues[foodItem] || {};
      if (value.quantity_available === "" || value.quantity_available == null) return null;
      return {
        food_item: foodItem,
        quantity_available: n(value.quantity_available),
        outcome: value.outcome || "Normal",
        quantity_wasted: value.outcome === "Wastage" ? n(value.quantity_wasted) : 0,
        quantity_demand: value.outcome === "Demand" ? n(value.quantity_demand) : 0,
      };
    }).filter(Boolean);
    const delete_food_items = dailyItems
      .filter((item) => {
        const foodItem = item.food_item || item.name;
        return item.recorded && (dailyValues[foodItem]?.quantity_available === "" || dailyValues[foodItem]?.quantity_available == null);
      })
      .map((item) => item.food_item || item.name);
    try {
      setBusy(true);
      await api("/api/daily-records", {
        method: "POST",
        body: JSON.stringify({
          date: dailyDate,
          event_type: dailyEvent,
          exam_type: dailyEvent === "Exam" ? dailyExam : "None",
          entries,
          delete_food_items,
        }),
      });
      setSuccess("Daily records saved successfully.");
      await loadDailyDate(dailyDate);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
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
              <span>{["⌂", "✳", "▦", "◷", "▤", "▥"][i]}</span>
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
                  <p className="subheading">Today's recorded preparation, wastage and demand.</p>
                </div>
              </div>
              <div className="section-heading">
                <div>
                  <p className="eyebrow">TODAY · {localToday()}</p>
                  <h2>Daily summary</h2>
                </div>
              </div>
              <h3>Kg: </h3>
              <div className="metric-grid">
                
                <Metric label="Total Prepared" value={fmt(todayKg.prepared)} unit="kg" icon="▣" />
                <Metric label="Total Demand" value={fmt(todayKg.demand)} unit="kg" icon="↗" />
                <Metric label="Total Wastage" value={fmt(todayKg.waste)} unit="kg" icon="♧" />
              </div>
              <h3>peices: </h3>
              <div className="metric-grid">
                <Metric label="Total Prepared" value={fmt(todayPieces.prepared)} unit="pieces" icon="▣" />                
                <Metric label="Total Wastage" value={fmt(todayPieces.waste)} unit="pieces" icon="♧" />                
                <Metric label="Total Demand" value={fmt(todayPieces.demand)} unit="pieces" icon="↗" />
              </div>
              <div className="section-heading">
                <div><p className="eyebrow">QUICK ACTIONS</p><h2>Manage canteen operations</h2></div>
              </div>
              <div className="quick-grid">
                {[
                  ["Predictions", "Create a preparation quantity recommendation.", "✳"],
                  ["Daily Records", "Enter today's actual preparation and outcomes.", "◷"],
                  ["Food Items", "Review meal periods, categories and units.", "▦"],
                  ["Data Analytics", "Analyse today's recorded outcomes.", "▥"],
                ].map(([p, d, ic]) => (
                  <button className="quick-card" key={p} onClick={() => go(p)}>
                    <span>{ic}</span><b>{p}</b><small>{d}</small><em>Open page →</em>
                  </button>
                ))}
              </div>
              <p className="footnote">Only records entered for today are included. Unrecorded foods contribute zero.</p>
            </>
          )}
          {page === "Predictions" && (
            <>
              <PageHead
                eyebrow="MORNING PLANNING"
                title="Create Prediction"
                desc="Get a preparation quantity recommendation from the trained Random Forest model."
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
                  <p className="eyebrow">MODEL RECOMMENDATION · {form.food_item}</p>
                  <div className="compare-grid">
                    <Metric
                      label="Recommended Preparation"
                      value={fmt(prediction.predicted_quantity)}
                      unit={prediction.measurement_unit}
                    />
                  </div>
                  <div className="explanation">
                    <b>Recommendation explanation</b>
                    <p>
                      This is the quantity recommended for preparation by the trained Random Forest model. It is not a measurement of actual wastage or unmet demand. Record the actual outcome separately in Daily Records after preparation.
                    </p>
                  </div>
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
                eyebrow="DAILY OUTCOME ENTRY"
                title="Daily Records"
                desc="Enter prepared quantity and choose whether the outcome was normal, wastage or unmet demand."
              />
              <div className="panel daily-entry-panel">
                <form onSubmit={saveDaily}>
                  <div className="form-grid">
                    <Field label="Record Date">
                      <input type="date" value={dailyDate} onChange={(e) => { setDailyDate(e.target.value); loadDailyDate(e.target.value); }} />
                    </Field>
                    <Field label="Event Type for this date">
                      <select value={dailyEvent} onChange={(e) => setDailyEvent(e.target.value)}>
                        {(options?.event_types || ["None", "Exam", "Sports", "Cultural"]).map((x) => <option key={x} value={x}>{x === "None" ? "Normal Day" : x}</option>)}
                      </select>
                    </Field>
                    {dailyEvent === "Exam" && (
                      <Field label="Exam Type for this date">
                        <select value={dailyExam} onChange={(e) => setDailyExam(e.target.value)}>
                          {(options?.exam_types || ["None", "IA", "SEE"]).map((x) => <option key={x}>{x}</option>)}
                        </select>
                      </Field>
                    )}
                  </div>
                  <div className="table-wrap daily-table-wrap">
                    <table>
                      <thead><tr><th>Food Item</th><th>Unit</th><th>Prepared Quantity</th><th>Outcome</th><th>Wastage / Demand Amount</th></tr></thead>
                      <tbody>
                        {dailyItems.map((item) => {
                          const foodItem = item.food_item || item.name;
                          const value = dailyValues[foodItem] || { quantity_available: "", outcome: "Normal", quantity_wasted: "", quantity_demand: "" };
                          const amountKey = value.outcome === "Wastage" ? "quantity_wasted" : "quantity_demand";
                          return (
                            <tr key={foodItem}>
                              <td><b>{foodItem}</b></td>
                              <td>{item.unit || item.measurement_unit || "—"}</td>
                              <td><input aria-label={`${foodItem} prepared quantity`} type="number" min="0" step="0.01" placeholder="—" value={value.quantity_available} onChange={(e) => updateDailyValue(foodItem, "quantity_available", e.target.value)} /></td>
                              <td><select aria-label={`${foodItem} outcome`} value={value.outcome} onChange={(e) => updateDailyValue(foodItem, "outcome", e.target.value)}><option>Normal</option><option>Wastage</option><option>Demand</option></select></td>
                              <td>{value.outcome === "Normal" ? <span className="muted">Not required</span> : <input aria-label={`${foodItem} ${value.outcome.toLowerCase()} amount`} type="number" min="0" step="0.01" placeholder={`Enter ${value.outcome.toLowerCase()}`} value={value[amountKey]} onChange={(e) => updateDailyValue(foodItem, amountKey, e.target.value)} />}</td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                  <div className="daily-save-row">
                    <span className="footnote">Leave Prepared Quantity blank for foods not recorded. Saving again updates existing entries for this date.</span>
                    <button className="primary-button" disabled={busy}>{busy ? "Saving…" : "Save Daily Records"}</button>
                  </div>
                </form>
              </div>
            </>
          )}
          
{page === "Historical Records" && (
  <>
    <PageHead
      eyebrow="COMPLETE FOOD HISTORY"
      title="Historical Records"
      desc="View original historical data and daily records entered into the system."
    />

    <section className="panel">
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Date</th>
              <th>Day</th>
              <th>Meal_Type</th>
              <th>Event_Type</th>
              <th>Exam_Type</th>
              <th>Food_Item</th>
              <th>Product_Type</th>
              <th>Historical_Popularity</th>
              <th>Quantity_Available</th>
              <th>Measurement_Unit</th>
              <th>Actual_Preparation</th>
            </tr>
          </thead>
          <tbody>
            {historicalRecords.map((x, index) => (
              <tr key={x.id || `${x.date}-${x.food_item}-${index}`}>
                <td>{x.date || "—"}</td>
                <td>{x.day || x.weekday || "—"}</td>
                <td>{x.meal_type || x.meal_period || "—"}</td>
                <td>{x.event_type || "—"}</td>
                <td>{x.exam_type || "—"}</td>
                <td>{x.food_item || "—"}</td>
                <td>{x.product_type || "—"}</td>
                <td>{fmt(x.historical_popularity)}</td>
                <td>
                  {x.quantity_available == null
                    ? "—"
                    : fmt(x.quantity_available)}
                </td>
                <td>{x.measurement_unit || x.unit || "—"}</td>
                <td>
                  {x.actual_preparation == null
                    ? "—"
                    : fmt(x.actual_preparation)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {historicalLoading ? (
          <p className="empty">Loading historical records…</p>
        ) : historicalRecords.length === 0 ? (
          <p className="empty">No historical records available.</p>
        ) : null}
      </div>

      <div className="pagination">
        <button
          className="secondary-button"
          disabled={historicalLoading || historicalPage <= 1}
          onClick={() => setHistoricalPage((p) => p - 1)}
        >
          Previous
        </button>

        <span>
          Page {historicalPage} of {historicalTotalPages}
        </span>

        <button
          className="secondary-button"
          disabled={historicalLoading || historicalPage >= historicalTotalPages}
          onClick={() => setHistoricalPage((p) => p + 1)}
        >
          Next
        </button>
      </div>
    </section>
  </>
)}

          {page === "Data Analytics" && (
            <>
              <PageHead
                eyebrow="TODAY'S DATA INSIGHTS"
                title="Data Analytics"
                desc={`Analysis of daily records entered for ${localToday()}. Dataset analysis will be added separately later.`}
              />
              <div className="section-heading"><div><p className="eyebrow">TODAY · {localToday()}</p><h2>Quantity summary</h2></div></div>
              <div className="metric-grid">
                <Metric label="Prepared" value={fmt(todayKg.prepared)} unit="kg" />
                <Metric label="Prepared" value={fmt(todayPieces.prepared)} unit="pieces" />
                <Metric label="Wastage" value={fmt(todayKg.waste)} unit="kg" />
                <Metric label="Wastage" value={fmt(todayPieces.waste)} unit="pieces" />
                <Metric label="Demand" value={fmt(todayKg.demand)} unit="kg" />
                <Metric label="Demand" value={fmt(todayPieces.demand)} unit="pieces" />
              </div>
              <section className="panel analysis-table-panel">
                <h3>Food-wise analysis</h3>
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Food Item</th><th>Unit</th><th>Prepared</th><th>Wastage</th><th>Demand</th><th>Actual Preparation</th></tr></thead>
                    <tbody>
                      {todayRecorded.map((item) => (
                        <tr key={item.food_item || item.name}>
                          <td><b>{item.food_item || item.name}</b></td>
                          <td>{item.unit || item.measurement_unit || "—"}</td>
                          <td>{fmt(item.quantity_available)}</td>
                          <td>{fmt(item.quantity_wasted)}</td>
                          <td>{fmt(item.quantity_demand)}</td>
                          <td>{fmt(item.actual_preparation)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {todayRecorded.length === 0 && <p className="empty">No daily records have been entered for today.</p>}
                </div>
              </section>
              <p className="footnote">Kg and pieces are reported separately. Actual Preparation = Prepared Quantity − Wastage + Demand. No historical dataset statistics are included here.</p>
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
