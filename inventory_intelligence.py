import pyodbc
import pandas as pd

# SQL SERVER CONNECTION
connection_string = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    r'SERVER=.\SQLEXPRESS;'
    'DATABASE=PharmaPulse_AI;'
    'Trusted_Connection=yes;'
    'Encrypt=yes;'
    'TrustServerCertificate=yes;'
)

connection = pyodbc.connect(connection_string)

try:
    # INVENTORY DATA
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
    FROM medicines m
    LEFT JOIN medicine_batches b
        ON m.medicine_id = b.medicine_id
    GROUP BY
        m.medicine_id,
        m.medicine_name,
        m.reorder_level;
    """

    inventory_df = pd.read_sql_query(
        inventory_query, connection
    )

    # SALES DATA
    sales_query = """
    SELECT
        b.medicine_id,
        SUM(si.quantity_sold) AS total_units_sold,
        COUNT(DISTINCT CAST(s.sale_date AS DATE)) AS sales_days,
        MAX(s.sale_date) AS last_sale_date
    FROM sale_items si
    INNER JOIN medicine_batches b
        ON si.batch_id = b.batch_id
    INNER JOIN sales s
        ON si.sale_id = s.sale_id
    GROUP BY b.medicine_id;
    """

    sales_df = pd.read_sql_query(
        sales_query, connection
    )

finally:
    connection.close()

# MERGE DATA
df = inventory_df.merge(
    sales_df,
    on="medicine_id",
    how="left"
)

df["total_units_sold"] = df["total_units_sold"].fillna(0)
df["sales_days"] = df["sales_days"].fillna(0)

# MOVEMENT CLASSIFICATION
def movement_status(row):

    if row["sales_days"] < 14:
        return "INSUFFICIENT DATA"

    average_sales = (
        row["total_units_sold"] / row["sales_days"]
    )

    if row["total_units_sold"] >= 20 and average_sales >= 1:
        return "FAST MOVING"

    elif row["total_units_sold"] <= 5:
        return "SLOW MOVING"

    return "MODERATE MOVING"


# STOCK CLASSIFICATION
def stock_status(row):

    if row["available_stock"] == 0:
        return "OUT OF STOCK"

    elif row["available_stock"] <= row["reorder_level"]:
        return "LOW STOCK"

    elif row["available_stock"] > row["reorder_level"] * 3:
        return "OVERSTOCKED"

    return "NORMAL STOCK"


df["movement_status"] = df.apply(
    movement_status, axis=1
)

df["stock_status"] = df.apply(
    stock_status, axis=1
)

# SAVE REPORT
df.to_csv(
    "inventory_intelligence_report.csv",
    index=False
)

# DISPLAY RESULTS
print("=" * 60)
print("PHARMAPULSE AI - INVENTORY INTELLIGENCE")
print("=" * 60)

print("\nTotal Medicines:", len(df))

print(
    "Fast Moving Medicines:",
    (df["movement_status"] == "FAST MOVING").sum()
)

print(
    "Slow Moving Medicines:",
    (df["movement_status"] == "SLOW MOVING").sum()
)

print(
    "Overstocked Medicines:",
    (df["stock_status"] == "OVERSTOCKED").sum()
)

print(
    "Low Stock Medicines:",
    (df["stock_status"] == "LOW STOCK").sum()
)

print(
    "Out of Stock Medicines:",
    (df["stock_status"] == "OUT OF STOCK").sum()
)

print("\nINVENTORY INTELLIGENCE REPORT:\n")

print(
    df[
        [
            "medicine_name",
            "available_stock",
            "total_units_sold",
            "sales_days",
            "movement_status",
            "stock_status"
        ]
    ].to_string(index=False)
)

print("\nReport saved successfully!")
print("File: inventory_intelligence_report.csv")
