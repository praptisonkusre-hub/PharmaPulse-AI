
import pyodbc
from datetime import date


# ==========================================
# DATABASE CONFIGURATION
# ==========================================

CONNECTION_STRING = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    r'SERVER=.\SQLEXPRESS;'
    'DATABASE=PharmaPulse_AI;'
    'Trusted_Connection=yes;'
    'Encrypt=yes;'
    'TrustServerCertificate=yes;'
)


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():
    """Create and return SQL Server connection."""

    try:
        connection = pyodbc.connect(
            CONNECTION_STRING,
            timeout=10
        )
        return connection

    except pyodbc.Error as error:
        raise RuntimeError(
            f"Database connection failed: {error}"
        )


# ==========================================
# GET AVAILABLE MEDICINES
# ==========================================

def get_available_medicines(search_text=""):
    """
    Retrieve medicines with their current
    non-expired batch stock.
    """

    query = """
        SELECT
            m.medicine_id,
            m.medicine_name,
            m.category,
            m.manufacturer,
            m.unit_price,
            m.reorder_level,

            COALESCE(
                SUM(
                    CASE
                        WHEN mb.expiry_date >= CAST(GETDATE() AS DATE)
                             AND mb.quantity > 0
                        THEN mb.quantity
                        ELSE 0
                    END
                ),
                0
            ) AS available_stock

        FROM dbo.medicines m

        LEFT JOIN dbo.medicine_batches mb
            ON m.medicine_id = mb.medicine_id

        WHERE
            m.medicine_name LIKE ?
            OR m.medicine_id LIKE ?

        GROUP BY
            m.medicine_id,
            m.medicine_name,
            m.category,
            m.manufacturer,
            m.unit_price,
            m.reorder_level

        ORDER BY m.medicine_name;
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        search_pattern = f"%{search_text}%"

        cursor.execute(
            query,
            search_pattern,
            search_pattern
        )

        columns = [
            column[0]
            for column in cursor.description
        ]

        medicines = [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]

        return medicines

    finally:
        connection.close()


# ==========================================
# GET AVAILABLE BATCHES (FEFO)
# ==========================================

def get_available_batches(medicine_id):
    """
    Retrieve available, non-expired batches.

    FEFO = First Expiry, First Out.
    Earliest expiry batches appear first.
    """

    query = """
        SELECT
            batch_id,
            medicine_id,
            batch_number,
            quantity,
            expiry_date,
            purchase_price,
            selling_price

        FROM dbo.medicine_batches

        WHERE
            medicine_id = ?
            AND quantity > 0
            AND expiry_date >= CAST(GETDATE() AS DATE)

        ORDER BY
            expiry_date ASC,
            batch_id ASC;
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(query, medicine_id)

        columns = [
            column[0]
            for column in cursor.description
        ]

        batches = [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]

        return batches

    finally:
        connection.close()


# ==========================================
# DATABASE CONNECTION TEST
# ==========================================

def test_database_connection():

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute("SELECT DB_NAME()")

        database_name = cursor.fetchone()[0]

        return database_name

    finally:
        connection.close()


# ==========================================
# BASIC TEST
# ==========================================

if __name__ == "__main__":

    print("\nPHARMAPULSE AI - BILLING DATABASE")

    try:
        database_name = test_database_connection()

        print(f"\nConnected Database: {database_name}")

        medicines = get_available_medicines()

        print(f"\nTotal Medicines Found: {len(medicines)}")

        for medicine in medicines:
            print(
                medicine["medicine_id"],
                "-",
                medicine["medicine_name"],
                "| Available Stock:",
                medicine["available_stock"]
            )

        print("\nDATABASE MODULE TEST SUCCESSFUL")

    except Exception as error:
        print("\nDATABASE MODULE TEST FAILED")
        print(error)
