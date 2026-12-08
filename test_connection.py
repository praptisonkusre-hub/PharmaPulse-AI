
import pyodbc

try:
    connection_string = (
        'DRIVER={ODBC Driver 18 for SQL Server};'
        r'SERVER=.\SQLEXPRESS;'
        'DATABASE=PharmaPulse_AI;'
        'Trusted_Connection=yes;'
        'Encrypt=yes;'
        'TrustServerCertificate=yes;'
    )

    connection = pyodbc.connect(connection_string)

    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            DB_NAME() AS database_name,
            GETDATE() AS server_date_time
    """)

    result = cursor.fetchone()

    print("=" * 45)
    print("PHARMAPULSE AI - DATABASE CONNECTION TEST")
    print("=" * 45)

    print("\nConnected Successfully!")
    print("Database:", result[0])
    print("Server Date & Time:", result[1])

    cursor.close()
    connection.close()

    print("\nConnection Closed Successfully!")
    print("TEST PASSED")

except pyodbc.Error as error:
    print("\nDATABASE CONNECTION FAILED!")
    print("Error:", error)
