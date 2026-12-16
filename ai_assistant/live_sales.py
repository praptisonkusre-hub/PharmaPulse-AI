
import pyodbc
import pandas as pd


# SQL SERVER CONNECTION
def get_connection():

    connection_string = (
        'DRIVER={ODBC Driver 18 for SQL Server};'
        r'SERVER=.\SQLEXPRESS;'
        'DATABASE=PharmaPulse_AI;'
        'Trusted_Connection=yes;'
        'Encrypt=yes;'
        'TrustServerCertificate=yes;'
    )

    return pyodbc.connect(connection_string)


# FETCH LIVE SALES ANALYTICS INCLUDING COGS
def get_live_sales_analytics():

    connection = get_connection()

    try:

        query = """
        SELECT
            m.medicine_name,

            SUM(si.quantity_sold) AS total_quantity_sold,

            SUM(si.quantity_sold * si.unit_price)
                AS total_revenue,

            SUM(si.quantity_sold * mb.purchase_price)
                AS total_cogs,

            SUM(
                si.quantity_sold *
                (si.unit_price - mb.purchase_price)
            ) AS estimated_gross_profit

        FROM dbo.sale_items si

        INNER JOIN dbo.sales s
            ON si.sale_id = s.sale_id

        INNER JOIN dbo.medicine_batches mb
            ON si.batch_id = mb.batch_id

        INNER JOIN dbo.medicines m
            ON mb.medicine_id = m.medicine_id

        GROUP BY
            m.medicine_name

        ORDER BY
            total_revenue DESC;
        """

        cursor = connection.cursor()

        cursor.execute(query)

        columns = [
            column[0]
            for column in cursor.description
        ]

        records = cursor.fetchall()

        df = pd.DataFrame.from_records(
            records,
            columns=columns
        )

        return df

    finally:

        connection.close()


# FIND HIGHEST REVENUE MEDICINE
def get_highest_revenue_medicine():

    df = get_live_sales_analytics()

    if df.empty:
        return None

    return df.iloc[0]


# FETCH INDIVIDUAL SALES TRANSACTIONS
def get_live_sales_transactions():

    connection = get_connection()

    try:

        query = """
        SELECT
            s.sale_id,
            s.sale_date,
            s.total_amount,
            m.medicine_name,
            si.quantity_sold,
            si.unit_price,
            mb.purchase_price,

            (si.quantity_sold * si.unit_price)
                AS item_revenue,

            (si.quantity_sold * mb.purchase_price)
                AS item_cogs

        FROM dbo.sales s

        INNER JOIN dbo.sale_items si
            ON s.sale_id = si.sale_id

        INNER JOIN dbo.medicine_batches mb
            ON si.batch_id = mb.batch_id

        INNER JOIN dbo.medicines m
            ON mb.medicine_id = m.medicine_id

        ORDER BY
            s.sale_date DESC,
            s.sale_id DESC;
        """

        df = pd.read_sql_query(query, connection)

        return df

    finally:

        connection.close()



# MAIN TEST
if __name__ == "__main__":

    print("\nLIVE SALES ANALYTICS WITH COGS\n")

    sales = get_live_sales_analytics()

    if sales.empty:

        print("No sales records found.")

    else:

        print(sales.to_string(index=False))

        print("\nTOTAL SALES SUMMARY")

        print(
            "Total Units Sold:",
            sales["total_quantity_sold"].sum()
        )

        print(
            "Total Revenue: ₹",
            round(sales["total_revenue"].sum(), 2)
        )

        print(
            "Total COGS: ₹",
            round(sales["total_cogs"].sum(), 2)
        )

        print(
            "Gross Profit: ₹",
            round(sales["estimated_gross_profit"].sum(), 2)
        )

        highest = get_highest_revenue_medicine()

        if highest is not None:

            print("\nHighest Revenue Medicine:")
            print(highest["medicine_name"])

            print(
                "Revenue: ₹",
                highest["total_revenue"]
            )
