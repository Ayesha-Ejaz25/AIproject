import json
import joblib
import pandas as pd
import numpy as np
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.metrics import classification_report, accuracy_score

DATA_PATH = Path("project_risk_raw_dataset.csv")
MODEL_PATH = Path("model_pipeline.joblib")
META_PATH = Path("meta.json")

df = pd.read_csv(DATA_PATH)

if "Project_ID" in df.columns:
    df = df.drop(columns=["Project_ID"])

target = "Risk_Level"
X = df.drop(columns=[target])
y = df[target]

num_cols = X.select_dtypes(include=["int64", "float64"]).columns.tolist()
cat_cols = X.select_dtypes(include=["object", "category"]).columns.tolist()

X_train, X_test, y_train, y_test = train_test_split(
    X, y, stratify=y, test_size=0.2, random_state=42
)

preprocessor = ColumnTransformer([
    ("num", StandardScaler(), num_cols),
    ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols)
])

clf = RandomForestClassifier(
    n_estimators=350,
    random_state=42,
    n_jobs=-1,
    class_weight="balanced_subsample"
)

pipe = Pipeline([
    ("pre", preprocessor),
    ("clf", clf)
])

print("Training model…")
pipe.fit(X_train, y_train)

pred = pipe.predict(X_test)
print(f"Accuracy: {accuracy_score(y_test, pred):.4f}")
print(classification_report(y_test, pred))

joblib.dump(pipe, MODEL_PATH)
print("Model saved.")

# META CREATION
ohe = pipe.named_steps["pre"].named_transformers_.get("cat")
num_features = num_cols
cat_features = []
if ohe:
    for i, col in enumerate(cat_cols):
        cats = ohe.categories_[i]
        cat_features.extend([f"{col}__{c}" for c in cats])

feature_names = num_features + cat_features
importances = pipe.named_steps["clf"].feature_importances_

orig_importance = {c: 0.0 for c in num_cols + cat_cols}
for fname, imp in zip(feature_names, importances):
    base = fname.split("__")[0] if "__" in fname else fname
    orig_importance[base] += imp

numeric_means = X_train[num_cols].mean().to_dict()
numeric_stds = X_train[num_cols].std(ddof=0).replace(0, 1).to_dict()

meta = {
    "num_cols": num_cols,
    "cat_cols": cat_cols,
    "top_features": sorted(orig_importance.items(), key=lambda x: x[1], reverse=True)[:12],
    "numeric_means": numeric_means,
    "numeric_stds": numeric_stds
}

with open(META_PATH, "w") as f:
    json.dump(meta, f, indent=2)

print("Meta saved.")
