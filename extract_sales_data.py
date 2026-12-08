
import pyodbc
import pandas as pd

# ---------------------------------
# DATABASE CONNECTION
# ---------------------------------

connection_string = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    r'SERVER=.\SQLEXPRESS;'
    'DATABASE=PharmaPulse_AI;'
    'Trusted_Connection=yes;'
    'Encrypt=yes;'
    'TrustServerCertificate=yes;'
)

connection = pyodbc.connect(connection_string)

# ---------------------------------
# FETCH REAL SALES DATA
# ---------------------------------

query = """
SELECT
    CAST(s.sale_date AS DATE) AS date,
    m.medicine_id,
    SUM(si.quantity_sold) AS quantity_sold,
    AVG(si.unit_price) AS unit_price,
    SUM(si.quantity_sold * si.unit_price) AS revenue

FROM sales s

INNER JOIN sale_items si
    ON s.sale_id = si.sale_id

INNER JOIN medicine_batches b
    ON si.batch_id = b.batch_id

INNER JOIN medicines m
    ON b.medicine_id = m.medicine_id

GROUP BY
    CAST(s.sale_date AS DATE),
    m.medicine_id

ORDER BY
    date,
    m.medicine_id;
"""

df = pd.read_sql_query(query, connection)

connection.close()

# ---------------------------------
# SAVE DATASET
# ---------------------------------

df["date"] = pd.to_datetime(df["date"])

df.to_csv(
    "real_pharmacy_sales.csv",
    index=False
)

# ---------------------------------
# DATASET SUMMARY
# ---------------------------------

print("=" * 45)
print("PHARMAPULSE AI - REAL SALES DATA")
print("=" * 45)

print("Total Records:", len(df))

if not df.empty:
    print("First Sale Date:", df["date"].min())
    print("Latest Sale Date:", df["date"].max())
    print("Medicines Sold:", df["medicine_id"].nunique())

    print("\nDataset Preview:")
    print(df.head(10).to_string(index=False))

else:
    print("No sales records found in SQL Server.")

print("\nDataset saved as real_pharmacy_sales.csv")
