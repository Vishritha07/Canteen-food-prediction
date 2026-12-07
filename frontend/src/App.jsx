
import { useMemo, useState } from "react";
import "./App.css";

const FOOD_ITEMS = [
  { name: "Ambade", category: "Prepared Food", meals: ["Breakfast"] },
  { name: "Bonde", category: "Prepared Food", meals: ["Breakfast"] },
  { name: "Buns", category: "Prepared Food", meals: ["Breakfast"] },
  { name: "Chapathi", category: "Prepared Food", meals: ["Breakfast"] },
  { name: "Chocolate", category: "Prepared Food", meals: ["Snacks"] },
  { name: "Cold Drinks", category: "Prepared Food", meals: ["Snacks"] },
  { name: "Fried Rice", category: "Prepared Food", meals: ["Lunch"] },
  { name: "Gobi Manchurian", category: "Prepared Food", meals: ["Lunch"] },
  { name: "Goli Bajje", category: "Prepared Food", meals: ["Breakfast"] },
  { name: "Ice Cream", category: "Prepared Food", meals: ["Snacks"] },
  { name: "Idli", category: "Prepared Food", meals: ["Breakfast"] },
  { name: "Masala Dosa", category: "Prepared Food", meals: ["Lunch"] },
  { name: "Meals", category: "Prepared Food", meals: ["Lunch"] },
  { name: "Neeruli Bajje", category: "Prepared Food", meals: ["Breakfast"] },
  { name: "Noodles", category: "Prepared Food", meals: ["Lunch"] },
  { name: "Parotta", category: "Prepared Food", meals: ["Breakfast"] },
  { name: "Plain Dosa", category: "Prepared Food", meals: ["Lunch"] },
  { name: "Poori", category: "Prepared Food", meals: ["Breakfast"] },
  { name: "Puffs", category: "Prepared Food", meals: ["Snacks"] },
  { name: "Pulao", category: "Prepared Food", meals: ["Lunch"] },
  { name: "Sajjige-Avalakki", category: "Prepared Food", meals: ["Breakfast"] },
  { name: "Samosa", category: "Prepared Food", meals: ["Snacks"] },
  { name: "Sandwich", category: "Prepared Food", meals: ["Snacks"] },
  { name: "Set Dosa", category: "Prepared Food", meals: ["Lunch"] },
  { name: "Coffee", category: "Made to Order", meals: ["Breakfast"] },
  { name: "Dahipoori", category: "Made to Order", meals: ["Snacks"] },
  { name: "Masalpuri", category: "Made to Order", meals: ["Snacks"] },
  { name: "Milkshakes", category: "Made to Order", meals: ["Snacks"] },
  { name: "Panipuri", category: "Made to Order", meals: ["Snacks"] },
  { name: "Sevpuri", category: "Made to Order", meals: ["Snacks"] },
  { name: "Tea", category: "Made to Order", meals: ["Breakfast"] },
];

const EVENT_OPTIONS = ["Normal Day", "Exam", "Cultural", "Sports"];
const MEAL_OPTIONS = ["Breakfast", "Lunch", "Snacks"];

function formatDate(dateValue) {
  if (!dateValue) return "";
  const [year, month, day] = dateValue.split("-");
  return `${day}/${month}/${year}`;
}

function getDay(dateValue) {
  if (!dateValue) return "";
  const date = new Date(`${dateValue}T00:00:00`);
  return new Intl.DateTimeFormat("en-IN", { weekday: "long" }).format(date);
}

function App() {
  const [activePage, setActivePage] = useState("Overview");
  const [form, setForm] = useState({
    date: "",
    meal_type: "Lunch",
    food_item: "",
    event_type: "Normal Day",
    exam_type: "",
  });
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState("");

  const selectedFood = FOOD_ITEMS.find((item) => item.name === form.food_item);

  const mealFoodItems = useMemo(
    () => FOOD_ITEMS.filter((item) => item.meals.includes(form.meal_type)),
    [form.meal_type],
  );

  const foodList = useMemo(
    () => FOOD_ITEMS.filter((item) => item.name.toLowerCase().includes(search.toLowerCase())),
    [search],
  );

  const update = (field, value) => {
    setForm((current) => ({
      ...current,
      [field]: value,
      ...(field === "meal_type" ? { food_item: "" } : {}),
      ...(field === "event_type" && value !== "Exam" ? { exam_type: "" } : {}),
    }));
    setResult(null);
    setError("");
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setLoading(true);
    setResult(null);
    setError("");

    const payload = {
      date: form.date,
      day: getDay(form.date),
      meal_type: form.meal_type,
      food_item: form.food_item,
      product_type: selectedFood?.category ?? "",
      event_type: form.event_type === "Normal Day" ? null : form.event_type,
      exam_type: form.event_type === "Exam" ? form.exam_type : null,
    };

    try {
      const response = await fetch(`${import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"}/predict`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        const detail = typeof data.detail === "string"
          ? data.detail
          : "The backend rejected this request. Its prediction API needs to support the new food-preparation input fields.";
        throw new Error(detail);
      }

      const quantity = data.predicted_preparation_quantity ?? data.predicted_quantity ?? data.quantity_to_prepare;

      if (quantity === undefined || quantity === null) {
        throw new Error("The API responded, but did not return a predicted preparation quantity. Expected predicted_preparation_quantity.");
      }

      setResult({ quantity, unit: data.unit || "portions" });
    } catch (err) {
      setError(err.message || "Could not connect to the prediction service. Check that the backend is running.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">VC</div>
          <div><strong>Canteen Desk</strong><span>Food preparation system</span></div>
        </div>

        <div className="side-label">WORKSPACE</div>

        <nav className="side-nav" aria-label="Main navigation">
          <button className={activePage === "Overview" ? "nav-item active" : "nav-item"} onClick={() => setActivePage("Overview")}><span>⌂</span> Overview</button>
          <button className={activePage === "New Prediction" ? "nav-item active" : "nav-item"} onClick={() => setActivePage("New Prediction")}><span>✳</span> New prediction</button>
          <button className={activePage === "Food Items" ? "nav-item active" : "nav-item"} onClick={() => setActivePage("Food Items")}><span>▦</span> Food items <em>31</em></button>
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-note"><span className="status-dot" /> Single-campus workspace</div>
          <span className="sidebar-version">VCET · Canteen admin</span>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb">Workspace <span>/</span> {activePage}</div>
          <div className="admin-chip"><div className="avatar">A</div><span>Admin</span></div>
        </header>

        {activePage === "Overview" && (
          <section className="page-content">
            <div className="welcome-row">
              <div>
                <p className="eyebrow">CANTEEN OPERATIONS</p>
                <h1>Good day, Admin <span>☀</span></h1>
                <p className="subheading">Plan food preparation with date, menu and campus event details.</p>
              </div>
              <button className="primary-button" onClick={() => setActivePage("New Prediction")}>＋ Create prediction</button>
            </div>

            <div className="overview-grid">
              <article className="info-card accent-card">
                <div className="card-icon">✳</div>
                <p className="card-kicker">PREDICTION WORKSPACE</p>
                <h2>Prepare the right amount.</h2>
                <p>Estimate how much of each menu item the canteen should prepare for a selected day and meal.</p>
                <button className="text-button" onClick={() => setActivePage("New Prediction")}>Start a prediction <span>→</span></button>
              </article>

              <article className="info-card">
                <div className="card-topline"><span className="card-icon soft">▦</span><span className="tiny-tag">MENU DATA</span></div>
                <strong className="big-number">31</strong>
                <h3>Food items</h3>
                <p>Food choices loaded from the supplied canteen workbook.</p>
                <button className="text-button" onClick={() => setActivePage("Food Items")}>Browse food list <span>→</span></button>
              </article>

              <article className="info-card">
                <div className="card-topline"><span className="card-icon soft">◷</span><span className="tiny-tag">INPUT OPTIONS</span></div>
                <strong className="big-number">3</strong>
                <h3>Meal periods</h3>
                <p>Breakfast, Lunch and Snacks are available in the dataset.</p>
                <div className="pill-row"><span>Breakfast</span><span>Lunch</span><span>Snacks</span></div>
              </article>
            </div>

            <div className="section-heading">
              <div><p className="eyebrow">HOW IT WORKS</p><h2>From schedule to preparation plan</h2></div>
            </div>

            <div className="steps-grid">
              <div className="step-card"><span>01</span><div><h3>Choose a date</h3><p>The weekday is calculated automatically.</p></div></div>
              <div className="step-card"><span>02</span><div><h3>Select the menu</h3><p>Food category is filled from the workbook.</p></div></div>
              <div className="step-card"><span>03</span><div><h3>Add campus context</h3><p>Choose an event and IA/SEE when applicable.</p></div></div>
            </div>

            <p className="data-footnote">Dataset note: the supplied workbook identifies its quantities as synthetic practice estimates, not actual canteen transactions.</p>
          </section>
        )}

        {activePage === "New Prediction" && (
          <section className="page-content narrow-content">
            <div className="page-heading">
              <p className="eyebrow">FOOD PREPARATION</p>
              <h1>New prediction</h1>
              <p className="subheading">Enter the day’s details to estimate the quantity to prepare.</p>
            </div>

            <form className="form-card" onSubmit={handleSubmit}>
              <div className="form-section-title"><span>01</span><div><h2>Schedule details</h2><p>Select the date and meal period.</p></div></div>

              <div className="form-grid">
                <label className="field">
                  <span>Date <b>*</b></span>
                  <input type="date" value={form.date} onChange={(e) => update("date", e.target.value)} required />
                  <small>{form.date ? `Displayed as ${formatDate(form.date)}` : "Choose the prediction date"}</small>
                </label>

                <label className="field">
                  <span>Day of the week</span>
                  <input value={getDay(form.date)} placeholder="Auto-calculated from date" readOnly />
                  <small>Calculated automatically</small>
                </label>

                <label className="field full-field">
                  <span>Meal period <b>*</b></span>
                  <select value={form.meal_type} onChange={(e) => update("meal_type", e.target.value)}>
                    {MEAL_OPTIONS.map((meal) => <option key={meal}>{meal}</option>)}
                  </select>
                </label>
              </div>

              <div className="form-divider" />

              <div className="form-section-title"><span>02</span><div><h2>Food selection</h2><p>Choose an item from the canteen menu.</p></div></div>

              <div className="form-grid">
                <label className="field">
                  <span>Food item <b>*</b></span>
                  <select value={form.food_item} onChange={(e) => update("food_item", e.target.value)} required>
                    <option value="" disabled>Select a food item</option>
                    {mealFoodItems.map((item) => <option key={item.name} value={item.name}>{item.name}</option>)}
                  </select>
                </label>

                <label className="field">
                  <span>Food category</span>
                  <input value={selectedFood?.category || ""} placeholder="Auto-filled from food item" readOnly />
                  <small>Automatically determined</small>
                </label>
              </div>

              <div className="form-divider" />

              <div className="form-section-title"><span>03</span><div><h2>Campus events</h2><p>Include events that may affect canteen demand.</p></div></div>

              <div className="form-grid">
                <label className="field">
                  <span>Event type <b>*</b></span>
                  <select value={form.event_type} onChange={(e) => update("event_type", e.target.value)}>
                    <option>Normal Day</option>
                    <option>Exam</option>
                    <option>Cultural</option>
                    <option>Sports</option>
                  </select>
                </label>

                {form.event_type === "Exam" && (
                  <label className="field">
                    <span>Exam type <b>*</b></span>
                    <select value={form.exam_type} onChange={(e) => update("exam_type", e.target.value)} required>
                      <option value="">Select exam type</option>
                      <option value="IA">IA</option>
                      <option value="SEE">SEE</option>
                    </select>
                  </label>
                )}
              </div>

              <div className="form-actions">
                <span className="required-note"><b>*</b> Required fields</span>
                <button className="primary-button" type="submit" disabled={loading || !form.date || !form.food_item || (form.event_type === "Exam" && !form.exam_type)}>
                  {loading ? "Generating..." : "Generate prediction →"}
                </button>
              </div>
            </form>

            {result && <div className="result-card"><div><p className="eyebrow">PREDICTED PREPARATION</p><h2>{result.quantity} <span>{result.unit}</span></h2><p>Suggested preparation quantity for {form.food_item} · {form.meal_type} · {formatDate(form.date)}</p></div><div className="result-symbol">✓</div></div>}

            {error && <div className="error-card"><strong>Prediction unavailable</strong><p>{error}</p><small>The current repository backend still exposes the older food-wastage API. The new food-preparation API must be implemented before live predictions can work.</small></div>}
          </section>
        )}

        {activePage === "Food Items" && (
          <section className="page-content">
            <div className="page-heading">
              <p className="eyebrow">MENU REFERENCE</p>
              <h1>Food items</h1>
              <p className="subheading">The 31 menu items and their categories, extracted from the supplied workbook.</p>
            </div>

            <div className="menu-toolbar">
              <div className="search-box"><span>⌕</span><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search food items..." /></div>
              <span className="menu-count">{foodList.length} of 31 items</span>
            </div>

            <div className="food-grid">
              {foodList.map((item) => (
                <article className="food-card" key={item.name}>
                  <div className="food-symbol">{item.category === "Made to Order" ? "☕" : "◈"}</div>
                  <div><h3>{item.name}</h3><p>{item.category}</p></div>
                </article>
              ))}
            </div>

            {foodList.length === 0 && <div className="empty-state">No food items match “{search}”.</div>}

            <p className="data-footnote">Food names and Product_Type values are taken directly from the Dataset sheet.</p>
          </section>
        )}
      </main>
    </div>
  );
}

export default App;
