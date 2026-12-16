
import streamlit as st
import pandas as pd
from decimal import Decimal

from billing.database import (
    get_available_medicines,
    get_available_batches
)

from billing.billing_service import create_sale


# ==========================================
# PAGE CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="PharmaPulse AI | Billing",
    page_icon="💊",
    layout="wide"
)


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
    "confirm_sale": False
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

    new_quantity = int(
        st.session_state[quantity_key]
    )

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

        set_notice(
            f'{item["medicine_name"]} removed from cart.'
        )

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

        set_notice(
            f'{item["medicine_name"]} removed from cart.'
        )

        return

    if new_quantity > available_stock:

        set_notice(
            "Available stock limit reached.",
            "error"
        )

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

    set_notice(
        f'{medicine["medicine_name"]} added to cart.'
    )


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
        set_notice(
            f'{removed_item["medicine_name"]} removed from cart.'
        )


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

            price = Decimal(
                str(batch["selling_price"])
            )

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

search_text = st.text_input(
    "Search medicine by name or ID",
    placeholder="Example: Paracetamol",
    key="search_text"
)

try:

    filtered_medicines = get_available_medicines(
        search_text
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
        st.metric(
            "Medicine",
            selected_medicine["medicine_name"]
        )

    with col2:
        st.metric(
            "Available Stock",
            selected_medicine["available_stock"]
        )

    with col3:
        st.metric(
            "Reorder Level",
            selected_medicine["reorder_level"]
        )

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

        st.markdown(f"**{medicine_name}**")

        col1, col2, col3, col4 = st.columns(
            [1, 2, 1, 2]
        )

        with col1:

            st.button(
                "−",
                key=f"minus_{medicine_id}",
                use_container_width=True,
                disabled=item["quantity"] <= 1,
                on_click=change_cart_quantity,
                args=(medicine_id, -1)
            )

        with col2:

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

            st.caption(
                f'Available stock: {available_stock}'
            )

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
            st.session_state.confirm_sale = False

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

    st.caption(
        "Invoice details are retained in this session. "
        "Permanent invoice history will be added later."
    )


# ==========================================
# FOOTER
# ==========================================

st.caption(
    "PharmaPulse AI | Smart Pharmacy Management System"
)
