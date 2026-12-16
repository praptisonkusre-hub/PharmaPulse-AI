
import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import xgboost as xgb
from sklearn.inspection import permutation_importance

# ============================================================
# PHARMAPULSE AI - DEMAND FORECAST MODEL EVALUATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "sales_data.csv"
FEATURE_PATH = BASE_DIR / "feature_info.json"
OUTPUT_DIR = BASE_DIR / "model_evaluation"

OUTPUT_DIR.mkdir(exist_ok=True)

# ------------------------------------------------------------
# 1. LOAD DATA
# ------------------------------------------------------------

print("\n===== LOADING DATA =====")

sales = pd.read_csv(DATA_PATH)
sales["date"] = pd.to_datetime(sales["date"])

required_columns = [
    "date",
    "medicine_id",
    "quantity_sold",
    "unit_price"
]

if not all(col in sales.columns for col in required_columns):
    raise ValueError("Required dataset columns are missing.")

if sales[required_columns].isnull().any().any():
    raise ValueError("Missing values found in required columns.")

if sales.duplicated(["date", "medicine_id"]).any():
    raise ValueError("Duplicate medicine-date records found.")

sales = sales.sort_values(
    ["medicine_id", "date"]
).reset_index(drop=True)

with open(FEATURE_PATH, "r") as file:
    feature_info = json.load(file)

features = feature_info["feature_columns"]
medicine_ids = feature_info["medicine_ids"]

print("Total records:", len(sales))
print("Medicines:", len(medicine_ids))
print("Date range:", sales["date"].min(), "to", sales["date"].max())

# ------------------------------------------------------------
# 2. FEATURE ENGINEERING
# ------------------------------------------------------------

print("\n===== FEATURE ENGINEERING =====")

data = sales.copy()

grouped = data.groupby("medicine_id")["quantity_sold"]

data["lag_1"] = grouped.shift(1)
data["lag_7"] = grouped.shift(7)

data["rolling_mean_7"] = grouped.transform(
    lambda values: values.shift(1).rolling(
        window=7,
        min_periods=7
    ).mean()
)

data["year"] = data["date"].dt.year
data["month"] = data["date"].dt.month
data["day"] = data["date"].dt.day
data["day_of_week"] = data["date"].dt.day_of_week
data["week_of_year"] = (
    data["date"].dt.isocalendar().week.astype(int)
)
data["is_weekend"] = (
    data["date"].dt.day_of_week >= 5
).astype(int)

for medicine_id in medicine_ids:
    data[f"medicine_id_{medicine_id}"] = (
        data["medicine_id"] == medicine_id
    ).astype(int)

data = data.dropna(
    subset=["lag_1", "lag_7", "rolling_mean_7"]
).reset_index(drop=True)

X = data[features].astype(float)
y = data["quantity_sold"].astype(float)

# ------------------------------------------------------------
# 3. CHRONOLOGICAL TRAIN-TEST SPLIT
# ------------------------------------------------------------

print("\n===== CHRONOLOGICAL SPLIT =====")

unique_dates = sorted(data["date"].unique())

split_index = int(len(unique_dates) * 0.80)
split_date = pd.Timestamp(unique_dates[split_index])

train_mask = data["date"] < split_date
test_mask = data["date"] >= split_date

X_train = X.loc[train_mask]
X_test = X.loc[test_mask]

y_train = y.loc[train_mask]
y_test = y.loc[test_mask]

test_data = data.loc[test_mask].copy()

print("Training end:", data.loc[train_mask, "date"].max())
print("Testing start:", test_data["date"].min())
print("Training rows:", len(X_train))
print("Testing rows:", len(X_test))

if X_train.empty or X_test.empty:
    raise ValueError("Training or testing dataset is empty.")

# ------------------------------------------------------------
# 4. MOVING AVERAGE BASELINE
# ------------------------------------------------------------

print("\n===== MOVING AVERAGE BASELINE =====")

baseline_predictions = data.loc[
    test_mask, "rolling_mean_7"
].to_numpy()

# ------------------------------------------------------------
# 5. TRAIN A NEW XGBOOST MODEL
# ------------------------------------------------------------

print("\n===== TRAINING XGBOOST =====")

model = xgb.XGBRegressor(
    objective="reg:squarederror",
    n_estimators=300,
    learning_rate=0.05,
    max_depth=4,
    min_child_weight=3,
    subsample=0.8,
    colsample_bytree=0.8,
    reg_lambda=1.0,
    random_state=42,
    n_jobs=-1
)

model.fit(X_train, y_train)

# ------------------------------------------------------------
# PERMUTATION FEATURE IMPORTANCE
# ------------------------------------------------------------

print("\n===== PERMUTATION FEATURE IMPORTANCE =====")

permutation_result = permutation_importance(
    model,
    X_test,
    y_test,
    scoring="neg_mean_absolute_error",
    n_repeats=10,
    random_state=42,
    n_jobs=-1
)

permutation_df = pd.DataFrame({
    "Feature": X_test.columns,
    "Importance_Mean": permutation_result.importances_mean,
    "Importance_Std": permutation_result.importances_std
})

permutation_df = permutation_df.sort_values(
    by="Importance_Mean",
    ascending=False
)

print("\nPermutation Importance:")
print(permutation_df.round(4).to_string(index=False))

permutation_df.to_csv(
    OUTPUT_DIR / "permutation_feature_importance.csv",
    index=False
)

# Plot top 15 features

top_features = permutation_df.head(15).sort_values(
    by="Importance_Mean"
)

plt.figure(figsize=(10, 7))

plt.barh(
    top_features["Feature"],
    top_features["Importance_Mean"],
    xerr=top_features["Importance_Std"]
)

plt.title("XGBoost Permutation Feature Importance")
plt.xlabel("Decrease in Model Performance After Shuffling")
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "permutation_feature_importance.png",
    dpi=150
)

plt.close()

print("\nPermutation importance completed.")


xgb_predictions = model.predict(X_test)

# Demand cannot be negative.
xgb_predictions = np.maximum(xgb_predictions, 0)

# ------------------------------------------------------------
# 6. EVALUATION METRICS
# ------------------------------------------------------------

def calculate_metrics(actual, predicted):

    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    errors = actual - predicted

    mae = np.mean(np.abs(errors))
    rmse = np.sqrt(np.mean(errors ** 2))

    nonzero_mask = actual != 0

    if nonzero_mask.any():
        mape = np.mean(
            np.abs(
                errors[nonzero_mask] / actual[nonzero_mask]
            )
        ) * 100
    else:
        mape = np.nan

    total_actual = np.sum(np.abs(actual))

    wape = (
        np.sum(np.abs(errors)) / total_actual * 100
        if total_actual != 0
        else np.nan
    )

    return {
        "MAE": mae,
        "RMSE": rmse,
        "MAPE_percent": mape,
        "WAPE_percent": wape
    }


baseline_metrics = calculate_metrics(
    y_test,
    baseline_predictions
)

xgb_metrics = calculate_metrics(
    y_test,
    xgb_predictions
)

# ------------------------------------------------------------
# TRAINING VS TESTING PERFORMANCE
# ------------------------------------------------------------

print("\n===== TRAINING VS TESTING PERFORMANCE =====")

train_predictions = model.predict(X_train)
train_predictions = np.maximum(train_predictions, 0)

train_metrics = calculate_metrics(
    y_train,
    train_predictions
)

test_metrics = calculate_metrics(
    y_test,
    xgb_predictions
)

train_test_comparison = pd.DataFrame({
    "Training": train_metrics,
    "Testing": test_metrics
}).T

print("\nXGBoost Training vs Testing:")
print(train_test_comparison.round(4).to_string())

train_test_comparison.to_csv(
    OUTPUT_DIR / "training_vs_testing.csv"
)

# Training and testing MAE visualization

plt.figure(figsize=(8, 5))

plt.bar(
    ["Training MAE", "Testing MAE"],
    [
        train_metrics["MAE"],
        test_metrics["MAE"]
    ]
)

plt.title("XGBoost Training vs Testing MAE")
plt.ylabel("Mean Absolute Error")
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "training_vs_testing.png",
    dpi=150
)

plt.close()


comparison = pd.DataFrame(
    {
        "Moving Average": baseline_metrics,
        "XGBoost": xgb_metrics
    }
).T

print("\n===== MODEL PERFORMANCE COMPARISON =====")
print(comparison.round(4).to_string())

comparison.to_csv(
    OUTPUT_DIR / "model_comparison.csv"
)

# ------------------------------------------------------------
# 7. SAVE ACTUAL VS PREDICTED RESULTS
# ------------------------------------------------------------

results = test_data[
    ["date", "medicine_id", "quantity_sold"]
].copy()

results = results.rename(
    columns={"quantity_sold": "actual_demand"}
)

results["moving_average_prediction"] = baseline_predictions
results["xgboost_prediction"] = xgb_predictions

results.to_csv(
    OUTPUT_DIR / "actual_vs_predicted.csv",
    index=False
)


# ------------------------------------------------------------
# 8. MEDICINE-WISE MODEL EVALUATION
# ------------------------------------------------------------

print("\n===== MEDICINE-WISE EVALUATION =====")

medicine_metrics = []

for medicine_id, medicine_data in results.groupby("medicine_id"):

    actual = medicine_data["actual_demand"].to_numpy()

    moving_avg = medicine_data[
        "moving_average_prediction"
    ].to_numpy()

    xgb_pred = medicine_data[
        "xgboost_prediction"
    ].to_numpy()

    ma_metrics = calculate_metrics(actual, moving_avg)
    xgb_med_metrics = calculate_metrics(actual, xgb_pred)

    medicine_metrics.append({
        "medicine_id": medicine_id,
        "test_records": len(medicine_data),
        "MA_MAE": ma_metrics["MAE"],
        "XGB_MAE": xgb_med_metrics["MAE"],
        "MA_RMSE": ma_metrics["RMSE"],
        "XGB_RMSE": xgb_med_metrics["RMSE"],
        "MA_MAPE_percent": ma_metrics["MAPE_percent"],
        "XGB_MAPE_percent": xgb_med_metrics["MAPE_percent"],
        "MA_WAPE_percent": ma_metrics["WAPE_percent"],
        "XGB_WAPE_percent": xgb_med_metrics["WAPE_percent"]
    })

medicine_comparison = pd.DataFrame(medicine_metrics)

medicine_comparison["Better_Model"] = np.where(
    medicine_comparison["XGB_MAE"] <
    medicine_comparison["MA_MAE"],
    "XGBoost",
    "Moving Average"
)

medicine_comparison.to_csv(
    OUTPUT_DIR / "medicine_wise_evaluation.csv",
    index=False
)

print("\n===== MEDICINE-WISE MAE COMPARISON =====")

print(
    medicine_comparison[
        ["medicine_id", "MA_MAE", "XGB_MAE", "Better_Model"]
    ].round(3).to_string(index=False)
)

# ------------------------------------------------------------
# 9. MEDICINE-WISE ACTUAL VS PREDICTED GRAPHS
# ------------------------------------------------------------

print("\n===== GENERATING MEDICINE-WISE GRAPHS =====")

medicine_list = sorted(results["medicine_id"].unique())

fig, axes = plt.subplots(
    nrows=5,
    ncols=2,
    figsize=(16, 20)
)

axes = axes.flatten()

for index, medicine_id in enumerate(medicine_list):

    medicine_data = (
        results[results["medicine_id"] == medicine_id]
        .sort_values("date")
    )

    ax = axes[index]

    ax.plot(
        medicine_data["date"],
        medicine_data["actual_demand"],
        label="Actual",
        linewidth=1.5
    )

    ax.plot(
        medicine_data["date"],
        medicine_data["moving_average_prediction"],
        label="Moving Average",
        linewidth=1.2
    )

    ax.plot(
        medicine_data["date"],
        medicine_data["xgboost_prediction"],
        label="XGBoost",
        linewidth=1.2
    )

    ax.set_title(f"Medicine: {medicine_id}")
    ax.set_xlabel("Date")
    ax.set_ylabel("Units Sold")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)

fig.suptitle(
    "Medicine-wise Actual vs Predicted Demand",
    fontsize=16
)

plt.tight_layout(rect=[0, 0, 1, 0.97])

plt.savefig(
    OUTPUT_DIR / "medicine_wise_predictions.png",
    dpi=150
)

plt.close()

print("Medicine-wise evaluation completed.")


# ------------------------------------------------------------
# 8. ACTUAL VS PREDICTED VISUALIZATION
# ------------------------------------------------------------

print("\n===== GENERATING PREDICTION GRAPH =====")

# Aggregate daily demand across medicines.
daily_results = results.groupby("date").agg(
    actual_demand=("actual_demand", "sum"),
    moving_average_prediction=(
        "moving_average_prediction", "sum"
    ),
    xgboost_prediction=("xgboost_prediction", "sum")
)

plt.figure(figsize=(13, 6))

plt.plot(
    daily_results.index,
    daily_results["actual_demand"],
    label="Actual Demand"
)

plt.plot(
    daily_results.index,
    daily_results["moving_average_prediction"],
    label="Moving Average"
)

plt.plot(
    daily_results.index,
    daily_results["xgboost_prediction"],
    label="XGBoost"
)

plt.title("Actual vs Predicted Daily Medicine Demand")
plt.xlabel("Date")
plt.ylabel("Total Units Sold")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "actual_vs_predicted.png",
    dpi=150
)

plt.close()

# ------------------------------------------------------------
# 9. FEATURE IMPORTANCE
# ------------------------------------------------------------

print("\n===== GENERATING FEATURE IMPORTANCE =====")

importance = pd.DataFrame({
    "feature": features,
    "importance": model.feature_importances_
})

importance = importance.sort_values(
    "importance",
    ascending=False
)

importance.to_csv(
    OUTPUT_DIR / "feature_importance.csv",
    index=False
)

top_features = importance.head(15).sort_values(
    "importance"
)

plt.figure(figsize=(10, 7))

plt.barh(
    top_features["feature"],
    top_features["importance"]
)

plt.title("XGBoost Feature Importance")
plt.xlabel("Importance Score")
plt.ylabel("Feature")
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "feature_importance.png",
    dpi=150
)

plt.close()

# ------------------------------------------------------------
# 10. SAVE EVALUATION MODEL SEPARATELY
# ------------------------------------------------------------

model.save_model(
    OUTPUT_DIR / "xgboost_evaluation_model.json"
)

# ------------------------------------------------------------
# 11. FINAL SUMMARY
# ------------------------------------------------------------

print("\n===== EVALUATION COMPLETED =====")

print("Model:", "XGBoost")
print("Training rows:", len(X_train))
print("Testing rows:", len(X_test))
print("Testing date range:",
      test_data["date"].min(),
      "to",
      test_data["date"].max())

print("\nGenerated files:")
for file_path in sorted(OUTPUT_DIR.iterdir()):
    print("-", file_path.name)

print("\nIMPORTANT:")
print("This evaluation uses synthetic historical sales data.")
print("Results are experimental, not real-world validation.")