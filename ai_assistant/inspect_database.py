
import pyodbc

connection_string = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    r'SERVER=.\SQLEXPRESS;'
    'DATABASE=PharmaPulse_AI;'
    'Trusted_Connection=yes;'
    'Encrypt=yes;'
    'TrustServerCertificate=yes;'
)

connection = pyodbc.connect(connection_string)

query = """
SELECT
    TABLE_NAME,
    COLUMN_NAME,
    DATA_TYPE
FROM INFORMATION_SCHEMA.COLUMNS
ORDER BY TABLE_NAME, ORDINAL_POSITION;
"""

cursor = connection.cursor()
cursor.execute(query)

print("\nPHARMAPULSE AI DATABASE STRUCTURE\n")

current_table = None

for row in cursor.fetchall():
    if current_table != row.TABLE_NAME:
        current_table = row.TABLE_NAME
        print(f"\nTABLE: {current_table}")
        print("-" * 45)

    print(f"{row.COLUMN_NAME} ({row.DATA_TYPE})")

cursor.close()
connection.close()

print("\nDatabase inspection completed!")
