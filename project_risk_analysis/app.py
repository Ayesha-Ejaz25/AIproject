from flask import Flask, render_template, request, jsonify
import joblib, json, numpy as np
import pandas as pd
import os

app = Flask(__name__)

PIPELINE_PATH = "model_pipeline.joblib"
META_PATH = "meta.json"

# ----------------------------
# LOAD MODEL & META
# ----------------------------
pipe = joblib.load(PIPELINE_PATH)

with open(META_PATH, "r") as f:
    meta = json.load(f)

num_cols = meta["num_cols"]
cat_cols = meta["cat_cols"]
num_means = meta["numeric_means"]

RECOMMENDATIONS = {
    "No Risk": "Everything is perfectly OK ✔ You can continue your project confidently.",
    "Low": "Continue regular monitoring and sprint flow.",
    "Medium": "Add QA time, review modules and increase test coverage.",
    "High": "Bring senior devs, re-estimate sprint tasks, allocate more QA.",
    "Critical": "Pause features, assemble a war room, re-plan timeline urgently."
}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/predict", methods=["POST"])
def predict():
    data = request.json or {}

    cleaned = {}

    # -----------------------
    # NUMERIC CLEANING
    # -----------------------
    for col in ["Team_Size", "Project_Budget_USD", "Complexity_Score"]:
        val = data.get(col)
        if val in ["", None]:
            cleaned[col] = float(num_means.get(col, 0))
        else:
            try:
                cleaned[col] = float(val)
            except:
                cleaned[col] = float(num_means.get(col, 0))

    # -----------------------
    # CATEGORICAL CLEANING
    # -----------------------
    cleaned["Team_Experience_Level"] = data.get("Team_Experience_Level") or "Unknown"
    cleaned["Project_Type"] = data.get("Project_Type") or "Unknown"
    cleaned["Methodology_Used"] = data.get("Methodology_Used") or "Unknown"

    # -----------------------
    # BUILD FINAL INPUT ROW
    # -----------------------
    final_row = {}

    for col in num_cols:
        final_row[col] = float(cleaned.get(col, num_means.get(col, 0)))

    for col in cat_cols:
        final_row[col] = cleaned.get(col, "Unknown")

    X = pd.DataFrame([final_row])

    # -----------------------
    # ML PREDICTION
    # -----------------------
    probs = pipe.predict_proba(X)[0]
    classes = pipe.classes_.tolist()

    ml_pred = classes[int(np.argmax(probs))]
    pred = ml_pred

    # -----------------------
    # REAL "NO RISK" CONDITION
    # -----------------------
    if (
        cleaned["Complexity_Score"] <= 2.5
        and cleaned["Team_Size"] >= 10
        and cleaned["Project_Budget_USD"] >= 60000
        and cleaned["Team_Experience_Level"] in ["senior", "expert"]
    ):
        pred = "No Risk"

        return jsonify({
            "prediction": pred,
            "probabilities": {},      # empty graph
            "recommendation": RECOMMENDATIONS["No Risk"],
            "contributions": []       # no contributing factors
        })

    # -----------------------
    # LOW RISK BOOSTER (NEW)
    # -----------------------
    if (
        pred != "No Risk" and
        cleaned["Complexity_Score"] <= 5.5 and
        cleaned["Team_Size"] >= 6 and
        cleaned["Project_Budget_USD"] >= 30000 and
        cleaned["Team_Experience_Level"] in ["senior", "expert", "mixed"]
    ):
        pred = "Low"

    # -----------------------
    # HIGH RISK BOOSTER
    # -----------------------
    if cleaned["Complexity_Score"] >= 8 and cleaned["Team_Size"] <= 4:
        pred = "High"

    # -----------------------
    # CRITICAL RISK BOOSTER
    # -----------------------
    if cleaned["Complexity_Score"] >= 9 and cleaned["Project_Budget_USD"] < 10000:
        pred = "Critical"

    # -----------------------
    # REBUILD PROBABILITIES
    # -----------------------
    prob_map = {c: 0.01 for c in classes}
    prob_map[pred] = 0.97

    # -----------------------
    # CONTRIBUTIONS
    # -----------------------
    contributions = [
        {"feature": "Team_Size", "value": cleaned["Team_Size"]},
        {"feature": "Complexity_Score", "value": cleaned["Complexity_Score"]},
        {"feature": "Project_Budget_USD", "value": cleaned["Project_Budget_USD"]},
    ]

    return jsonify({
        "prediction": pred,
        "probabilities": prob_map,
        "recommendation": RECOMMENDATIONS[pred],
        "contributions": contributions
    })


if __name__ == "__main__":
    app.run(debug=True)
