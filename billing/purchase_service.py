
import pyodbc
from decimal import Decimal, ROUND_HALF_UP
from datetime import date


# ==================================================
# DATABASE CONFIGURATION
# ==================================================

CONNECTION_STRING = (
    'DRIVER={ODBC Driver 18 for SQL Server};'
    r'SERVER=.\SQLEXPRESS;'
    'DATABASE=PharmaPulse_AI;'
    'Trusted_Connection=yes;'
    'Encrypt=yes;'
    'TrustServerCertificate=yes;'
)


# ==================================================
# CONSTANTS
# ==================================================

MONEY_PLACES = Decimal("0.01")


def money(value):
    return Decimal(str(value)).quantize(
        MONEY_PLACES,
        rounding=ROUND_HALF_UP
    )


# ==================================================
# DATABASE CONNECTION
# ==================================================

def get_connection():

    return pyodbc.connect(
        CONNECTION_STRING,
        timeout=10,
        autocommit=False
    )


# ==================================================
# GET SUPPLIERS
# ==================================================

def get_suppliers():

    query = """
        SELECT
            supplier_id,
            supplier_name,
            contact_number,
            email,
            address
        FROM dbo.suppliers
        ORDER BY supplier_name;
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute(query)

        columns = [
            column[0]
            for column in cursor.description
        ]

        return [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]

    finally:
        connection.close()


# ==================================================
# GET MEDICINES
# ==================================================

def get_medicines():

    query = """
        SELECT
            medicine_id,
            medicine_name,
            category,
            manufacturer,
            unit_price,
            reorder_level
        FROM dbo.medicines
        ORDER BY medicine_name;
    """

    connection = get_connection()

    try:
        cursor = connection.cursor()
        cursor.execute(query)

        columns = [
            column[0]
            for column in cursor.description
        ]

        return [
            dict(zip(columns, row))
            for row in cursor.fetchall()
        ]

    finally:
        connection.close()



# ==================================================
# ADD NEW SUPPLIER
# ==================================================

def add_supplier(
    supplier_name,
    contact_number="",
    email="",
    address=""
):

    supplier_name = str(supplier_name).strip()

    if not supplier_name:
        raise ValueError("Supplier name is required.")

    connection = get_connection()

    try:
        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO dbo.suppliers (
                supplier_name,
                contact_number,
                email,
                address
            )
            OUTPUT INSERTED.supplier_id
            VALUES (?, ?, ?, ?);
            """,
            supplier_name,
            contact_number.strip() or None,
            email.strip() or None,
            address.strip() or None
        )

        supplier_id = cursor.fetchone()[0]

        connection.commit()

        return supplier_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()



# ==================================================
# CALCULATE PURCHASE TOTAL
# ==================================================

def calculate_purchase_total(items):

    if not items:
        raise ValueError(
            "Purchase invoice must contain at least one medicine."
        )

    total = Decimal("0.00")

    for item in items:

        quantity = item.get("quantity")

        if (
            isinstance(quantity, bool)
            or not isinstance(quantity, int)
            or quantity <= 0
        ):
            raise ValueError(
                "Purchase quantity must be a positive integer."
            )

        purchase_price = money(
            item.get("purchase_price", 0)
        )

        if purchase_price <= 0:
            raise ValueError(
                "Purchase price must be greater than zero."
            )

        total += purchase_price * quantity

    return money(total)


# ==================================================
# CREATE PURCHASE
# ==================================================

def create_purchase(supplier_id, items):

    """
    Create a purchase invoice containing multiple medicines.

    Transaction includes:
        1. Purchase header
        2. New medicine batches
        3. Purchase item records

    All operations are committed together.
    Any error rolls back the complete purchase.
    """

    if not items:
        raise ValueError(
            "Cannot create an empty purchase."
        )

    try:
        supplier_id = int(supplier_id)
    except (TypeError, ValueError):
        raise ValueError("Invalid supplier ID.")

    if supplier_id <= 0:
        raise ValueError("Invalid supplier ID.")

    # Validate total before opening transaction.
    total_amount = calculate_purchase_total(items)

    connection = get_connection()

    try:

        cursor = connection.cursor()

        # ------------------------------------------
        # STEP 1: VERIFY SUPPLIER
        # ------------------------------------------

        cursor.execute(
            """
            SELECT supplier_id
            FROM dbo.suppliers
            WHERE supplier_id = ?;
            """,
            supplier_id
        )

        if cursor.fetchone() is None:
            raise ValueError(
                "Selected supplier does not exist."
            )

        # ------------------------------------------
        # STEP 2: VALIDATE PURCHASE ITEMS
        # ------------------------------------------

        validated_items = []

        for item in items:

            medicine_id = str(
                item.get("medicine_id", "")
            ).strip()

            batch_number = str(
                item.get("batch_number", "")
            ).strip()

            quantity = item.get("quantity")

            if not medicine_id:
                raise ValueError(
                    "Medicine ID is required."
                )

            if not batch_number:
                raise ValueError(
                    "Batch number is required."
                )

            if (
                isinstance(quantity, bool)
                or not isinstance(quantity, int)
                or quantity <= 0
            ):
                raise ValueError(
                    f"Invalid quantity for {medicine_id}."
                )

            purchase_price = money(
                item.get("purchase_price", 0)
            )

            selling_price = money(
                item.get("selling_price", 0)
            )

            if purchase_price <= 0:
                raise ValueError(
                    f"Invalid purchase price for {medicine_id}."
                )

            if selling_price <= 0:
                raise ValueError(
                    f"Invalid selling price for {medicine_id}."
                )

            expiry_date = item.get("expiry_date")

            if not isinstance(expiry_date, date):
                raise ValueError(
                    f"Invalid expiry date for {medicine_id}."
                )

            if expiry_date < date.today():
                raise ValueError(
                    f"Cannot receive expired batch: {batch_number}."
                )

            # Verify medicine exists.
            cursor.execute(
                """
                SELECT medicine_id
                FROM dbo.medicines
                WHERE medicine_id = ?;
                """,
                medicine_id
            )

            if cursor.fetchone() is None:
                raise ValueError(
                    f"Medicine {medicine_id} does not exist."
                )

            # Prevent duplicate batch for same medicine.
            cursor.execute(
                """
                SELECT batch_id
                FROM dbo.medicine_batches
                WHERE
                    medicine_id = ?
                    AND batch_number = ?;
                """,
                medicine_id,
                batch_number
            )

            if cursor.fetchone() is not None:
                raise ValueError(
                    f"Batch {batch_number} already exists "
                    f"for medicine {medicine_id}."
                )

            validated_items.append({
                "medicine_id": medicine_id,
                "batch_number": batch_number,
                "quantity": quantity,
                "purchase_price": purchase_price,
                "selling_price": selling_price,
                "expiry_date": expiry_date
            })

        # ------------------------------------------
        # STEP 3: CREATE PURCHASE HEADER
        # ------------------------------------------

        cursor.execute(
            """
            INSERT INTO dbo.purchases (
                supplier_id,
                purchase_date,
                total_amount
            )
            OUTPUT INSERTED.purchase_id
            VALUES (?, GETDATE(), ?);
            """,
            supplier_id,
            total_amount
        )

        purchase_id = cursor.fetchone()[0]

        # ------------------------------------------
        # STEP 4: CREATE BATCHES AND PURCHASE ITEMS
        # ------------------------------------------

        saved_items = []

        for item in validated_items:

            # Create new medicine batch.
            cursor.execute(
                """
                INSERT INTO dbo.medicine_batches (
                    medicine_id,
                    batch_number,
                    quantity,
                    expiry_date,
                    purchase_price,
                    selling_price
                )
                OUTPUT INSERTED.batch_id
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                item["medicine_id"],
                item["batch_number"],
                item["quantity"],
                item["expiry_date"],
                item["purchase_price"],
                item["selling_price"]
            )

            batch_id = cursor.fetchone()[0]

            # Record purchased medicine.
            cursor.execute(
                """
                INSERT INTO dbo.purchase_items (
                    purchase_id,
                    batch_id,
                    quantity_purchased,
                    purchase_price
                )
                VALUES (?, ?, ?, ?);
                """,
                purchase_id,
                batch_id,
                item["quantity"],
                item["purchase_price"]
            )

            saved_items.append({
                "medicine_id": item["medicine_id"],
                "batch_id": batch_id,
                "batch_number": item["batch_number"],
                "quantity": item["quantity"],
                "purchase_price": item["purchase_price"],
                "selling_price": item["selling_price"],
                "expiry_date": item["expiry_date"],
                "line_total": money(
                    item["purchase_price"] * item["quantity"]
                )
            })

        # ------------------------------------------
        # STEP 5: COMMIT COMPLETE PURCHASE
        # ------------------------------------------

        connection.commit()

        return {
            "success": True,
            "purchase_id": purchase_id,
            "supplier_id": supplier_id,
            "total_amount": total_amount,
            "items": saved_items,
            "message": "Purchase saved successfully."
        }

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


# ==================================================
# BASIC TEST
# ==================================================

if __name__ == "__main__":

    print("PHARMAPULSE AI - PURCHASE SERVICE")

    try:

        suppliers = get_suppliers()
        medicines = get_medicines()

        print(
            "\nTotal Suppliers:",
            len(suppliers)
        )

        print(
            "Total Medicines:",
            len(medicines)
        )

        print("\nPurchase service loaded successfully.")

        print(
            "No actual purchase was created."
        )

    except Exception as error:

        print("\nPURCHASE SERVICE TEST FAILED")
        print(error)
