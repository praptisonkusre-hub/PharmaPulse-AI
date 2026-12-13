
import pandas as pd
import numpy as np
import json
import xgboost as xgb

# ---------------------------------
# 1. Load model and feature details
# ---------------------------------

model = xgb.XGBRegressor()
model.load_model("xgboost_demand_model.json")

with open("feature_info.json", "r") as file:
    feature_info = json.load(file)

features = feature_info["feature_columns"]
medicine_ids = feature_info["medicine_ids"]

# ---------------------------------
# 2. Load historical sales data
# ---------------------------------

sales = pd.read_csv("sales_data.csv")

sales["date"] = pd.to_datetime(sales["date"])
sales = sales.sort_values(["medicine_id", "date"])

required_columns = [
    "date", "medicine_id", "quantity_sold", "unit_price"
]

if not all(col in sales.columns for col in required_columns):
    raise ValueError("Required columns are missing from sales_data.csv")

# ---------------------------------
# 3. Generate next 7 days forecast
# ---------------------------------


last_date = sales["date"].max()

today = pd.Timestamp.today().normalize()

forecast_start = max(
    last_date.normalize(),
    today
) + pd.Timedelta(days=1)

forecast_dates = pd.date_range(
    start=forecast_start,
    periods=7,
    freq="D"
)

print("TODAY:", pd.Timestamp.today().normalize())
print("LATEST SALES DATE:", last_date)
print("FORECAST START:", forecast_dates[0])
print("FORECAST END:", forecast_dates[-1])

print("Latest Historical Sales Date:", last_date.date())
print("Forecast Starting Date:", forecast_dates[0].date())
print("Forecast Ending Date:", forecast_dates[-1].date())


forecast_results = []

for medicine_id in medicine_ids:

    medicine_data = sales[
        sales["medicine_id"] == medicine_id
    ].sort_values("date")

    history = medicine_data["quantity_sold"].astype(float).tolist()

    if len(history) < 7:
        print(f"Skipping {medicine_id}: insufficient history")
        continue

    unit_price = float(medicine_data["unit_price"].iloc[-1])

    for forecast_date in forecast_dates:

        feature_row = {
            "unit_price": unit_price,
            "year": forecast_date.year,
            "month": forecast_date.month,
            "day": forecast_date.day,
            "day_of_week": forecast_date.dayofweek,
            "week_of_year": int(forecast_date.isocalendar().week),
            "is_weekend": int(forecast_date.dayofweek >= 5),
            "lag_1": history[-1],
            "lag_7": history[-7],
            "rolling_mean_7": float(np.mean(history[-7:]))
        }

        # One-hot encode medicine ID
        for mid in medicine_ids:
            feature_row[f"medicine_id_{mid}"] = int(
                medicine_id == mid
            )

        # Keep exact training feature order
        input_data = pd.DataFrame(
            [[feature_row.get(col, 0) for col in features]],
            columns=features
        )

        predicted_quantity = float(model.predict(input_data)[0])
        predicted_quantity = max(0, predicted_quantity)

        forecast_results.append({
            "date": forecast_date.date(),
            "medicine_id": medicine_id,
            "predicted_demand": round(predicted_quantity, 2)
        })

        # Use prediction for recursive forecasting
        history.append(predicted_quantity)

# ---------------------------------
# 4. Save forecast report
# ---------------------------------

forecast_df = pd.DataFrame(forecast_results)

forecast_df.to_csv(
    "local_7_day_demand_forecast.csv",
    index=False
)

print("\n" + "=" * 45)
print("PHARMAPULSE AI - DEMAND FORECAST")
print("=" * 45)

print("\nForecast generated successfully!")
print("Total forecast records:", len(forecast_df))

print("\nForecast Preview:")
print(forecast_df.head(10).to_string(index=False))

print("\nSaved: local_7_day_demand_forecast.csv")
