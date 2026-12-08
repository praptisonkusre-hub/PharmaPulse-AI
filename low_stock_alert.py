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

    df = pd.read_sql_query(query, connection)

    df['stock_status'] = df.apply(
        lambda row: 'LOW STOCK'
        if row['available_stock'] <= row['reorder_level']
        else 'SUFFICIENT STOCK',
        axis=1
    )

    df['suggested_reorder_quantity'] = (
        df['reorder_level'] * 2 - df['available_stock']
    ).clip(lower=0)

    print("\nPHARMAPULSE AI - LOW STOCK ALERTS")

    alerts = df[df['stock_status'] == 'LOW STOCK']

    if alerts.empty:
        print("No low stock medicines found.")
    else:
        print(alerts.to_string(index=False))

    df.to_csv('low_stock_alert_report.csv', index=False)

    print("\nLow stock report saved successfully!")

    connection.close()

except Exception as e:
    print("Error:", e)