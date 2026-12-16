
import streamlit as st
import pandas as pd
import pyodbc
import plotly.express as px
import math
from pathlib import Path


# =====================================================
# PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="What-If Inventory | PharmaPulse AI",
    page_icon="📊",
    layout="wide"
)

st.title("What-If Inventory Analysis")
st.caption(
    "Simulate inventory and demand changes to understand "
    "their impact on pharmacy replenishment."
)

BASE_DIR = Path(__file__).resolve().parents[1]

FORECAST_PATH = (
    BASE_DIR / "local_7_day_demand_forecast.csv"
)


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


INVENTORY_QUERY = """
SELECT
    m.medicine_id,
    m.medicine_name,
    m.reorder_level,
    COALESCE(SUM(b.quantity), 0) AS available_stock
FROM medicines m
LEFT JOIN medicine_batches b
    ON m.medicine_id = b.medicine_id
    AND CAST(b.expiry_date AS DATE) >= CAST(GETDATE() AS DATE)
GROUP BY
    m.medicine_id,
    m.medicine_name,
    m.reorder_level
ORDER BY m.medicine_name;
"""


# =====================================================
# LOAD INVENTORY
# =====================================================

@st.cache_data(ttl=30)
def load_inventory():

    conn = get_connection()

    try:
        inventory = pd.read_sql_query(
            INVENTORY_QUERY,
            conn
        )
    finally:
        conn.close()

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

    return inventory


# =====================================================
# LOAD FORECAST
# =====================================================

def load_forecast():

    if not FORECAST_PATH.exists():
        raise FileNotFoundError(
            "local_7_day_demand_forecast.csv not found."
        )

    forecast = pd.read_csv(FORECAST_PATH)

    required_columns = {
        "date",
        "medicine_id",
        "predicted_demand"
    }

    if not required_columns.issubset(forecast.columns):
        raise ValueError(
            "Forecast CSV does not contain the required columns."
        )

    forecast["medicine_id"] = (
        forecast["medicine_id"].astype(str).str.strip()
    )

    forecast["predicted_demand"] = pd.to_numeric(
        forecast["predicted_demand"],
        errors="coerce"
    )

    forecast["date"] = pd.to_datetime(
        forecast["date"],
        errors="coerce"
    )

    if (
        forecast["predicted_demand"].isna().any()
        or forecast["date"].isna().any()
    ):
        raise ValueError(
            "Forecast CSV contains invalid dates or demand values."
        )

    if (forecast["predicted_demand"] < 0).any():
        raise ValueError(
            "Forecast contains negative demand values."
        )

    if forecast.empty:
        raise ValueError("Forecast CSV is empty.")
        # Validate 7-day forecast completeness

    if forecast.duplicated(
        subset=["medicine_id", "date"]
    ).any():
        raise ValueError(
            "Forecast contains duplicate medicine-date records."
        )

    unique_dates = forecast["date"].dt.normalize().nunique()

    if unique_dates != 7:
        raise ValueError(
            f"Expected 7 forecast dates, found {unique_dates}."
        )

    records_per_medicine = (
        forecast.groupby("medicine_id")["date"]
        .nunique()
    )

    if (records_per_medicine != 7).any():
        raise ValueError(
            "Every medicine must have exactly 7 forecast dates."
        )

    forecast_summary = (
        forecast.groupby("medicine_id", as_index=False)
        .agg(
            predicted_7_day_demand=(
                "predicted_demand",
                "sum"
            ),
            forecast_start=("date", "min"),
            forecast_end=("date", "max")
        )
    )

    return forecast_summary


# =====================================================
# REORDER CALCULATION
# =====================================================

def calculate_replenishment(
    stock,
    reorder_level,
    demand,
    safety_percentage
):

    safety_stock = math.ceil(
        demand * safety_percentage / 100
    )

    required_stock = math.ceil(
        demand + safety_stock
    )

    reorder_quantity = max(
        required_stock - stock,
        0
    )

    if stock == 0:
        priority = "URGENT"

    elif reorder_quantity > 0:
        priority = "HIGH"

    elif stock <= reorder_level:
        priority = "MEDIUM"

    else:
        priority = "NORMAL"

    return {
        "Stock": round(stock, 2),
        "7-Day Demand": round(demand, 2),
        "Safety Stock": safety_stock,
        "Required Stock": required_stock,
        "Suggested Order": reorder_quantity,
        "Priority": priority
    }


# =====================================================
# LOAD DATA
# =====================================================

try:

    inventory = load_inventory()
    forecast = load_forecast()

except Exception as error:

    st.error("Unable to load inventory or forecast data.")
    st.exception(error)
    st.stop()


# =====================================================
# MERGE INVENTORY AND FORECAST
# =====================================================

data = inventory.merge(
    forecast,
    on="medicine_id",
    how="left"
)

if data["predicted_7_day_demand"].isna().any():

    missing_medicines = data.loc[
        data["predicted_7_day_demand"].isna(),
        "medicine_name"
    ].tolist()

    st.error(
        "Forecast missing for: "
        + ", ".join(missing_medicines)
    )

    st.stop()


data["predicted_7_day_demand"] = pd.to_numeric(
    data["predicted_7_day_demand"],
    errors="coerce"
)

if (
    data["predicted_7_day_demand"].isna().any()
    or (data["predicted_7_day_demand"] < 0).any()
):
    st.error("Invalid demand values detected.")
    st.stop()


# =====================================================
# FORECAST INFORMATION
# =====================================================

st.info(
    "Demo limitation: The demand forecast is based on "
    "synthetic historical sales data. Results are "
    "illustrative and have not been validated against "
    "real-world pharmacy demand."
)

st.caption(
    f"Forecast period: "
    f"{forecast['forecast_start'].min().date()} to "
    f"{forecast['forecast_end'].max().date()}"
)


# =====================================================
# MEDICINE SELECTION
# =====================================================

st.divider()

st.subheader("1. Select Medicine")

medicine_options = data["medicine_name"].tolist()

selected_medicine = st.selectbox(
    "Choose a medicine",
    medicine_options
)

medicine = data.loc[
    data["medicine_name"] == selected_medicine
].iloc[0]

current_stock = float(medicine["available_stock"])

reorder_level = float(medicine["reorder_level"])

forecast_demand = float(
    medicine["predicted_7_day_demand"]
)


# =====================================================
# CURRENT INVENTORY DETAILS
# =====================================================

st.subheader("2. Current Inventory Status")

col1, col2, col3 = st.columns(3)

col1.metric(
    "Available Stock",
    f"{current_stock:,.0f} units"
)

col2.metric(
    "Reorder Level",
    f"{reorder_level:,.0f} units"
)

col3.metric(
    "Predicted 7-Day Demand",
    f"{forecast_demand:,.2f} units"
)


# =====================================================
# WHAT-IF CONTROLS
# =====================================================

st.divider()

st.subheader("3. Configure What-If Scenario")

st.caption(
    "Change hypothetical values below. "
    "These changes will not update your SQL database."
)

col1, col2 = st.columns(2)

with col1:

    hypothetical_stock = st.number_input(
        "Hypothetical Available Stock",
        min_value=0,
        max_value=1000000,
        value=int(round(current_stock)),
        step=5
    )

    demand_change = st.slider(
        "Demand Change (%)",
        min_value=-50,
        max_value=100,
        value=0,
        step=5
    )

with col2:

    safety_percentage = st.slider(
        "Safety Stock (%)",
        min_value=0,
        max_value=100,
        value=20,
        step=5
    )

    st.metric(
        "Current Reorder Level",
        f"{reorder_level:,.0f} units"
    )


# =====================================================
# SCENARIO CALCULATION
# =====================================================

scenario_demand = max(
    forecast_demand * (1 + demand_change / 100),
    0
)


# Current scenario uses existing stock and default 20% safety.
baseline = calculate_replenishment(
    stock=current_stock,
    reorder_level=reorder_level,
    demand=forecast_demand,
    safety_percentage=20
)


# What-if scenario uses hypothetical stock and selected settings.
scenario = calculate_replenishment(
    stock=hypothetical_stock,
    reorder_level=reorder_level,
    demand=scenario_demand,
    safety_percentage=safety_percentage
)


# =====================================================
# BEFORE VS AFTER COMPARISON
# =====================================================

st.divider()

st.subheader("4. Before vs After Scenario")

comparison = pd.DataFrame(
    [
        {
            "Metric": "Available Stock",
            "Current Situation": baseline["Stock"],
            "What-If Scenario": scenario["Stock"]
        },
        {
            "Metric": "7-Day Demand",
            "Current Situation": baseline["7-Day Demand"],
            "What-If Scenario": scenario["7-Day Demand"]
        },
        {
            "Metric": "Safety Stock",
            "Current Situation": baseline["Safety Stock"],
            "What-If Scenario": scenario["Safety Stock"]
        },
        {
            "Metric": "Required Stock",
            "Current Situation": baseline["Required Stock"],
            "What-If Scenario": scenario["Required Stock"]
        },
        {
            "Metric": "Suggested Order",
            "Current Situation": baseline["Suggested Order"],
            "What-If Scenario": scenario["Suggested Order"]
        }
    ]
)

st.dataframe(
    comparison,
    use_container_width=True,
    hide_index=True
)


# =====================================================
# REORDER IMPACT
# =====================================================

col1, col2, col3 = st.columns(3)

col1.metric(
    "Current Suggested Order",
    f"{baseline['Suggested Order']} units"
)

col2.metric(
    "Scenario Suggested Order",
    f"{scenario['Suggested Order']} units",
    delta=(
        scenario["Suggested Order"]
        - baseline["Suggested Order"]
    )
)

col3.metric(
    "Scenario Priority",
    scenario["Priority"]
)


# =====================================================
# VISUAL COMPARISON
# =====================================================

st.subheader("5. Replenishment Comparison")

chart_data = pd.DataFrame(
    {
        "Scenario": [
            "Current Situation",
            "What-If Scenario"
        ],
        "Suggested Order": [
            baseline["Suggested Order"],
            scenario["Suggested Order"]
        ]
    }
)

fig = px.bar(
    chart_data,
    x="Scenario",
    y="Suggested Order",
    color="Scenario",
    text="Suggested Order",
    title="Suggested Reorder Quantity Comparison"
)

fig.update_layout(
    showlegend=False,
    yaxis_title="Units to Reorder",
    xaxis_title=""
)

st.plotly_chart(
    fig,
    use_container_width=True
)


# =====================================================
# SCENARIO INTERPRETATION
# =====================================================

st.divider()

st.subheader("6. Scenario Insights")

if scenario["Suggested Order"] > baseline["Suggested Order"]:

    st.warning(
        "The hypothetical scenario increases the "
        "suggested reorder quantity."
    )

elif scenario["Suggested Order"] < baseline["Suggested Order"]:

    st.success(
        "The hypothetical scenario reduces the "
        "suggested reorder quantity."
    )

else:

    st.info(
        "The hypothetical scenario does not change "
        "the suggested reorder quantity."
    )


if scenario["Priority"] == "URGENT":

    st.error(
        "Urgent: No available stock. Immediate "
        "replenishment should be evaluated."
    )

elif scenario["Priority"] == "HIGH":

    st.warning(
        "High priority: Additional stock is required "
        "to cover forecast demand and safety stock."
    )

elif scenario["Priority"] == "MEDIUM":

    st.info(
        "Medium priority: Stock is at or below "
        "the defined reorder level."
    )

else:

    st.success(
        "Normal: Current hypothetical stock covers "
        "the calculated stock requirement."
    )


# =====================================================
# FOOTER
# =====================================================

st.divider()

st.caption(
    "PharmaPulse AI | What-If Inventory Analysis"
)

st.caption(
    "Simulation only • No database changes are performed"
)
