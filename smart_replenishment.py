
import pandas as pd
import pyodbc
import numpy as np

# ---------------------------------
# 1. DATABASE CONNECTION
# ---------------------------------

connection_string = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    r'SERVER=.\SQLEXPRESS;'
    'DATABASE=PharmaPulse_AI;'
    'Trusted_Connection=yes;'
    'Encrypt=yes;'
    'TrustServerCertificate=yes;'
)

# ---------------------------------
# 2. FETCH LIVE INVENTORY
# ---------------------------------

query = """
SELECT
    m.medicine_id,
    m.medicine_name,
    m.category,
    m.reorder_level,

    COALESCE(
        SUM(
            CASE
                WHEN b.expiry_date >= CAST(GETDATE() AS DATE)
                THEN b.quantity
                ELSE 0
            END
        ), 0
    ) AS available_stock

FROM medicines m

LEFT JOIN medicine_batches b
    ON m.medicine_id = b.medicine_id

GROUP BY
    m.medicine_id,
    m.medicine_name,
    m.category,
    m.reorder_level

ORDER BY m.medicine_name;
"""

connection = pyodbc.connect(connection_string)

try:
    inventory = pd.read_sql_query(query, connection)
finally:
    connection.close()

# ---------------------------------
# 3. LOAD AI DEMAND FORECAST
# ---------------------------------

forecast = pd.read_csv(
    "local_7_day_demand_forecast.csv"
)

forecast["predicted_demand"] = pd.to_numeric(
    forecast["predicted_demand"],
    errors="coerce"
)

forecast = forecast.dropna(
    subset=["medicine_id", "predicted_demand"]
)

# Calculate total 7-day demand per medicine

demand = (
    forecast.groupby("medicine_id")["predicted_demand"]
    .sum()
    .reset_index()
)

demand.rename(
    columns={
        "predicted_demand": "predicted_7_day_demand"
    },
    inplace=True
)

# ---------------------------------
# 4. MERGE INVENTORY AND FORECAST
# ---------------------------------

report = inventory.merge(
    demand,
    on="medicine_id",
    how="left"
)

report["predicted_7_day_demand"] = (
    report["predicted_7_day_demand"].fillna(0)
)

# ---------------------------------
# 5. SMART REPLENISHMENT CALCULATION
# ---------------------------------

report["safety_stock"] = np.ceil(
    report["predicted_7_day_demand"] * 0.20
).astype(int)

report["required_stock"] = np.ceil(
    report["predicted_7_day_demand"]
    + report["safety_stock"]
).astype(int)

report["suggested_reorder_quantity"] = (
    report["required_stock"]
    - report["available_stock"]
).clip(lower=0).astype(int)

# ---------------------------------
# 6. REPLENISHMENT PRIORITY
# ---------------------------------

def get_priority(row):

    if row["available_stock"] == 0:
        return "URGENT"

    elif row["suggested_reorder_quantity"] > 0:
        return "HIGH"

    elif row["available_stock"] <= row["reorder_level"]:
        return "MEDIUM"

    else:
        return "NORMAL"


report["priority"] = report.apply(
    get_priority,
    axis=1
)

# ---------------------------------
# 7. SAVE REPORT
# ---------------------------------

priority_order = {
    "URGENT": 0,
    "HIGH": 1,
    "MEDIUM": 2,
    "NORMAL": 3
}

report["_priority_rank"] = report["priority"].map(
    priority_order
)

report = report.sort_values(
    by=[
        "_priority_rank",
        "suggested_reorder_quantity"
    ],
    ascending=[True, False]
)

report = report.drop(columns=["_priority_rank"])

report.to_csv(
    "smart_replenishment_report.csv",
    index=False
)

# ---------------------------------
# 8. DISPLAY RESULTS
# ---------------------------------

print("=" * 55)
print("PHARMAPULSE AI - SMART REPLENISHMENT")
print("=" * 55)

print("\nTotal Medicines:", len(report))

print(
    "Medicines Requiring Reorder:",
    (report["suggested_reorder_quantity"] > 0).sum()
)

print(
    "Total Suggested Reorder Quantity:",
    report["suggested_reorder_quantity"].sum()
)

print("\nREPLENISHMENT REPORT:\n")

print(
    report[
        [
            "medicine_name",
            "available_stock",
            "predicted_7_day_demand",
            "safety_stock",
            "suggested_reorder_quantity",
            "priority"
        ]
    ].to_string(index=False)
)

print("\nReport saved successfully!")
print("File: smart_replenishment_report.csv")

print(
    "\nNote: Recommendations use the current demo forecast, "
    "which is based on synthetic historical data."
)
