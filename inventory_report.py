
import pyodbc
import pandas as pd

connection_string = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    r'SERVER=.\SQLEXPRESS;'
    'DATABASE=PharmaPulse_AI;'
    'Trusted_Connection=yes;'
    'Encrypt=yes;'
    'TrustServerCertificate=yes;'
)

inventory_query = """
SELECT
    m.medicine_id,
    m.medicine_name,
    m.reorder_level,
    COALESCE(SUM(
        CASE
            WHEN b.expiry_date >= CAST(GETDATE() AS DATE)
            THEN b.quantity
            ELSE 0
        END
    ), 0) AS available_stock
FROM dbo.medicines m
LEFT JOIN dbo.medicine_batches b
    ON m.medicine_id = b.medicine_id
GROUP BY
    m.medicine_id,
    m.medicine_name,
    m.reorder_level
"""

sales_query = """
SELECT
    b.medicine_id,
    SUM(si.quantity_sold) AS total_units_sold,
    COUNT(DISTINCT CAST(s.sale_date AS DATE)) AS sales_days,
    MAX(s.sale_date) AS last_sale_date
FROM dbo.sale_items si
INNER JOIN dbo.medicine_batches b
    ON si.batch_id = b.batch_id
INNER JOIN dbo.sales s
    ON si.sale_id = s.sale_id
GROUP BY b.medicine_id
"""

connection = pyodbc.connect(connection_string)

try:
    inventory_df = pd.read_sql_query(inventory_query, connection)
    sales_df = pd.read_sql_query(sales_query, connection)
finally:
    connection.close()

df = inventory_df.merge(
    sales_df,
    on="medicine_id",
    how="left"
)

df["total_units_sold"] = df["total_units_sold"].fillna(0)
df["sales_days"] = df["sales_days"].fillna(0)

def movement_status(row):
    if row["sales_days"] < 14:
        return "INSUFFICIENT DATA"

    average_sales = row["total_units_sold"] / row["sales_days"]

    if row["total_units_sold"] >= 20 and average_sales >= 1:
        return "FAST MOVING"
    elif row["total_units_sold"] <= 5:
        return "SLOW MOVING"

    return "MODERATE MOVING"

def stock_status(row):
    if row["available_stock"] == 0:
        return "OUT OF STOCK"
    elif row["available_stock"] <= row["reorder_level"]:
        return "LOW STOCK"
    elif row["available_stock"] > row["reorder_level"] * 3:
        return "OVERSTOCKED"

    return "NORMAL STOCK"

df["movement_status"] = df.apply(movement_status, axis=1)
df["stock_status"] = df.apply(stock_status, axis=1)

df.to_csv("inventory_intelligence_report.csv", index=False)

print("=" * 55)
print("PHARMAPULSE AI - INVENTORY INTELLIGENCE")
print("=" * 55)

print("\nTotal Medicines:", len(df))
print("Fast Moving:", (df["movement_status"] == "FAST MOVING").sum())
print("Slow Moving:", (df["movement_status"] == "SLOW MOVING").sum())
print("Overstocked:", (df["stock_status"] == "OVERSTOCKED").sum())
print("Low Stock:", (df["stock_status"] == "LOW STOCK").sum())

print("\nINVENTORY REPORT:\n")

print(df[
    [
        "medicine_name",
        "available_stock",
        "total_units_sold",
        "movement_status",
        "stock_status"
    ]
].to_string(index=False))

print("\nReport saved successfully!")
print("File: inventory_intelligence_report.csv")
print("\nMovement classification requires at least 14 distinct sales days.")
