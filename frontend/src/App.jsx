
import { useState } from "react";
import "./App.css";

function App() {
  const [formData, setFormData] = useState({
    date: "",
    meal: "Lunch",
    canteen_section: "A",
    food_category: "Rice",
  });

  const [prediction, setPrediction] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleChange = (e) => {
    setFormData({
      ...formData,
      [e.target.name]: e.target.value,
    });
  };

  const handlePredict = async (e) => {
    e.preventDefault();
    setLoading(true);
    setPrediction(null);
    setError("");

    try {
      const response = await fetch("http://127.0.0.1:8000/predict", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(formData),
      });

      const result = await response.json();

      if (!response.ok) {
        throw new Error("Unable to generate prediction.");
      }

      setPrediction(result.predicted_wastage_kg);
    } catch (err) {
      setError(err.message || "Backend connection failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="app">
      <header className="navbar">
        <h2>PlateWise</h2>
        <span>Food Wastage Prediction System</span>
      </header>

      <main className="container">
        <section className="intro">
          <h1>Food Wastage Prediction</h1>
          <p>
            Estimate potential food wastage based on meal and canteen details.
          </p>
        </section>

        <form className="prediction-form" onSubmit={handlePredict}>
          <div className="form-group">
            <label>Date</label>
            <input
              type="date"
              name="date"
              value={formData.date}
              onChange={handleChange}
              required
            />
          </div>

          <div className="form-group">
            <label>Meal</label>
            <select name="meal" value={formData.meal} onChange={handleChange}>
              <option>Breakfast</option>
              <option>Lunch</option>
              <option>Dinner</option>
            </select>
          </div>

          <div className="form-group">
            <label>Canteen Section</label>
            <select
              name="canteen_section"
              value={formData.canteen_section}
              onChange={handleChange}
            >
              <option>A</option>
              <option>B</option>
              <option>C</option>
              <option>D</option>
            </select>
          </div>

          <div className="form-group">
            <label>Food Category</label>
            <select
              name="food_category"
              value={formData.food_category}
              onChange={handleChange}
            >
              <option>Rice</option>
              <option>Vegetables</option>
              <option>Meat</option>
              <option>Soup</option>
            </select>
          </div>

          <button type="submit" disabled={loading}>
            {loading ? "Predicting..." : "Predict Wastage"}
          </button>
        </form>

        {prediction !== null && (
          <div className="result">
            <p>Predicted Food Wastage</p>
            <h2>{prediction} kg</h2>
          </div>
        )}

        {error && <p className="error">{error}</p>}
      </main>
    </div>
  );
}

export default App;
