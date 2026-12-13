
import pyodbc
from decimal import Decimal, ROUND_HALF_UP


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
# CONSTANTS
# ==========================================

MONEY_PLACES = Decimal("0.01")


def money(value):
    return Decimal(str(value)).quantize(
        MONEY_PLACES,
        rounding=ROUND_HALF_UP
    )


# ==========================================
# DATABASE CONNECTION
# ==========================================

def get_connection():

    return pyodbc.connect(
        CONNECTION_STRING,
        timeout=10,
        autocommit=False
    )


# ==========================================
# BILL CALCULATION
# ==========================================

def calculate_bill_total(cart):

    if not cart:
        raise ValueError("Shopping cart is empty.")

    total = Decimal("0.00")

    for item in cart:

        quantity = item.get("quantity")

        if (
            isinstance(quantity, bool)
            or not isinstance(quantity, int)
            or quantity <= 0
        ):
            raise ValueError(
                "Every medicine quantity must be a positive integer."
            )

        price = money(item.get("unit_price", 0))

        if price < 0:
            raise ValueError("Invalid medicine price.")

        total += price * quantity

    return money(total)


# ==========================================
# CREATE SALE - FEFO ALLOCATION
# ==========================================

def create_sale(cart):

    """
    Creates a pharmacy sale using FEFO batch allocation.

    All sale records and stock deductions are committed
    together. Any failure rolls back the complete sale.
    """

    if not cart:
        raise ValueError("Cannot create an empty bill.")

    # Aggregate duplicate medicine entries.
    medicine_quantities = {}

    for item in cart:

        medicine_id = str(
            item.get("medicine_id", "")
        ).strip()

        quantity = item.get("quantity")

        if not medicine_id:
            raise ValueError("Medicine ID is required.")

        if (
            isinstance(quantity, bool)
            or not isinstance(quantity, int)
            or quantity <= 0
        ):
            raise ValueError(
                f"Invalid quantity for medicine {medicine_id}."
            )

        medicine_quantities[medicine_id] = (
            medicine_quantities.get(medicine_id, 0)
            + quantity
        )

    connection = get_connection()

    try:

        cursor = connection.cursor()

        sale_lines = []
        total_amount = Decimal("0.00")

        # ----------------------------------
        # STEP 1: Lock and allocate batches
        # ----------------------------------

        for medicine_id, requested_quantity in (
            medicine_quantities.items()
        ):

            cursor.execute(
                """
                SELECT
                    mb.batch_id,
                    mb.batch_number,
                    mb.quantity,
                    mb.expiry_date,
                    mb.selling_price

                FROM dbo.medicine_batches mb
                    WITH (UPDLOCK, HOLDLOCK, ROWLOCK)

                INNER JOIN dbo.medicines m
                    ON m.medicine_id = mb.medicine_id

                WHERE
                    mb.medicine_id = ?
                    AND mb.quantity > 0
                    AND mb.expiry_date >= CAST(GETDATE() AS DATE)

                ORDER BY
                    mb.expiry_date ASC,
                    mb.batch_id ASC;
                """,
                medicine_id
            )

            batches = cursor.fetchall()

            available_quantity = sum(
                row.quantity for row in batches
            )

            if available_quantity < requested_quantity:

                raise ValueError(
                    f"Insufficient stock for {medicine_id}. "
                    f"Requested: {requested_quantity}, "
                    f"Available: {available_quantity}."
                )

            remaining_quantity = requested_quantity

            # FEFO allocation.
            for batch in batches:

                if remaining_quantity <= 0:
                    break

                allocated_quantity = min(
                    remaining_quantity,
                    batch.quantity
                )

                unit_price = money(
                    batch.selling_price
                )

                if unit_price < 0:
                    raise ValueError(
                        f"Invalid selling price in batch "
                        f"{batch.batch_number}."
                    )

                line_total = (
                    unit_price * allocated_quantity
                )

                sale_lines.append({
                    "medicine_id": medicine_id,
                    "batch_id": batch.batch_id,
                    "batch_number": batch.batch_number,
                    "quantity": allocated_quantity,
                    "unit_price": unit_price,
                    "line_total": line_total
                })

                total_amount += line_total

                remaining_quantity -= allocated_quantity

        total_amount = money(total_amount)

        # ----------------------------------
        # STEP 2: Create sale header
        # ----------------------------------

        cursor.execute(
            """
            INSERT INTO dbo.sales (total_amount)
            OUTPUT INSERTED.sale_id
            VALUES (?);
            """,
            total_amount
        )

        sale_id = cursor.fetchone()[0]

        # ----------------------------------
        # STEP 3: Insert items and deduct stock
        # ----------------------------------

        for line in sale_lines:

            cursor.execute(
                """
                UPDATE dbo.medicine_batches
                SET quantity = quantity - ?
                WHERE
                    batch_id = ?
                    AND quantity >= ?
                    AND expiry_date >= CAST(GETDATE() AS DATE);
                """,
                line["quantity"],
                line["batch_id"],
                line["quantity"]
            )

            if cursor.rowcount != 1:

                raise RuntimeError(
                    "Stock update failed. "
                    "The transaction will be rolled back."
                )

            cursor.execute(
                """
                INSERT INTO dbo.sale_items (
                    sale_id,
                    batch_id,
                    quantity_sold,
                    unit_price
                )
                VALUES (?, ?, ?, ?);
                """,
                sale_id,
                line["batch_id"],
                line["quantity"],
                line["unit_price"]
            )

        # ----------------------------------
        # STEP 4: Commit complete transaction
        # ----------------------------------

        connection.commit()

        return {
            "success": True,
            "sale_id": sale_id,
            "total_amount": total_amount,
            "items": sale_lines,
            "message": "Sale completed successfully."
        }

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


# ==========================================
# BASIC TEST
# ==========================================

if __name__ == "__main__":

    print("PHARMAPULSE AI - BILLING SERVICE")

    sample_cart = [
        {
            "medicine_id": "M001",
            "quantity": 2
        },
        {
            "medicine_id": "M003",
            "quantity": 1
        }
    ]

    print("\nSample cart validation:")

    for item in sample_cart:
        print(
            item["medicine_id"],
            "| Quantity:",
            item["quantity"]
        )

    print("\nBilling service loaded successfully.")
    print("No actual sale was created.")
