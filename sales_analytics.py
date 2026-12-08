import pyodbc
import pandas as pd

server = r'.\SQLEXPRESS'
database = 'PharmaPulse_AI'

connection_string = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    f'SERVER={server};'
    f'DATABASE={database};'
    'Trusted_Connection=yes;'
    'Encrypt=yes;'
    'TrustServerCertificate=yes;'
)

try:
    connection = pyodbc.connect(connection_string)

    query = """
    SELECT
        m.medicine_id,
        m.medicine_name,
        SUM(si.quantity_sold) AS total_quantity_sold,
        SUM(si.quantity_sold * si.unit_price) AS total_revenue,
        SUM(
            si.quantity_sold *
            (si.unit_price - b.purchase_price)
        ) AS estimated_gross_profit

    FROM sale_items si

    INNER JOIN medicine_batches b
        ON si.batch_id = b.batch_id

    INNER JOIN medicines m
        ON b.medicine_id = m.medicine_id

    GROUP BY
        m.medicine_id,
        m.medicine_name

    ORDER BY total_revenue DESC;
    """

    df = pd.read_sql_query(query, connection)

    print("\nPHARMAPULSE AI - SALES ANALYTICS")

    if df.empty:
        print("No sales records available.")
    else:
        print("\nMedicine-wise Sales:")
        print(df.to_string(index=False))

        print("\nTOTAL REVENUE: ₹", round(df['total_revenue'].sum(), 2))
        print("TOTAL UNITS SOLD:", df['total_quantity_sold'].sum())
        print(
            "ESTIMATED GROSS PROFIT: ₹",
            round(df['estimated_gross_profit'].sum(), 2)
        )

        df.to_csv('sales_analytics_report.csv', index=False)

        print("\nSales report saved successfully!")

    connection.close()

except Exception as e:
    print("Error:", e)