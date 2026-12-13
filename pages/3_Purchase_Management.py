
import streamlit as st
import pandas as pd
from decimal import Decimal
from datetime import date

from billing.purchase_service import (
    get_suppliers,
    get_medicines,
    add_supplier,
    create_purchase,
    calculate_purchase_total
)


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Purchase Management | PharmaPulse AI",
    page_icon="📦",
    layout="wide"
)

st.title("📦 Purchase Management")
st.caption(
    "Manage supplier purchases, medicine batches "
    "and incoming pharmacy stock."
)


# ==================================================
# SESSION STATE
# ==================================================

if "purchase_cart" not in st.session_state:
    st.session_state.purchase_cart = []

if "purchase_notice" not in st.session_state:
    st.session_state.purchase_notice = None


# ==================================================
# LOAD DATA
# ==================================================

try:
    suppliers = get_suppliers()
    medicines = get_medicines()

except Exception as error:
    st.error(f"Database error: {error}")
    st.stop()


# ==================================================
# NOTIFICATIONS
# ==================================================

if st.session_state.purchase_notice:

    notice_type, notice_message = (
        st.session_state.purchase_notice
    )

    if notice_type == "success":
        st.success(notice_message)
    else:
        st.error(notice_message)

    st.session_state.purchase_notice = None


# ==================================================
# SUPPLIER MANAGEMENT
# ==================================================

st.subheader("🏢 Supplier Details")

supplier_mode = st.radio(
    "Supplier Option",
    ["Select Existing Supplier", "Add New Supplier"],
    horizontal=True
)

selected_supplier_id = None

if supplier_mode == "Select Existing Supplier":

    if not suppliers:
        st.warning("No suppliers found. Add a new supplier.")
        st.stop()

    supplier_options = {
        f'{s["supplier_name"]} '
        f'(ID: {s["supplier_id"]})': s["supplier_id"]
        for s in suppliers
    }

    selected_supplier_label = st.selectbox(
        "Select Supplier",
        list(supplier_options.keys())
    )

    selected_supplier_id = supplier_options[
        selected_supplier_label
    ]

else:

    with st.form("new_supplier_form"):

        new_name = st.text_input("Supplier Name")
        new_contact = st.text_input("Contact Number")
        new_email = st.text_input("Email")
        new_address = st.text_area("Address")

        add_supplier_button = st.form_submit_button(
            "➕ Save New Supplier",
            use_container_width=True
        )

        if add_supplier_button:

            try:
                supplier_id = add_supplier(
                    new_name,
                    new_contact,
                    new_email,
                    new_address
                )

                st.session_state.purchase_notice = (
                    "success",
                    f"Supplier added successfully. ID: {supplier_id}"
                )

                st.rerun()

            except Exception as error:
                st.error(f"Unable to add supplier: {error}")


st.divider()


# ==================================================
# MEDICINE PURCHASE ENTRY
# ==================================================

st.subheader("💊 Add Medicines to Purchase")

if not medicines:
    st.warning("No medicines available.")
    st.stop()


medicine_options = {
    f'{m["medicine_name"]} ({m["medicine_id"]})':
    m
    for m in medicines
}

selected_medicine_label = st.selectbox(
    "Select Medicine",
    list(medicine_options.keys())
)

selected_medicine = medicine_options[
    selected_medicine_label
]


with st.form("purchase_item_form"):

    col1, col2 = st.columns(2)

    with col1:

        batch_number = st.text_input(
            "Batch Number"
        )

        purchase_quantity = st.number_input(
            "Purchase Quantity",
            min_value=1,
            value=10,
            step=1
        )

        purchase_price = st.number_input(
            "Purchase Price per Unit (₹)",
            min_value=0.01,
            value=1.00,
            step=0.50
        )

    with col2:

        selling_price = st.number_input(
            "Selling Price per Unit (₹)",
            min_value=0.01,
            value=float(selected_medicine["unit_price"]),
            step=0.50
        )

        expiry_date = st.date_input(
            "Expiry Date",
            min_value=date.today(),
            value=date.today()
        )

    add_item_button = st.form_submit_button(
        "➕ Add Medicine to Purchase",
        type="primary",
        use_container_width=True
    )


if add_item_button:

    if not batch_number.strip():

        st.error("Please enter a batch number.")

    elif purchase_price <= 0 or selling_price <= 0:

        st.error("Prices must be greater than zero.")

    else:

        duplicate = any(
            item["medicine_id"] == selected_medicine["medicine_id"]
            and item["batch_number"].lower() == batch_number.strip().lower()
            for item in st.session_state.purchase_cart
        )

        if duplicate:

            st.error(
                "This medicine and batch are already in the purchase cart."
            )

        else:

            st.session_state.purchase_cart.append({
                "medicine_id": selected_medicine["medicine_id"],
                "medicine_name": selected_medicine["medicine_name"],
                "batch_number": batch_number.strip(),
                "quantity": int(purchase_quantity),
                "purchase_price": Decimal(str(purchase_price)),
                "selling_price": Decimal(str(selling_price)),
                "expiry_date": expiry_date
            })

            st.success(
                f'{selected_medicine["medicine_name"]} added to purchase cart.'
            )

            st.rerun()


# ==================================================
# PURCHASE CART
# ==================================================

st.divider()
st.subheader("🛒 Purchase Cart")

cart = st.session_state.purchase_cart

if not cart:

    st.info(
        "Your purchase cart is empty. "
        "Add medicines to begin."
    )

else:

    cart_display = []

    for index, item in enumerate(cart, start=1):

        line_total = (
            item["purchase_price"] * item["quantity"]
        )

        cart_display.append({
            "No.": index,
            "Medicine": item["medicine_name"],
            "Batch": item["batch_number"],
            "Quantity": item["quantity"],
            "Purchase Price": float(item["purchase_price"]),
            "Selling Price": float(item["selling_price"]),
            "Expiry Date": item["expiry_date"].strftime("%d-%m-%Y"),
            "Line Total": float(line_total)
        })

    st.dataframe(
        pd.DataFrame(cart_display),
        use_container_width=True,
        hide_index=True
    )

    try:
        purchase_total = calculate_purchase_total(cart)

        col1, col2 = st.columns(2)

        with col1:
            st.metric(
                "Total Medicines",
                len(cart)
            )

        with col2:
            st.metric(
                "Purchase Invoice Total",
                f"₹{purchase_total:,.2f}"
            )

    except Exception as error:
        st.error(str(error))


    # ==================================================
    # REMOVE / CLEAR CART
    # ==================================================

    remove_options = {
        f'{item["medicine_name"]} - {item["batch_number"]}':
        index
        for index, item in enumerate(cart)
    }

    remove_label = st.selectbox(
        "Select item to remove",
        list(remove_options.keys()),
        key="remove_purchase_item"
    )

    col1, col2 = st.columns(2)

    with col1:

        if st.button(
            "🗑️ Remove Selected Item",
            use_container_width=True
        ):

            index = remove_options[remove_label]

            st.session_state.purchase_cart.pop(index)

            st.rerun()

    with col2:

        if st.button(
            "Clear Purchase Cart",
            use_container_width=True
        ):

            st.session_state.purchase_cart = []

            st.rerun()


    # ==================================================
    # SAVE PURCHASE
    # ==================================================

    st.divider()

    st.subheader("✅ Complete Purchase")

    if supplier_mode == "Add New Supplier":

        st.warning(
            "Please save the new supplier first, "
            "then select it from Existing Supplier."
        )

    else:

        confirm_purchase = st.checkbox(
            "I confirm that the purchase and batch details are correct."
        )

        if st.button(
            "💾 Save Purchase Invoice",
            type="primary",
            use_container_width=True,
            disabled=not confirm_purchase
        ):

            try:

                result = create_purchase(
                    selected_supplier_id,
                    cart
                )

                st.session_state.purchase_cart = []

                st.session_state.purchase_notice = (
                    "success",
                    f'Purchase #{result["purchase_id"]} saved successfully. '
                    f'Total: ₹{result["total_amount"]:,.2f}'
                )

                st.rerun()

            except Exception as error:

                st.error(
                    f"Purchase could not be saved: {error}"
                )


# ==================================================
# FOOTER
# ==================================================

st.divider()

st.caption(
    "PharmaPulse AI | Purchase Management | "
    "SQL Server Inventory Integration"
)
