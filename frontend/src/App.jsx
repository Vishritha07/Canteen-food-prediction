
import { useEffect, useMemo, useState } from "react";
import "./App.css";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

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

function formatDate(dateValue) {
  if (!dateValue) return "";
  const [year, month, day] = dateValue.split("-");
  return `${day}/${month}/${year}`;
}

function getDay(dateValue) {
  if (!dateValue) return "";

  const date = new Date(`${dateValue}T00:00:00`);

  return new Intl.DateTimeFormat("en-IN", {
    weekday: "long",
  }).format(date);
}

function App() {
  const [activePage, setActivePage] = useState("Overview");

  const [apiOptions, setApiOptions] = useState(null);
  const [optionsLoading, setOptionsLoading] = useState(true);
  const [optionsError, setOptionsError] = useState("");

  const [form, setForm] = useState({
    date: "",
    meal_type: "Lunch",
    food_item: "",
    event_type: "None",
    exam_type: "None",
  });

  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [search, setSearch] = useState("");

  // Load prediction options from the backend.
  useEffect(() => {
    const loadOptions = async () => {
      try {
        setOptionsLoading(true);
        setOptionsError("");

        const response = await fetch(`${API_BASE_URL}/api/options`);

        if (!response.ok) {
          throw new Error("Unable to load prediction options.");
        }

        const data = await response.json();
        setApiOptions(data);
      } catch (err) {
        setOptionsError(
          err.message || "Could not connect to the backend."
        );
      } finally {
        setOptionsLoading(false);
      }
    };

    loadOptions();
  }, []);

  // Get the food items supported by the backend.
  const supportedFoods = useMemo(() => {
    if (!apiOptions?.food_details) return [];

    return Object.entries(apiOptions.food_details).map(
      ([name, details]) => ({
        name,
        category: details.product_types?.[0] || "Prepared Food",
        unit: details.measurement_unit,
      })
    );
  }, [apiOptions]);

  const selectedFood = supportedFoods.find(
    (item) => item.name === form.food_item
  );

  // Keep your friend's meal-based filtering while showing
  // only food items supported by the prediction backend.
  const mealFoodItems = useMemo(
    () =>
      FOOD_ITEMS.filter(
        (item) =>
          item.meals.includes(form.meal_type) &&
          supportedFoods.some((food) => food.name === item.name)
      ).map((item) => ({
        ...item,
        ...supportedFoods.find((food) => food.name === item.name),
      })),
    [form.meal_type, supportedFoods]
  );

  // Food list used in the Food Items page.
  const foodList = useMemo(
    () =>
      FOOD_ITEMS.filter((item) =>
        item.name.toLowerCase().includes(search.toLowerCase())
      ),
    [search]
  );

  // Update form fields.
  const update = (field, value) => {
    setForm((current) => ({
      ...current,
      [field]: value,
      ...(field === "meal_type" ? { food_item: "" } : {}),
      ...(field === "event_type" && value !== "Exam"
        ? { exam_type: "None" }
        : {}),
    }));

    setResult(null);
    setError("");
  };

  // Send prediction request to FastAPI.
  const handleSubmit = async (event) => {
    event.preventDefault();

    setLoading(true);
    setResult(null);
    setError("");

    const payload = {
      date: form.date,
      meal_type: form.meal_type,
      food_item: form.food_item,
      product_type: selectedFood?.category || "Prepared Food",
      event_type: form.event_type,
      exam_type: form.event_type === "Exam" ? form.exam_type : "None",
    };

    try {
      const response = await fetch(`${API_BASE_URL}/api/predict`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(payload),
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        const message =
          typeof data.detail === "string"
            ? data.detail
            : JSON.stringify(data.detail || data);

        throw new Error(message || "Prediction request failed.");
      }

      const quantity =
        data.predicted_preparation_quantity ??
        data.predicted_quantity ??
        data.quantity_to_prepare;

      if (quantity === undefined || quantity === null) {
        throw new Error(
          "Prediction quantity was not found in the API response."
        );
      }

      setResult({
        quantity,
        unit: data.unit || selectedFood?.unit || "portions",
      });
    } catch (err) {
      setError(
        err.message || "Could not connect to the prediction service."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">VC</div>
          <div>
            <strong>Canteen Desk</strong>
            <span>Food preparation system</span>
          </div>
        </div>

        <div className="side-label">WORKSPACE</div>

        <nav className="side-nav" aria-label="Main navigation">
          <button
            className={
              activePage === "Overview" ? "nav-item active" : "nav-item"
            }
            onClick={() => setActivePage("Overview")}
          >
            <span>⌂</span> Overview
          </button>

          <button
            className={
              activePage === "New Prediction"
                ? "nav-item active"
                : "nav-item"
            }
            onClick={() => setActivePage("New Prediction")}
          >
            <span>✳</span> New prediction
          </button>

          <button
            className={
              activePage === "Food Items" ? "nav-item active" : "nav-item"
            }
            onClick={() => setActivePage("Food Items")}
          >
            <span>▦</span> Food items <em>31</em>
          </button>
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-note">
            <span className="status-dot" /> Single-campus workspace
          </div>
          <span className="sidebar-version">VCET · Canteen admin</span>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div className="breadcrumb">
            Workspace <span>/</span> {activePage}
          </div>

          <div className="admin-chip">
            <div className="avatar">A</div>
            <span>Admin</span>
          </div>
        </header>

        {/* OVERVIEW PAGE */}
        {activePage === "Overview" && (
          <section className="page-content">
            <div className="welcome-row">
              <div>
                <p className="eyebrow">CANTEEN OPERATIONS</p>
                <h1>
                  Good day, Admin <span>☀</span>
                </h1>
                <p className="subheading">
                  Plan food preparation with date, menu and campus event
                  details.
                </p>
              </div>

              <button
                className="primary-button"
                onClick={() => setActivePage("New Prediction")}
              >
                ＋ Create prediction
              </button>
            </div>

            <div className="overview-grid">
              <article className="info-card accent-card">
                <div className="card-icon">✳</div>
                <p className="card-kicker">PREDICTION WORKSPACE</p>
                <h2>Prepare the right amount.</h2>
                <p>
                  Estimate how much of each menu item the canteen should
                  prepare for a selected day and meal.
                </p>
                <button
                  className="text-button"
                  onClick={() => setActivePage("New Prediction")}
                >
                  Start a prediction <span>→</span>
                </button>
              </article>

              <article className="info-card">
                <div className="card-topline">
                  <span className="card-icon soft">▦</span>
                  <span className="tiny-tag">MENU DATA</span>
                </div>
                <strong className="big-number">31</strong>
                <h3>Food items</h3>
                <p>Food choices available in the canteen menu.</p>
                <button
                  className="text-button"
                  onClick={() => setActivePage("Food Items")}
                >
                  Browse food list <span>→</span>
                </button>
              </article>

              <article className="info-card">
                <div className="card-topline">
                  <span className="card-icon soft">◷</span>
                  <span className="tiny-tag">INPUT OPTIONS</span>
                </div>
                <strong className="big-number">
                  {apiOptions?.meal_types?.length ?? 3}
                </strong>
                <h3>Meal periods</h3>
                <p>Available meal periods for prediction.</p>
                <div className="pill-row">
                  {(apiOptions?.meal_types || [
                    "Breakfast",
                    "Lunch",
                    "Snacks",
                  ]).map((meal) => (
                    <span key={meal}>{meal}</span>
                  ))}
                </div>
              </article>
            </div>

            <div className="section-heading">
              <div>
                <p className="eyebrow">HOW IT WORKS</p>
                <h2>From schedule to preparation plan</h2>
              </div>
            </div>

            <div className="steps-grid">
              <div className="step-card">
                <span>01</span>
                <div>
                  <h3>Choose a date</h3>
                  <p>The weekday is calculated automatically.</p>
                </div>
              </div>

              <div className="step-card">
                <span>02</span>
                <div>
                  <h3>Select the menu</h3>
                  <p>
                    Select from {supportedFoods.length || 15} supported food
                    items.
                  </p>
                </div>
              </div>

              <div className="step-card">
                <span>03</span>
                <div>
                  <h3>Add campus context</h3>
                  <p>Choose an event and IA/SEE when applicable.</p>
                </div>
              </div>
            </div>

            <p className="data-footnote">
              Dataset note: the supplied workbook contains synthetic practice
              estimates, not actual canteen transactions.
            </p>
          </section>
        )}

        {/* NEW PREDICTION PAGE */}
        {activePage === "New Prediction" && (
          <section className="page-content narrow-content">
            <div className="page-heading">
              <p className="eyebrow">FOOD PREPARATION</p>
              <h1>New prediction</h1>
              <p className="subheading">
                Enter the day’s details to estimate the quantity to prepare.
              </p>
            </div>

            {optionsLoading && (
              <div className="info-card">Loading prediction options...</div>
            )}

            {optionsError && (
              <div className="error-card">
                <strong>Backend connection failed</strong>
                <p>{optionsError}</p>
                <small>
                  Check that FastAPI is running at {API_BASE_URL}.
                </small>
              </div>
            )}

            {!optionsLoading && apiOptions && (
              <form className="form-card" onSubmit={handleSubmit}>
                <div className="form-section-title">
                  <span>01</span>
                  <div>
                    <h2>Schedule details</h2>
                    <p>Select the date and meal period.</p>
                  </div>
                </div>

                <div className="form-grid">
                  <label className="field">
                    <span>
                      Date <b>*</b>
                    </span>
                    <input
                      type="date"
                      value={form.date}
                      onChange={(e) => update("date", e.target.value)}
                      required
                    />
                    <small>
                      {form.date
                        ? `Displayed as ${formatDate(form.date)}`
                        : "Choose the prediction date"}
                    </small>
                  </label>

                  <label className="field">
                    <span>Day of the week</span>
                    <input
                      value={getDay(form.date)}
                      placeholder="Auto-calculated from date"
                      readOnly
                    />
                    <small>Calculated automatically</small>
                  </label>

                  <label className="field full-field">
                    <span>
                      Meal period <b>*</b>
                    </span>
                    <select
                      value={form.meal_type}
                      onChange={(e) => update("meal_type", e.target.value)}
                      required
                    >
                      {apiOptions.meal_types.map((meal) => (
                        <option key={meal} value={meal}>
                          {meal}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>

                <div className="form-divider" />

                <div className="form-section-title">
                  <span>02</span>
                  <div>
                    <h2>Food selection</h2>
                    <p>Choose an item supported by the prediction model.</p>
                  </div>
                </div>

                <div className="form-grid">
                  <label className="field">
                    <span>
                      Food item <b>*</b>
                    </span>
                    <select
                      value={form.food_item}
                      onChange={(e) => update("food_item", e.target.value)}
                      required
                    >
                      <option value="">Select a food item</option>
                      {mealFoodItems.map((item) => (
                        <option key={item.name} value={item.name}>
                          {item.name}
                        </option>
                      ))}
                    </select>
                    {mealFoodItems.length === 0 && (
                      <small>
                        No supported food items are available for this meal.
                      </small>
                    )}
                  </label>

                  <label className="field">
                    <span>Food category</span>
                    <input
                      value={selectedFood?.category || ""}
                      placeholder="Auto-filled from food item"
                      readOnly
                    />
                    <small>
                      {selectedFood
                        ? `Prediction unit: ${selectedFood.unit || "Not specified"}`
                        : "Automatically determined"}
                    </small>
                  </label>
                </div>

                <div className="form-divider" />

                <div className="form-section-title">
                  <span>03</span>
                  <div>
                    <h2>Campus events</h2>
                    <p>Include events that may affect canteen demand.</p>
                  </div>
                </div>

                <div className="form-grid">
                  <label className="field">
                    <span>
                      Event type <b>*</b>
                    </span>
                    <select
                      value={form.event_type}
                      onChange={(e) => update("event_type", e.target.value)}
                      required
                    >
                      {apiOptions.event_types.map((event) => (
                        <option key={event} value={event}>
                          {event === "None" ? "Normal Day" : event}
                        </option>
                      ))}
                    </select>
                  </label>

                  {form.event_type === "Exam" && (
                    <label className="field">
                      <span>
                        Exam type <b>*</b>
                      </span>
                      <select
                        value={form.exam_type}
                        onChange={(e) => update("exam_type", e.target.value)}
                        required
                      >
                        <option value="None">Select exam type</option>
                        {apiOptions.exam_types
                          .filter((exam) => exam !== "None")
                          .map((exam) => (
                            <option key={exam} value={exam}>
                              {exam}
                            </option>
                          ))}
                      </select>
                    </label>
                  )}
                </div>

                <div className="form-actions">
                  <span className="required-note">
                    <b>*</b> Required fields
                  </span>

                  <button
                    className="primary-button"
                    type="submit"
                    disabled={
                      loading ||
                      !form.date ||
                      !form.food_item ||
                      !selectedFood ||
                      (form.event_type === "Exam" &&
                        (!form.exam_type || form.exam_type === "None"))
                    }
                  >
                    {loading ? "Generating..." : "Generate prediction →"}
                  </button>
                </div>
              </form>
            )}

            {result && (
              <div className="result-card">
                <div>
                  <p className="eyebrow">PREDICTED PREPARATION</p>
                  <h2>
                    {result.quantity} <span>{result.unit}</span>
                  </h2>
                  <p>
                    Suggested preparation quantity for {form.food_item} ·{" "}
                    {form.meal_type} · {formatDate(form.date)}
                  </p>
                </div>
                <div className="result-symbol">✓</div>
              </div>
            )}

            {error && (
              <div className="error-card">
                <strong>Prediction unavailable</strong>
                <p>{error}</p>
              </div>
            )}
          </section>
        )}

        {/* FOOD ITEMS PAGE */}
        {activePage === "Food Items" && (
          <section className="page-content">
            <div className="page-heading">
              <p className="eyebrow">MENU REFERENCE</p>
              <h1>Food items</h1>
              <p className="subheading">
                The 31 menu items and their categories.
              </p>
            </div>

            <div className="menu-toolbar">
              <div className="search-box">
                <span>⌕</span>
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search food items..."
                />
              </div>

              <span className="menu-count">
                {foodList.length} of 31 items
              </span>
            </div>

            <div className="food-grid">
              {foodList.map((item) => {
                const supported = supportedFoods.some(
                  (food) => food.name === item.name
                );

                return (
                  <article className="food-card" key={item.name}>
                    <div className="food-symbol">
                      {item.category === "Made to Order" ? "☕" : "◈"}
                    </div>

                    <div>
                      <h3>{item.name}</h3>
                      <p>{item.category}</p>

                      {!optionsLoading && (
                        <small>
                          {supported
                            ? "Prediction available"
                            : "Not supported for prediction"}
                        </small>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>

            {foodList.length === 0 && (
              <div className="empty-state">
                No food items match “{search}”.
              </div>
            )}

            <p className="data-footnote">
              Prediction is currently available for{" "}
              {supportedFoods.length || 15} food items supported by the backend.
            </p>
          </section>
        )}
      </main>
    </div>
  );
}

export default App;
