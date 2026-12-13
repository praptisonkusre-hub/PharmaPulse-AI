
import streamlit as st
import pandas as pd
from decimal import Decimal
from html import escape
import streamlit.components.v1 as components
from datetime import datetime

from billing.database import (
    get_available_medicines,
    get_available_batches
)

from billing.billing_service import create_sale


# ==========================================
# SESSION STATE
# ==========================================

defaults = {
    "cart": [],
    "last_bill": None,
    "search_text": "",
    "quantity_input": 1,
    "medicine_select": None,
    "remove_select": None,
    "billing_notice": None,
    "confirm_sale": False,
    "invoice_print_mode": None
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# ==========================================
# LOAD MEDICINES
# ==========================================

try:
    medicines = get_available_medicines()

except Exception as error:
    st.error(f"Unable to load medicines: {error}")
    st.stop()

if not medicines:
    st.warning("No medicines found in database.")
    st.stop()

medicine_lookup = {
    medicine["medicine_id"]: medicine
    for medicine in medicines
}


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def reset_selection():

    st.session_state.search_text = ""
    st.session_state.quantity_input = 1
    st.session_state.medicine_select = medicines[0]["medicine_id"]


def set_notice(message, notice_type="success"):

    st.session_state.billing_notice = (
        notice_type,
        message
    )


def update_cart_quantity(medicine_id):

    quantity_key = f"cart_qty_{medicine_id}"

    new_quantity = int(st.session_state[quantity_key])

    item = next(
        (
            item for item in st.session_state.cart
            if item["medicine_id"] == medicine_id
        ),
        None
    )

    if not item:
        return

    if new_quantity == 0:

        st.session_state.cart = [
            item for item in st.session_state.cart
            if item["medicine_id"] != medicine_id
        ]

        set_notice(f'{item["medicine_name"]} removed from cart.')
        return

    available_stock = int(
        medicine_lookup[medicine_id]["available_stock"]
    )

    if new_quantity > available_stock:

        st.session_state[quantity_key] = item["quantity"]

        set_notice(
            "Requested quantity exceeds available stock.",
            "error"
        )
        return

    item["quantity"] = new_quantity

    set_notice(
        f'{item["medicine_name"]} quantity updated to {new_quantity}.'
    )


def change_cart_quantity(medicine_id, change):

    item = next(
        (
            item for item in st.session_state.cart
            if item["medicine_id"] == medicine_id
        ),
        None
    )

    if not item:
        return

    new_quantity = item["quantity"] + change

    available_stock = int(
        medicine_lookup[medicine_id]["available_stock"]
    )

    if new_quantity <= 0:

        st.session_state.cart = [
            item for item in st.session_state.cart
            if item["medicine_id"] != medicine_id
        ]

        set_notice(f'{item["medicine_name"]} removed from cart.')
        return

    if new_quantity > available_stock:

        set_notice("Available stock limit reached.", "error")
        return

    item["quantity"] = new_quantity

    st.session_state[
        f"cart_qty_{medicine_id}"
    ] = new_quantity

    set_notice(
        f'{item["medicine_name"]} quantity updated to {new_quantity}.'
    )


def add_medicine_to_cart():

    medicine_id = st.session_state.medicine_select
    quantity = int(st.session_state.quantity_input)

    medicine = medicine_lookup[medicine_id]

    existing_item = next(
        (
            item for item in st.session_state.cart
            if item["medicine_id"] == medicine_id
        ),
        None
    )

    new_quantity = quantity

    if existing_item:
        new_quantity += existing_item["quantity"]

    if new_quantity > medicine["available_stock"]:

        set_notice(
            "Requested quantity exceeds available stock.",
            "error"
        )
        return

    if existing_item:
        existing_item["quantity"] = new_quantity

    else:

        st.session_state.cart.append({
            "medicine_id": medicine_id,
            "medicine_name": medicine["medicine_name"],
            "quantity": new_quantity
        })

    st.session_state[
        f"cart_qty_{medicine_id}"
    ] = new_quantity

    reset_selection()

    set_notice(f'{medicine["medicine_name"]} added to cart.')


def remove_selected_medicine():

    remove_id = st.session_state.remove_select

    removed_item = next(
        (
            item for item in st.session_state.cart
            if item["medicine_id"] == remove_id
        ),
        None
    )

    st.session_state.cart = [
        item for item in st.session_state.cart
        if item["medicine_id"] != remove_id
    ]

    reset_selection()

    if removed_item:
        set_notice(f'{removed_item["medicine_name"]} removed from cart.')


def clear_shopping_cart():

    st.session_state.cart = []

    reset_selection()

    set_notice("Shopping cart cleared successfully.")


def get_cart_preview(cart):

    preview = []
    grand_total = Decimal("0.00")

    for item in cart:

        medicine_id = item["medicine_id"]
        quantity_needed = item["quantity"]

        batches = get_available_batches(medicine_id)

        remaining = quantity_needed
        medicine_total = Decimal("0.00")
        allocations = []

        for batch in batches:

            if remaining <= 0:
                break

            allocated = min(
                remaining,
                batch["quantity"]
            )

            price = Decimal(str(batch["selling_price"]))

            medicine_total += price * allocated

            allocations.append(
                f'{batch["batch_number"]}: {allocated} units'
            )

            remaining -= allocated

        if remaining > 0:

            raise ValueError(
                f'Insufficient available stock for {item["medicine_name"]}.'
            )

        grand_total += medicine_total

        preview.append({
            "Medicine": item["medicine_name"],
            "Quantity": quantity_needed,
            "FEFO Batches": ", ".join(allocations),
            "Amount (₹)": float(medicine_total)
        })

    return preview, grand_total


# ==========================================
# PRINT INVOICE HTML
# ==========================================


def build_invoice_html(bill_data, paper_size):
    """Professional ASHLESHA PHARMACY invoice."""

    is_thermal = paper_size == "thermal"

    page_css = (
        "@page { size: 80mm auto; margin: 4mm; }"
        if is_thermal
        else "@page { size: A4; margin: 12mm; }"
    )

    rows = []

    for index, line in enumerate(bill_data["items"], start=1):

        medicine_id = line.get("medicine_id", "")

        medicine_name = medicine_lookup.get(
            medicine_id, {}
        ).get("medicine_name", medicine_id)

        quantity = int(line.get("quantity", 0))
        unit_price = float(line.get("unit_price", 0))
        line_total = float(
            line.get("line_total", quantity * unit_price)
        )

        rows.append(f"""
            <tr>
                <td>{index}</td>
                <td>
                    {escape(str(medicine_name))}
                    <small>{escape(str(line.get('batch_number', '')))}</small>
                </td>
                <td class="num">{quantity}</td>
                <td class="num">₹{unit_price:.2f}</td>
                <td class="num">₹{line_total:.2f}</td>
            </tr>
        """)

    total = float(bill_data["total_amount"])

    heading_size = "19px" if is_thermal else "29px"
    body_size = "10px" if is_thermal else "13px"

    padding = "3mm" if is_thermal else "8mm"

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>ASHLESHA PHARMACY Invoice</title>

        <style>
            {page_css}

            * {{
                box-sizing: border-box;
            }}

            body {{
                font-family: Arial, sans-serif;
                color: #111;
                background: white;
                margin: 0 auto;
                max-width: {"80mm" if is_thermal else "190mm"};
                font-size: {body_size};
            }}

            .invoice {{
                padding: {padding};
            }}

            .header {{
                text-align: center;
                border-bottom: 2px solid #198754;
                padding-bottom: 12px;
            }}

            .logo {{
                color: #198754;
                font-size: 27px;
                font-weight: bold;
                margin-bottom: 3px;
            }}

            h1 {{
                color: #198754;
                font-size: {heading_size};
                margin: 3px 0 6px;
                font-weight: bold;
            }}

            .address {{
                font-size: {body_size};
                margin: 4px 0;
                line-height: 1.5;
            }}

            .phone {{
                font-weight: bold;
                margin-top: 5px;
            }}

            .invoice-title {{
                text-align: center;
                font-size: { "15px" if is_thermal else "21px" };
                font-weight: bold;
                margin: 16px 0 12px;
                padding: 6px;
                border: 1px solid #222;
            }}

            .details {{
                display: flex;
                justify-content: space-between;
                margin-bottom: 12px;
                line-height: 1.8;
            }}

            table {{
                width: 100%;
                border-collapse: collapse;
                margin-top: 10px;
            }}

            th, td {{
                border: 1px solid #444;
                padding: 7px 4px;
                text-align: left;
                vertical-align: top;
            }}

            th {{
                background: #eeeeee;
                font-weight: bold;
            }}

            .num {{
                text-align: right;
                white-space: nowrap;
            }}

            small {{
                display: block;
                font-size: 9px;
                color: #555;
                margin-top: 3px;
            }}

            .subtotal {{
                text-align: right;
                margin-top: 15px;
                font-size: { "12px" if is_thermal else "15px" };
            }}

            .grand-total {{
                text-align: right;
                font-weight: bold;
                font-size: { "16px" if is_thermal else "22px" };
                padding: 10px;
                margin-top: 8px;
                background: #eeeeee;
                border: 1px solid #444;
            }}

            .thanks {{
                text-align: center;
                margin-top: 25px;
                padding-top: 12px;
                border-top: 1px solid #444;
                line-height: 1.6;
            }}

            .footer {{
                text-align: right;
                font-size: 10px;
                font-style: italic;
                margin-top: 12px;
                border-top: 1px solid #444;
                padding-top: 8px;
            }}

            .print-btn {{
                display: block;
                margin: 15px auto;
                padding: 10px 20px;
                background: #198754;
                color: white;
                border: none;
                cursor: pointer;
                border-radius: 4px;
                font-size: 14px;
            }}

            @media print {{
                .print-btn {{
                    display: none !important;
                }}

                body {{
                    max-width: none;
                }}
            }}
        </style>
    </head>

    <body>

        <div class="invoice">

            <div class="header">

                <div class="logo">✚</div>

                <h1>ASHLESHA PHARMACY</h1>

                <div class="address">
                    At Post: Mandgaon,<br>
                    Tah. Samudrapur, Dist. Wardha
                </div>

                <div class="phone">
                    Contact: 9322795664
                </div>

            </div>

            <div class="invoice-title">
                SALES INVOICE
            </div>

            <div class="details">

                <div>
                    <strong>Bill No:</strong>
                    {escape(str(bill_data['sale_id']))}
                    <br>

                    <strong>Date:</strong>
                    {datetime.now().strftime("%d-%m-%Y %H:%M")}
                </div>

                <div>
                    <strong>Invoice Type:</strong><br>
                    {"Thermal Receipt" if is_thermal else "A4 Invoice"}
                </div>

            </div>

            <table>

                <thead>
                    <tr>
                        <th>Sr.</th>
                        <th>Medicine / Batch</th>
                        <th class="num">Qty</th>
                        <th class="num">Rate (₹)</th>
                        <th class="num">Amount (₹)</th>
                    </tr>
                </thead>

                <tbody>
                    {''.join(rows)}
                </tbody>

            </table>

            <div class="subtotal">
                Sub Total: ₹{total:.2f}
            </div>

            <div class="grand-total">
                Grand Total: ₹{total:.2f}
            </div>

            <div class="thanks">
                Thank you for shopping with<br>
                <strong>ASHLESHA PHARMACY!</strong>
                <br>
                Get well soon.
            </div>

            <div class="footer">
                Powered by PharmaPulse AI
            </div>

        </div>

        <button class="print-btn" onclick="window.print()">
            Print / Save as PDF
        </button>

    </body>
    </html>
    """



# ==========================================
# HEADER
# ==========================================

st.title("💊 PharmaPulse AI")

st.subheader("Pharmacy Billing & Point of Sale")

st.caption(
    "Smart billing | FEFO batch allocation | "
    "Live SQL Server inventory"
)

st.divider()


# ==========================================
# NOTIFICATIONS
# ==========================================

if st.session_state.billing_notice:

    notice_type, notice_message = (
        st.session_state.billing_notice
    )

    if notice_type == "success":
        st.success(notice_message)

    else:
        st.error(notice_message)

    st.session_state.billing_notice = None


# ==========================================
# SELECT MEDICINE
# ==========================================

st.header("1. Select Medicine")

st.text_input(
    "Search medicine by name or ID",
    placeholder="Example: Paracetamol",
    key="search_text"
)

try:

    filtered_medicines = get_available_medicines(
        st.session_state.search_text
    )

except Exception as error:

    st.error(f"Medicine search failed: {error}")
    st.stop()


if filtered_medicines:

    medicine_options = {
        medicine["medicine_id"]: (
            f'{medicine["medicine_name"]} '
            f'({medicine["medicine_id"]}) '
            f'| Stock: {medicine["available_stock"]}'
        )
        for medicine in filtered_medicines
    }

    available_ids = list(medicine_options.keys())

    if st.session_state.medicine_select not in available_ids:
        st.session_state.medicine_select = available_ids[0]

    selected_medicine_id = st.selectbox(
        "Choose medicine",
        options=available_ids,
        format_func=lambda medicine_id: medicine_options[medicine_id],
        key="medicine_select"
    )

    selected_medicine = medicine_lookup[selected_medicine_id]

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Medicine", selected_medicine["medicine_name"])

    with col2:
        st.metric("Available Stock", selected_medicine["available_stock"])

    with col3:
        st.metric("Reorder Level", selected_medicine["reorder_level"])

    max_quantity = max(
        1,
        int(selected_medicine["available_stock"])
    )

    if st.session_state.quantity_input > max_quantity:
        st.session_state.quantity_input = 1

    st.number_input(
        "Enter quantity",
        min_value=1,
        max_value=max_quantity,
        step=1,
        key="quantity_input"
    )

    st.button(
        "➕ Add to Cart",
        type="primary",
        use_container_width=True,
        on_click=add_medicine_to_cart
    )

else:

    st.info("No matching medicines found.")


st.divider()


# ==========================================
# SHOPPING CART
# ==========================================

st.header("2. Shopping Cart")

if st.session_state.cart:

    st.subheader("Edit Medicine Quantities")

    st.caption(
        "Use + or - buttons, or enter the quantity directly. "
        "Set quantity to 0 to remove a medicine."
    )

    for item in list(st.session_state.cart):

        medicine_id = item["medicine_id"]
        medicine_name = item["medicine_name"]

        available_stock = int(
            medicine_lookup[medicine_id]["available_stock"]
        )

        quantity_key = f"cart_qty_{medicine_id}"

        if quantity_key not in st.session_state:
            st.session_state[quantity_key] = item["quantity"]

        col1, col2, col3, col4 = st.columns([3, 1, 1, 2])

        with col1:
            st.write(f"**{medicine_name}**")

        with col2:
            st.button(
                "-",
                key=f"minus_{medicine_id}",
                use_container_width=True,
                disabled=item["quantity"] <= 1,
                on_click=change_cart_quantity,
                args=(medicine_id, -1)
            )

        with col3:
            st.button(
                "+",
                key=f"plus_{medicine_id}",
                use_container_width=True,
                disabled=item["quantity"] >= available_stock,
                on_click=change_cart_quantity,
                args=(medicine_id, 1)
            )

        with col4:
            st.number_input(
                "Quantity",
                min_value=0,
                max_value=available_stock,
                step=1,
                key=quantity_key,
                label_visibility="collapsed",
                on_change=update_cart_quantity,
                args=(medicine_id,)
            )

        st.caption(f"Available stock: {available_stock}")
        st.divider()

    try:

        preview, grand_total = get_cart_preview(
            st.session_state.cart
        )

        st.subheader("Bill Summary")

        st.dataframe(
            pd.DataFrame(preview),
            use_container_width=True,
            hide_index=True
        )

        st.metric(
            "Total Bill Amount",
            f"₹{grand_total:.2f}"
        )

    except Exception as error:

        st.error(f"Unable to calculate bill: {error}")
        grand_total = Decimal("0.00")

    st.subheader("Remove Medicine")

    remove_options = {
        item["medicine_id"]: (
            f'{item["medicine_name"]} ({item["medicine_id"]})'
        )
        for item in st.session_state.cart
    }

    remove_ids = list(remove_options.keys())

    if st.session_state.remove_select not in remove_ids:
        st.session_state.remove_select = remove_ids[0]

    st.selectbox(
        "Select medicine to remove",
        options=remove_ids,
        format_func=lambda medicine_id: remove_options[medicine_id],
        key="remove_select"
    )

    col1, col2 = st.columns(2)

    with col1:

        st.button(
            "🗑️ Remove Selected",
            use_container_width=True,
            on_click=remove_selected_medicine
        )

    with col2:

        st.button(
            "Clear Cart",
            use_container_width=True,
            on_click=clear_shopping_cart
        )

    st.divider()

    # ======================================
    # COMPLETE BILLING
    # ======================================

    st.header("3. Complete Billing")

    st.warning(
        "Completing this sale will permanently save "
        "the transaction and deduct medicine stock."
    )

    confirm_sale = st.checkbox(
        "I confirm that the cart and quantities are correct.",
        key="confirm_sale"
    )

    if st.button(
        "💳 Complete Sale",
        type="primary",
        use_container_width=True,
        disabled=not confirm_sale
    ):

        try:

            result = create_sale(
                st.session_state.cart
            )

            st.session_state.last_bill = result
            st.session_state.cart = []
            st.session_state.invoice_print_mode = None

            st.session_state.billing_notice = (
                "success",
                "Sale completed successfully!"
            )

            st.rerun()

        except Exception as error:

            st.error(
                f"Sale could not be completed: {error}"
            )

else:

    st.info(
        "Your shopping cart is empty. Add medicines to begin."
    )


st.divider()


# ==========================================
# LATEST GENERATED INVOICE
# ==========================================

if st.session_state.last_bill:

    bill = st.session_state.last_bill

    st.header("4. Latest Generated Invoice")

    st.success(
        f'Bill Number: {bill["sale_id"]}'
    )

    st.metric(
        "Final Bill Amount",
        f'₹{bill["total_amount"]:.2f}'
    )

    invoice_data = []

    for item in bill["items"]:

        invoice_data.append({
            "Medicine ID": item["medicine_id"],
            "Batch Number": item["batch_number"],
            "Quantity": item["quantity"],
            "Unit Price": float(item["unit_price"]),
            "Total": float(item["line_total"])
        })

    st.dataframe(
        pd.DataFrame(invoice_data),
        use_container_width=True,
        hide_index=True
    )

    # ==========================================
    # PRINT OPTIONS
    # ==========================================

    st.subheader("🖨️ Print or Save Invoice")

    st.caption(
        "Select your preferred invoice format. "
        "You can print it or save it as PDF."
    )

    print_col1, print_col2 = st.columns(2)

    with print_col1:

        if st.button(
            "🧾 Prepare Thermal Receipt",
            use_container_width=True
        ):

            st.session_state.invoice_print_mode = "thermal"

    with print_col2:

        if st.button(
            "📄 Prepare A4 Invoice",
            use_container_width=True
        ):

            st.session_state.invoice_print_mode = "a4"

    print_mode = st.session_state.invoice_print_mode

    if print_mode in ("thermal", "a4"):

        components.html(
            build_invoice_html(bill, print_mode),
            height=520 if print_mode == "a4" else 430,
            scrolling=True
        )

    st.caption(
        "Invoice details are retained in the current session. "
        "Permanent invoice history and reprinting after a new session "
        "are not yet implemented."
    )


# ==========================================
# FOOTER
# ==========================================

st.caption(
    "PharmaPulse AI | Smart Pharmacy Management System"
)
