
import pyodbc
import pandas as pd


# =========================================================
# SQL SERVER CONNECTION
# =========================================================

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


# =========================================================
# FETCH LIVE PURCHASE SUMMARY
# =========================================================


def get_live_purchase_analytics():

    connection = get_connection()

    try:

        query = """
        SELECT

            (
                SELECT COUNT(*)
                FROM dbo.purchases
            ) AS total_purchase_count,

            (
                SELECT COALESCE(SUM(total_amount), 0)
                FROM dbo.purchases
            ) AS total_purchase_expenditure,

            (
                SELECT COALESCE(SUM(quantity_purchased), 0)
                FROM dbo.purchase_items
            ) AS total_units_purchased;
        """

        cursor = connection.cursor()
        cursor.execute(query)

        record = cursor.fetchone()

        return {
            "total_purchase_count": int(record[0]),
            "total_purchase_expenditure": float(record[1]),
            "total_units_purchased": int(record[2])
        }

    finally:

        connection.close()


# =========================================================
# SUPPLIER-WISE PURCHASE ANALYTICS
# =========================================================

def get_supplier_purchase_analytics():

    connection = get_connection()

    try:

        query = """
        WITH purchase_totals AS (

            SELECT
                supplier_id,
                COUNT(purchase_id) AS total_purchase_count,
                SUM(total_amount) AS total_purchase_amount

            FROM dbo.purchases
            GROUP BY supplier_id
        ),

        unit_totals AS (

            SELECT
                p.supplier_id,
                SUM(pi.quantity_purchased) AS total_units_purchased

            FROM dbo.purchases p

            INNER JOIN dbo.purchase_items pi
                ON p.purchase_id = pi.purchase_id

            GROUP BY p.supplier_id
        )

        SELECT
            s.supplier_name,

            COALESCE(pt.total_purchase_count, 0)
                AS total_purchase_count,

            COALESCE(pt.total_purchase_amount, 0)
                AS total_purchase_amount,

            COALESCE(ut.total_units_purchased, 0)
                AS total_units_purchased

        FROM dbo.suppliers s

        LEFT JOIN purchase_totals pt
            ON s.supplier_id = pt.supplier_id

        LEFT JOIN unit_totals ut
            ON s.supplier_id = ut.supplier_id

        ORDER BY total_purchase_amount DESC;
        """
        cursor = connection.cursor()
        cursor.execute(query)

        columns = [
            column[0]
            for column in cursor.description
        ]

        records = cursor.fetchall()

        return pd.DataFrame.from_records(
            records,
            columns=columns
        )

    finally:

        connection.close()


# =========================================================
# COMPLETE PURCHASE HISTORY
# =========================================================

def get_purchase_history():

    connection = get_connection()

    try:

        query = """
        SELECT

            p.purchase_id,
            p.purchase_date,
            s.supplier_name,
            p.total_amount

        FROM dbo.purchases p

        INNER JOIN dbo.suppliers s
            ON p.supplier_id = s.supplier_id

        ORDER BY
            p.purchase_date DESC;
        """

        cursor = connection.cursor()
        cursor.execute(query)

        columns = [
            column[0]
            for column in cursor.description
        ]

        records = cursor.fetchall()

        return pd.DataFrame.from_records(
            records,
            columns=columns
        )

    finally:
        connection.close()


# =========================================================
# SUPPLIER-SPECIFIC PURCHASE HISTORY
# =========================================================
def get_supplier_purchase_history(supplier_name):

    connection = get_connection()

    try:

        query = """
        SELECT
            p.purchase_id,
            p.purchase_date,
            s.supplier_name,
            p.total_amount

        FROM dbo.purchases p

        INNER JOIN dbo.suppliers s
            ON p.supplier_id = s.supplier_id

        WHERE s.supplier_name = ?

        ORDER BY
            p.purchase_date DESC;
        """

        cursor = connection.cursor()
        cursor.execute(query, (supplier_name,))

        columns = [
            column[0]
            for column in cursor.description
        ]

        records = cursor.fetchall()

        return pd.DataFrame.from_records(
            records,
            columns=columns
        )

    finally:

        connection.close()


# =========================================================
# MAIN TEST
# =========================================================

if __name__ == "__main__":

    print("\nLIVE PHARMACY PURCHASE ANALYTICS\n")

    summary = get_live_purchase_analytics()

    print("TOTAL PURCHASE SUMMARY\n")

    print(
        "Total Purchase Count:",
        summary["total_purchase_count"]
    )

    print(
        "Total Purchase Expenditure: ₹",
        round(summary["total_purchase_expenditure"], 2)
    )

    print(
        "Total Units Purchased:",
        summary["total_units_purchased"]
    )

    print("\nSUPPLIER-WISE PURCHASE ANALYTICS\n")

    suppliers = get_supplier_purchase_analytics()

    if suppliers.empty:
        print("No supplier purchase records found.")
    else:
        print(suppliers.to_string(index=False))

    print("\nCOMPLETE PURCHASE HISTORY\n")

    history = get_purchase_history()

    if history.empty:
        print("No purchase history found.")
    else:
        print(history.to_string(index=False))
