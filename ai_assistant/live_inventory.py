
import pyodbc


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


def get_live_inventory():

    connection = get_connection()

    try:
        cursor = connection.cursor()

        query = """
        SELECT
            medicine_id,
            medicine_name,
            category,
            reorder_level,
            available_stock,
            active_batches,
            stock_status
        FROM dbo.vw_inventory_status
        ORDER BY medicine_name;
        """

        cursor.execute(query)

        inventory = []

        for row in cursor.fetchall():

            inventory.append({
                "medicine_id": row.medicine_id,
                "medicine_name": row.medicine_name,
                "category": row.category,
                "reorder_level": row.reorder_level,
                "available_stock": row.available_stock,
                "active_batches": row.active_batches,
                "stock_status": str(row.stock_status).strip().upper()
            })

        cursor.close()

        return inventory

    finally:
        connection.close()


def get_inventory_summary():

    inventory = get_live_inventory()

    total_medicines = len(inventory)

    available_medicines = [
        m for m in inventory
        if m["available_stock"] > 0
    ]

    low_stock_medicines = [
        m for m in inventory
        if m["stock_status"] == "LOW STOCK"
    ]

    out_of_stock_medicines = [
        m for m in inventory
        if m["available_stock"] <= 0
    ]

    return {
        "total_medicines": total_medicines,
        "available_medicines": len(available_medicines),
        "low_stock_count": len(low_stock_medicines),
        "out_of_stock_count": len(out_of_stock_medicines),
        "inventory": inventory
    }


def get_low_stock_medicines():

    inventory = get_live_inventory()

    return [
        medicine
        for medicine in inventory
        if medicine["stock_status"] == "LOW STOCK"
    ]


def get_medicine_batches(medicine_name):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        query = """
        SELECT
            m.medicine_id,
            m.medicine_name,
            mb.batch_number,
            mb.quantity,
            mb.expiry_date,
            mb.purchase_price,
            mb.selling_price
        FROM dbo.medicine_batches mb
        INNER JOIN dbo.medicines m
            ON mb.medicine_id = m.medicine_id
       WHERE m.medicine_name = ?
            AND mb.quantity > 0
            AND CAST(mb.expiry_date AS DATE) > CAST(GETDATE() AS DATE)
        ORDER BY mb.expiry_date ASC;
        """

        cursor.execute(query, (medicine_name,))

        batches = []

        for row in cursor.fetchall():

            batches.append({
                "medicine_id": row.medicine_id,
                "medicine_name": row.medicine_name,
                "batch_number": row.batch_number,
                "quantity": row.quantity,
                "expiry_date": row.expiry_date,
                "purchase_price": row.purchase_price,
                "selling_price": row.selling_price
            })

        cursor.close()

        return batches

    finally:
        connection.close()


def get_expiring_batches(days=90):

    connection = get_connection()

    try:
        cursor = connection.cursor()

        query = """
        SELECT
            m.medicine_id,
            m.medicine_name,
            mb.batch_number,
            mb.quantity,
            mb.expiry_date,
            mb.purchase_price,
            mb.selling_price,
            DATEDIFF(
                DAY,
                CAST(GETDATE() AS DATE),
                CAST(mb.expiry_date AS DATE)
            ) AS days_remaining
        FROM dbo.medicine_batches mb
        INNER JOIN dbo.medicines m
            ON mb.medicine_id = m.medicine_id
        WHERE mb.quantity > 0
            AND CAST(mb.expiry_date AS DATE) >= CAST(GETDATE() AS DATE)
            AND CAST(mb.expiry_date AS DATE)
                <= DATEADD(DAY, ?, CAST(GETDATE() AS DATE))
        ORDER BY mb.expiry_date ASC;
        """

        cursor.execute(query, (days,))

        batches = []

        for row in cursor.fetchall():

            batches.append({
                "medicine_id": row.medicine_id,
                "medicine_name": row.medicine_name,
                "batch_number": row.batch_number,
                "quantity": row.quantity,
                "expiry_date": row.expiry_date,
                "purchase_price": row.purchase_price,
                "selling_price": row.selling_price,
                "days_remaining": row.days_remaining
            })

        cursor.close()

        return batches

    finally:
        connection.close()


def get_expired_batches():

    connection = get_connection()

    try:
        cursor = connection.cursor()

        query = """
        SELECT
            m.medicine_id,
            m.medicine_name,
            mb.batch_number,
            mb.quantity,
            mb.expiry_date,
            mb.purchase_price,
            mb.selling_price,
            DATEDIFF(
                DAY,
                CAST(mb.expiry_date AS DATE),
                CAST(GETDATE() AS DATE)
            ) AS days_expired
        FROM dbo.medicine_batches mb
        INNER JOIN dbo.medicines m
            ON mb.medicine_id = m.medicine_id
        WHERE mb.quantity > 0
            AND CAST(mb.expiry_date AS DATE) < CAST(GETDATE() AS DATE)
        ORDER BY mb.expiry_date ASC;
        """

        cursor.execute(query)

        batches = []

        for row in cursor.fetchall():

            batches.append({
                "medicine_id": row.medicine_id,
                "medicine_name": row.medicine_name,
                "batch_number": row.batch_number,
                "quantity": row.quantity,
                "expiry_date": row.expiry_date,
                "purchase_price": row.purchase_price,
                "selling_price": row.selling_price,
                "days_expired": row.days_expired
            })

        cursor.close()

        return batches

    finally:
        connection.close()


def get_non_expired_batches():

    connection = get_connection()

    try:
        cursor = connection.cursor()

        query = """
        SELECT
            m.medicine_id,
            m.medicine_name,
            mb.batch_number,
            mb.quantity,
            mb.expiry_date,
            mb.purchase_price,
            mb.selling_price,
            DATEDIFF(
                DAY,
                CAST(GETDATE() AS DATE),
                CAST(mb.expiry_date AS DATE)
            ) AS days_remaining
        FROM dbo.medicine_batches mb
        INNER JOIN dbo.medicines m
            ON mb.medicine_id = m.medicine_id
        WHERE mb.quantity > 0
            AND CAST(mb.expiry_date AS DATE) >= CAST(GETDATE() AS DATE)
        ORDER BY mb.expiry_date ASC;
        """

        cursor.execute(query)

        batches = []

        for row in cursor.fetchall():

            batches.append({
                "medicine_id": row.medicine_id,
                "medicine_name": row.medicine_name,
                "batch_number": row.batch_number,
                "quantity": row.quantity,
                "expiry_date": row.expiry_date,
                "purchase_price": row.purchase_price,
                "selling_price": row.selling_price,
                "days_remaining": row.days_remaining
            })

        cursor.close()

        return batches

    finally:
        connection.close()


if __name__ == "__main__":

    summary = get_inventory_summary()

    print("\nPHARMAPULSE AI - LIVE INVENTORY")
    print("=" * 45)

    print("Total Medicines:", summary["total_medicines"])
    print("Medicines With Stock:", summary["available_medicines"])
    print("Low Stock Medicines:", summary["low_stock_count"])
    print("Out Of Stock Medicines:", summary["out_of_stock_count"])

    print("\nLOW STOCK MEDICINES")
    print("=" * 45)

    for medicine in get_low_stock_medicines():

        print(
            f"{medicine['medicine_name']} | "
            f"Stock: {medicine['available_stock']} | "
            f"Reorder Level: {medicine['reorder_level']}"
        )

    print("\nLive SQL retrieval completed!")
