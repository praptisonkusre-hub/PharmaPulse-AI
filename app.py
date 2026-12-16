
import streamlit as st
import pandas as pd
import pyodbc
import plotly.express as px
import sys
from pathlib import Path

# =====================================================
# PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="PharmaPulse AI",
    page_icon="💊",
    layout="wide"
)

st.title("💊 PharmaPulse AI")
st.caption("Smart Pharmacy Management & Inventory Intelligence")

BASE_DIR = Path(__file__).resolve().parent
ASSISTANT_DIR = BASE_DIR / "ai_assistant"

# =====================================================
# DATABASE CONNECTION
# =====================================================

CONNECTION_STRING = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=.\\SQLEXPRESS;"
    "DATABASE=PharmaPulse_AI;"
    "Trusted_Connection=yes;"
    "Encrypt=yes;"
    "TrustServerCertificate=yes;"
)


def get_connection():
    return pyodbc.connect(CONNECTION_STRING)


def load_data(query):
    conn = get_connection()
    try:
        return pd.read_sql_query(query, conn)
    finally:
        conn.close()


# =====================================================
# SQL QUERIES
# =====================================================

INVENTORY_QUERY = """
SELECT
    m.medicine_id,
    m.medicine_name,
    m.reorder_level,
    COALESCE(SUM(b.quantity), 0) AS available_stock,
    COALESCE(
        SUM(b.quantity * b.purchase_price), 0
    ) AS inventory_value
FROM medicines m
LEFT JOIN medicine_batches b
    ON m.medicine_id = b.medicine_id
GROUP BY
    m.medicine_id,
    m.medicine_name,
    m.reorder_level
ORDER BY m.medicine_name;
"""

EXPIRY_QUERY = """
SELECT
    m.medicine_name,
    b.batch_number,
    b.quantity,
    b.expiry_date,
    DATEDIFF(
        DAY,
        CAST(GETDATE() AS DATE),
        CAST(b.expiry_date AS DATE)
    ) AS days_to_expiry
FROM medicine_batches b
INNER JOIN medicines m
    ON b.medicine_id = m.medicine_id
WHERE b.quantity > 0
ORDER BY b.expiry_date;
"""

SALES_QUERY = """
SELECT
    COUNT(*) AS total_sales,
    COALESCE(SUM(total_amount), 0) AS total_revenue
FROM sales;
"""

SALES_DETAILS_QUERY = """
SELECT
    COALESCE(SUM(si.quantity_sold), 0) AS units_sold,
    COALESCE(
        SUM(si.quantity_sold * si.unit_price), 0
    ) AS item_revenue,
    COALESCE(
        SUM(si.quantity_sold * b.purchase_price), 0
    ) AS cost_of_goods_sold
FROM sale_items si
INNER JOIN medicine_batches b
    ON si.batch_id = b.batch_id;
"""

PURCHASE_QUERY = """
SELECT
    COUNT(*) AS total_purchases,
    COALESCE(SUM(total_amount), 0) AS total_purchase_amount
FROM purchases;
"""

PURCHASE_DETAILS_QUERY = """
SELECT
    COALESCE(SUM(quantity_purchased), 0)
        AS units_purchased
FROM purchase_items;
"""


# =====================================================
# REFRESH DASHBOARD
# =====================================================

if st.sidebar.button(
    "🔄 Refresh Dashboard",
    use_container_width=True
):
    st.cache_data.clear()
    st.rerun()


# =====================================================
# LOAD DATABASE DATA
# =====================================================

@st.cache_data(ttl=30)
def get_dashboard_data():

    return (
        load_data(INVENTORY_QUERY),
        load_data(EXPIRY_QUERY),
        load_data(SALES_QUERY),
        load_data(SALES_DETAILS_QUERY),
        load_data(PURCHASE_QUERY),
        load_data(PURCHASE_DETAILS_QUERY)
    )


try:

    (
        inventory,
        expiry,
        sales,
        sales_details,
        purchases,
        purchase_details
    ) = get_dashboard_data()

except Exception as error:

    st.error("Database connection or query error.")
    st.exception(error)
    st.stop()


# =====================================================
# INVENTORY DATA PROCESSING
# =====================================================

inventory["medicine_id"] = (
    inventory["medicine_id"].astype(str).str.strip()
)

inventory["available_stock"] = pd.to_numeric(
    inventory["available_stock"],
    errors="coerce"
).fillna(0)

inventory["reorder_level"] = pd.to_numeric(
    inventory["reorder_level"],
    errors="coerce"
).fillna(0)

inventory["inventory_value"] = pd.to_numeric(
    inventory["inventory_value"],
    errors="coerce"
).fillna(0)

inventory["stock_status"] = inventory.apply(
    lambda row:
        "LOW STOCK"
        if row["available_stock"] <= row["reorder_level"]
        else "SUFFICIENT",
    axis=1
)

inventory["target_stock"] = (
    inventory["reorder_level"] * 2
)

inventory["suggested_reorder"] = (
    inventory["target_stock"]
    - inventory["available_stock"]
).clip(lower=0)


# =====================================================
# EXPIRY PROCESSING
# =====================================================

expiry["days_to_expiry"] = pd.to_numeric(
    expiry["days_to_expiry"],
    errors="coerce"
)

expiry["expiry_status"] = expiry[
    "days_to_expiry"
].apply(
    lambda days:
        "EXPIRED" if pd.notna(days) and days < 0
        else "CRITICAL" if pd.notna(days) and days <= 30
        else "WARNING" if pd.notna(days) and days <= 90
        else "SAFE"
)


# =====================================================
# FINANCIAL CALCULATIONS
# =====================================================

total_medicines = len(inventory)
total_batches = len(expiry)

total_stock = int(
    inventory["available_stock"].sum()
)

inventory_value = inventory[
    "inventory_value"
].sum()

total_sales = int(
    sales.iloc[0]["total_sales"]
)

total_revenue = float(
    sales.iloc[0]["total_revenue"]
)

total_purchases = int(
    purchases.iloc[0]["total_purchases"]
)

purchase_amount = float(
    purchases.iloc[0]["total_purchase_amount"]
)

units_sold = int(
    sales_details.iloc[0]["units_sold"]
)

item_revenue = float(
    sales_details.iloc[0]["item_revenue"]
)

cogs = float(
    sales_details.iloc[0]["cost_of_goods_sold"]
)

units_purchased = int(
    purchase_details.iloc[0]["units_purchased"]
)

gross_profit = item_revenue - cogs

gross_margin = (
    gross_profit / item_revenue * 100
    if item_revenue > 0 else 0
)

low_stock = inventory[
    inventory["stock_status"] == "LOW STOCK"
]

expired = expiry[
    expiry["expiry_status"] == "EXPIRED"
]

critical_expiry = expiry[
    expiry["expiry_status"] == "CRITICAL"
]

warning_expiry = expiry[
    expiry["expiry_status"] == "WARNING"
]


# =====================================================
# DASHBOARD OVERVIEW
# =====================================================

st.divider()
st.header("📊 Dashboard Overview")

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Medicines", total_medicines)
c2.metric("Total Batches", total_batches)
c3.metric("Total Stock Units", f"{total_stock:,}")
c4.metric("Inventory Value", f"₹{inventory_value:,.2f}")


# =====================================================
# SMART INVENTORY ALERTS
# =====================================================

st.divider()
st.header("🚨 Smart Inventory Alerts")

a1, a2, a3, a4 = st.columns(4)

a1.metric("Low Stock Medicines", len(low_stock))
a2.metric("Expired Batches", len(expired))
a3.metric("Expiring Within 30 Days", len(critical_expiry))
a4.metric("Expiring Within 31–90 Days", len(warning_expiry))

if not expired.empty:
    st.error("Expired medicine batches detected.")

if not critical_expiry.empty:
    st.warning("Some batches are expiring within 30 days.")

if not low_stock.empty:
    st.warning("Some medicines require stock replenishment.")

if (
    expired.empty
    and critical_expiry.empty
    and low_stock.empty
):
    st.success("No critical inventory alerts currently.")


# =====================================================
# INVENTORY MANAGEMENT
# =====================================================

st.divider()
st.header("📦 Inventory Management")

st.dataframe(
    inventory[
        [
            "medicine_id",
            "medicine_name",
            "available_stock",
            "reorder_level",
            "stock_status",
            "inventory_value"
        ]
    ],
    use_container_width=True,
    hide_index=True
)


# =====================================================
# SMART REORDER SUGGESTIONS
# =====================================================

st.divider()
st.header("🧠 Smart Reorder Suggestions")

reorder_data = inventory[
    inventory["suggested_reorder"] > 0
].copy()

if not reorder_data.empty:

    reorder_data["suggested_reorder"] = (
        reorder_data["suggested_reorder"].astype(int)
    )

    st.info(
        "Target stock is calculated as twice the configured "
        "reorder level. Suggested quantities are rule-based."
    )

    st.dataframe(
        reorder_data[
            [
                "medicine_name",
                "available_stock",
                "reorder_level",
                "target_stock",
                "suggested_reorder"
            ]
        ],
        use_container_width=True,
        hide_index=True
    )

else:
    st.success("No reorder suggestions currently.")


# =====================================================
# INVENTORY CHART
# =====================================================

st.divider()
st.header("📈 Medicine-wise Stock Analysis")

stock_fig = px.bar(
    inventory,
    x="medicine_name",
    y="available_stock",
    color="stock_status",
    title="Available Stock by Medicine",
    labels={
        "medicine_name": "Medicine",
        "available_stock": "Available Stock",
        "stock_status": "Stock Status"
    }
)

st.plotly_chart(
    stock_fig,
    use_container_width=True
)


# =====================================================
# SALES ANALYTICS
# =====================================================

st.divider()
st.header("💰 Sales Analytics")

s1, s2, s3 = st.columns(3)

s1.metric("Total Sales", total_sales)
s2.metric("Total Revenue", f"₹{total_revenue:,.2f}")
s3.metric("Units Sold", f"{units_sold:,}")


# =====================================================
# PURCHASE ANALYTICS
# =====================================================

st.divider()
st.header("🛒 Purchase Analytics")

p1, p2, p3 = st.columns(3)

p1.metric("Total Purchases", total_purchases)
p2.metric("Purchase Expenditure", f"₹{purchase_amount:,.2f}")
p3.metric("Units Purchased", f"{units_purchased:,}")


# =====================================================
# GROSS PROFIT ANALYSIS
# =====================================================

st.divider()
st.header("📊 Gross Profit Analysis")

g1, g2, g3 = st.columns(3)

g1.metric("Sales Revenue", f"₹{item_revenue:,.2f}")
g2.metric("Cost of Goods Sold", f"₹{cogs:,.2f}")
g3.metric("Gross Profit", f"₹{gross_profit:,.2f}")

st.metric(
    "Gross Profit Margin",
    f"{gross_margin:.2f}%"
)

st.caption(
    "Gross profit = Sales revenue − Cost of goods sold. "
    "This is not net profit; operating expenses and taxes are excluded."
)


# =====================================================
# EXPIRY MONITORING
# =====================================================

st.divider()
st.header("📅 Medicine Expiry Monitoring")

if not expiry.empty:

    st.dataframe(
        expiry[
            [
                "medicine_name",
                "batch_number",
                "quantity",
                "expiry_date",
                "days_to_expiry",
                "expiry_status"
            ]
        ],
        use_container_width=True,
        hide_index=True
    )

else:
    st.info("No medicine batches available.")


# =====================================================
# AI DEMAND FORECASTING
# =====================================================

st.divider()
st.header("🤖 AI-Based Medicine Demand Forecasting")

forecast_path = (
    BASE_DIR / "local_7_day_demand_forecast.csv"
)

if forecast_path.exists():

    try:

        forecast = pd.read_csv(forecast_path)

        required_columns = {
            "medicine_id",
            "date",
            "predicted_demand"
        }

        missing_columns = (
            required_columns - set(forecast.columns)
        )

        if missing_columns:

            st.error(
                "Forecast CSV is missing columns: "
                + ", ".join(sorted(missing_columns))
            )

        else:

            forecast["medicine_id"] = (
                forecast["medicine_id"]
                .astype(str)
                .str.strip()
            )

            forecast["date"] = pd.to_datetime(
                forecast["date"],
                errors="coerce"
            )

            forecast["predicted_demand"] = pd.to_numeric(
                forecast["predicted_demand"],
                errors="coerce"
            )

            forecast = forecast.dropna(
                subset=[
                    "medicine_id",
                    "date",
                    "predicted_demand"
                ]
            )

            if (forecast["predicted_demand"] < 0).any():
                st.warning(
                    "Negative predictions detected. "
                    "They will be treated as zero for stock planning."
                )

            forecast["predicted_demand"] = (
                forecast["predicted_demand"].clip(lower=0)
            )

            if forecast.empty:

                st.warning(
                    "Forecast file is empty or contains invalid data."
                )

            else:
                                # Validate 7-day forecast completeness

                forecast["date"] = forecast["date"].dt.normalize()

                if forecast.duplicated(
                    subset=["medicine_id", "date"]
                ).any():
                    st.error(
                        "Forecast contains duplicate medicine-date records."
                    )
                    st.stop()

                unique_dates = forecast["date"].nunique()

                if unique_dates != 7:
                    st.error(
                        f"Expected 7 forecast dates, found {unique_dates}."
                    )
                    st.stop()

                records_per_medicine = (
                    forecast.groupby("medicine_id")["date"].nunique()
                )

                if (records_per_medicine != 7).any():
                    st.error(
                        "Every medicine must have exactly 7 forecast dates."
                    )
                    st.stop()

                medicine_lookup = inventory[
                    ["medicine_id", "medicine_name", "available_stock"]
                ].drop_duplicates()

                forecast = forecast.merge(
                    medicine_lookup[
                        ["medicine_id", "medicine_name"]
                    ],
                    on="medicine_id",
                    how="left"
                )

                forecast["medicine_name"] = (
                    forecast["medicine_name"]
                    .fillna(forecast["medicine_id"])
                )

                # FORECAST SUMMARY

                total_demand = forecast[
                    "predicted_demand"
                ].sum()

                medicine_count = forecast[
                    "medicine_id"
                ].nunique()

                date_count = forecast[
                    "date"
                ].nunique()

                f1, f2, f3 = st.columns(3)

                f1.metric(
                    "Total Predicted Demand",
                    f"{total_demand:,.0f} units"
                )

                f2.metric(
                    "Medicines Forecasted",
                    medicine_count
                )

                f3.metric(
                    "Forecast Duration",
                    f"{date_count} Days"
                )

                st.caption(
                    "Forecast generated from the existing forecast CSV. "
                    "Forecast quality depends on the historical data and "
                    "model used to create it."
                )

                # MEDICINE-WISE FORECAST

                st.subheader(
                    "📈 Medicine-wise Demand Prediction"
                )

                medicine_options = sorted(
                    forecast["medicine_name"].unique().tolist()
                )

                selected_medicine = st.selectbox(
                    "Select Medicine",
                    medicine_options,
                    key="forecast_medicine"
                )


                filtered_forecast = forecast[
                    forecast["medicine_name"] == selected_medicine
                ].sort_values("date").copy()

                filtered_forecast["forecast_date_label"] = (
                    filtered_forecast["date"].dt.strftime("%d %b %Y")
                )

                forecast_fig = px.line(
                    filtered_forecast,
                    x="forecast_date_label",
                    y="predicted_demand",
                    markers=True,
                    title=f"7-Day Demand Forecast - {selected_medicine}",
                    labels={
                            "forecast_date_label": "Forecast Date",
                            "predicted_demand": "Predicted Demand (Units)"
                    }
                )

                forecast_fig.update_layout(
                    xaxis=dict(
                       type="category",
                       title="Forecast Date"
                    )
                )

                st.plotly_chart(
                    forecast_fig,
                    use_container_width=True
         )

                # DETAILED FORECAST TABLE

                st.subheader(
                    "📋 Detailed Demand Forecast"
                )

                st.dataframe(
                    filtered_forecast[
                        [
                            "date",
                            "medicine_id",
                            "medicine_name",
                            "predicted_demand"
                        ]
                    ],
                    use_container_width=True,
                    hide_index=True
                )

                # STOCK SHORTAGE PREDICTION

                st.divider()

                st.subheader(
                    "⚠️ Forecast-Based Stock Shortage Analysis"
                )

                demand_summary = (
                    forecast.groupby(
                        ["medicine_id", "medicine_name"],
                        as_index=False
                    )["predicted_demand"]
                    .sum()
                )

                demand_summary = demand_summary.merge(
                    inventory[
                        [
                            "medicine_id",
                            "available_stock",
                            "reorder_level"
                        ]
                    ],
                    on="medicine_id",
                    how="left"
                )

                demand_summary["available_stock"] = (
                    demand_summary["available_stock"].fillna(0)
                )

                demand_summary["predicted_demand"] = (
                    demand_summary["predicted_demand"].round(2)
                )

                demand_summary["expected_remaining_stock"] = (
                    demand_summary["available_stock"]
                    - demand_summary["predicted_demand"]
                )

                demand_summary["additional_stock_needed"] = (
                    demand_summary["predicted_demand"]
                    - demand_summary["available_stock"]
                ).clip(lower=0).apply(
                    lambda value: int(value) if value == int(value)
                    else int(value) + 1
                )

                demand_summary["forecast_status"] = (
                    demand_summary["expected_remaining_stock"].apply(
                        lambda value:
                            "SHORTAGE" if value < 0
                            else "LOW AFTER DEMAND" if value <= 0
                            else "SUFFICIENT"
                    )
                )

                st.dataframe(
                    demand_summary[
                        [
                            "medicine_name",
                            "available_stock",
                            "predicted_demand",
                            "expected_remaining_stock",
                            "additional_stock_needed",
                            "forecast_status"
                        ]
                    ],
                    use_container_width=True,
                    hide_index=True
                )

                shortage_data = demand_summary[
                    demand_summary["forecast_status"] == "SHORTAGE"
                ]

                if not shortage_data.empty:

                    st.error(
                        f"{len(shortage_data)} medicines may face "
                        "a stock shortage during the forecast period."
                    )

                else:

                    st.success(
                        "No forecast-based stock shortage detected."
                    )

                # DOWNLOAD FORECAST REPORT

                st.subheader(
                    "⬇️ Download Forecast Report"
                )

                csv_data = forecast.to_csv(
                    index=False
                ).encode("utf-8")

                st.download_button(
                    label="Download Complete Forecast Report",
                    data=csv_data,
                    file_name="PharmaPulse_AI_Demand_Forecast.csv",
                    mime="text/csv"
                )

    except Exception as error:

        st.error(
            f"Forecast processing error: {error}"
        )

else:

    st.warning(
        "Demand forecast file not found. "
        "Please run the existing demand forecasting process first."
    )


# =====================================================
# PHARMAPULSE AI CHATBOT
# =====================================================

st.divider()
st.header("🤖 PharmaPulse AI Assistant")

st.caption(
    "Ask questions about live inventory, sales, medicine "
    "availability, expiry, and PharmaPulse AI project knowledge."
)


@st.cache_resource(show_spinner=False)
def load_pharmacy_assistant():

    if not ASSISTANT_DIR.exists():
        raise FileNotFoundError(
            f"AI assistant folder not found: {ASSISTANT_DIR}"
        )

    assistant_path = str(ASSISTANT_DIR)

    if assistant_path not in sys.path:
        sys.path.insert(0, assistant_path)

    import rag_assistant

    return rag_assistant


# CHAT HISTORY

if "pharma_chat_messages" not in st.session_state:

    st.session_state.pharma_chat_messages = [
        {
            "role": "assistant",
            "content": (
                "Hello! I am PharmaPulse AI Assistant. 💊\n\n"
                "You can ask me about medicine stock, low-stock "
                "alerts, sales analytics, expiry information, "
                "and project features."
            )
        }
    ]


# CHAT HEADER AND CLEAR BUTTON

chat_col1, chat_col2 = st.columns([5, 1])

with chat_col1:
    st.caption("Powered by Qwen2.5 • Chroma RAG • Live SQL")

with chat_col2:

    if st.button(
        "🗑️ Clear Chat",
        use_container_width=True
    ):

        st.session_state.pharma_chat_messages = [
            {
                "role": "assistant",
                "content": "Chat cleared! How can I help you?"
            }
        ]

        try:
            assistant_module = load_pharmacy_assistant()
            assistant_module.conversation_history.clear()
            assistant_module.last_medicine_id = None

        except Exception:
            pass

        st.rerun()


# DISPLAY CHAT HISTORY

for chat_message in st.session_state.pharma_chat_messages:

    with st.chat_message(chat_message["role"]):
        st.markdown(chat_message["content"])


# USER INPUT

user_question = st.chat_input(
    "Ask PharmaPulse AI anything..."
)

if user_question and user_question.strip():

    question = user_question.strip()

    st.session_state.pharma_chat_messages.append(
        {
            "role": "user",
            "content": question
        }
    )

    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):

        try:

            with st.spinner(
                "PharmaPulse AI is analyzing your question..."
            ):

                assistant_module = load_pharmacy_assistant()

                answer = assistant_module.ask_pharmacy_assistant(
                    question
                )

            st.markdown(answer)

            st.session_state.pharma_chat_messages.append(
                {
                    "role": "assistant",
                    "content": str(answer)
                }
            )

        except Exception as chatbot_error:

            error_message = (
                f"Chatbot could not process your question: "
                f"{chatbot_error}"
            )

            st.error(error_message)

            st.session_state.pharma_chat_messages.append(
                {
                    "role": "assistant",
                    "content": error_message
                }
            )


# =====================================================
# FOOTER
# =====================================================

st.divider()

st.caption(
    "PharmaPulse AI | Smart Pharmacy Management System"
)

st.caption(
    "SQL Server • Streamlit • Inventory Intelligence "
    "• Sales Analytics • AI Demand Forecasting"
)
