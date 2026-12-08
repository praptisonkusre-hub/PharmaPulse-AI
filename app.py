
import streamlit as st
import pyodbc
import pandas as pd
import plotly.express as px
import os

# ---------------------------------
# PAGE CONFIGURATION
# ---------------------------------

st.set_page_config(
    page_title="PharmaPulse AI",
    page_icon="💊",
    layout="wide"
)

st.title("💊 PharmaPulse AI")
st.subheader("Smart Pharmacy & Inventory Intelligence Platform")

st.caption("Live SQL Server Database Integration | AI Demand Forecasting")

# ---------------------------------
# DATABASE CONNECTION
# ---------------------------------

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


# ---------------------------------
# FETCH DATABASE DATA
# ---------------------------------

try:

    connection = get_connection()

    # INVENTORY QUERY

    inventory_query = """
    SELECT
        m.medicine_id,
        m.medicine_name,
        m.category,
        m.reorder_level,

        COALESCE(SUM(
            CASE
                WHEN b.expiry_date >= CAST(GETDATE() AS DATE)
                THEN b.quantity
                ELSE 0
            END
        ), 0) AS available_stock

    FROM medicines m

    LEFT JOIN medicine_batches b
        ON m.medicine_id = b.medicine_id

    GROUP BY
        m.medicine_id,
        m.medicine_name,
        m.category,
        m.reorder_level

    ORDER BY m.medicine_name;
    """

    # SALES QUERY

    sales_query = """
    SELECT
        SUM(si.quantity_sold * si.unit_price)
            AS total_revenue,

        SUM(si.quantity_sold)
            AS total_units_sold,

        SUM(
            si.quantity_sold *
            (si.unit_price - b.purchase_price)
        ) AS estimated_gross_profit

    FROM sale_items si

    INNER JOIN medicine_batches b
        ON si.batch_id = b.batch_id;
    """

    # EXPIRY QUERY

    expiry_query = """
    SELECT
        m.medicine_name,
        b.batch_number,
        b.quantity,
        b.expiry_date,

        DATEDIFF(
            DAY,
            CAST(GETDATE() AS DATE),
            b.expiry_date
        ) AS days_to_expiry

    FROM medicines m

    INNER JOIN medicine_batches b
        ON m.medicine_id = b.medicine_id

    ORDER BY b.expiry_date;
    """

    # LOAD DATA

    inventory = pd.read_sql_query(
        inventory_query, connection
    )

    sales = pd.read_sql_query(
        sales_query, connection
    )

    expiry = pd.read_sql_query(
        expiry_query, connection
    )

    connection.close()

    # ---------------------------------
    # DATA PROCESSING
    # ---------------------------------

    revenue = sales['total_revenue'].iloc[0]
    units = sales['total_units_sold'].iloc[0]
    profit = sales['estimated_gross_profit'].iloc[0]

    revenue = revenue if pd.notna(revenue) else 0
    units = units if pd.notna(units) else 0
    profit = profit if pd.notna(profit) else 0

    low_stock = inventory[
        inventory['available_stock']
        <= inventory['reorder_level']
    ]

    # EXPIRY CLASSIFICATION

    expiry['expiry_status'] = expiry[
        'days_to_expiry'
    ].apply(
        lambda x: 'EXPIRED' if x < 0
        else 'CRITICAL' if x <= 30
        else 'WARNING' if x <= 90
        else 'SAFE'
    )

    # ---------------------------------
    # DASHBOARD METRICS
    # ---------------------------------

    st.divider()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Medicines",
        len(inventory)
    )

    col2.metric(
        "Low Stock Alerts",
        len(low_stock)
    )

    col3.metric(
        "Total Revenue",
        f"₹{revenue:,.2f}"
    )

    col4.metric(
        "Estimated Gross Profit",
        f"₹{profit:,.2f}"
    )

    st.divider()

    # ---------------------------------
    # INVENTORY SECTION
    # ---------------------------------

    st.header("📦 Live Medicine Inventory")

    st.dataframe(
        inventory,
        use_container_width=True
    )

    # ---------------------------------
    # LOW STOCK ALERTS
    # ---------------------------------

    st.header("⚠️ Low Stock Alerts")

    if low_stock.empty:

        st.success(
            "All medicines have sufficient stock!"
        )

    else:

        st.warning(
            "Some medicines need restocking!"
        )

        st.dataframe(
            low_stock,
            use_container_width=True
        )

    # ---------------------------------
    # STOCK CHART
    # ---------------------------------

    st.header("📊 Medicine Stock Analysis")

    fig = px.bar(
        inventory,
        x="medicine_name",
        y="available_stock",
        color="category",
        title="Available Stock by Medicine",
        labels={
            "medicine_name": "Medicine",
            "available_stock": "Available Stock"
        }
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    # ---------------------------------
    # SALES ANALYTICS
    # ---------------------------------

    st.header("💰 Sales Analytics")

    col1, col2 = st.columns(2)

    col1.metric(
        "Total Units Sold",
        int(units)
    )

    col2.metric(
        "Estimated Gross Profit",
        f"₹{profit:,.2f}"
    )

    # ---------------------------------
    # EXPIRY MONITORING
    # ---------------------------------

    st.header("⏳ Medicine Expiry Monitoring")

    if expiry.empty:

        st.info("No medicine batches found.")

    else:

        expiry_risk = expiry[
            expiry['expiry_status'].isin(
                ['EXPIRED', 'CRITICAL', 'WARNING']
            )
        ]

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Expired Batches",
            len(expiry[expiry['expiry_status'] == 'EXPIRED'])
        )

        col2.metric(
            "Critical Batches",
            len(expiry[expiry['expiry_status'] == 'CRITICAL'])
        )

        col3.metric(
            "Warning Batches",
            len(expiry[expiry['expiry_status'] == 'WARNING'])
        )

        st.subheader("Batch-wise Expiry Report")

        st.dataframe(
            expiry,
            use_container_width=True
        )

        if not expiry_risk.empty:

            st.warning(
                "Expiry risk detected! Review the affected batches."
            )

            st.subheader("Medicines Requiring Attention")

            st.dataframe(
                expiry_risk,
                use_container_width=True
            )

        else:

            st.success(
                "No expiry risk detected!"
            )

    # ---------------------------------
    # AI DEMAND FORECASTING
    # ---------------------------------

    st.divider()

    st.header("🤖 AI-Based Medicine Demand Forecasting")

    forecast_path = "local_7_day_demand_forecast.csv"

    if os.path.exists(forecast_path):

        forecast = pd.read_csv(forecast_path)

        forecast['date'] = pd.to_datetime(
            forecast['date']
        )

        forecast['predicted_demand'] = pd.to_numeric(
            forecast['predicted_demand'],
            errors='coerce'
        )

        forecast = forecast.dropna(
            subset=['medicine_id', 'date', 'predicted_demand']
        )

        if not forecast.empty:

            # MERGE MEDICINE NAMES

            medicine_lookup = inventory[
                ['medicine_id', 'medicine_name']
            ].drop_duplicates()

            forecast = forecast.merge(
                medicine_lookup,
                on='medicine_id',
                how='left'
            )

            forecast['medicine_name'] = forecast[
                'medicine_name'
            ].fillna(forecast['medicine_id'])

            # FORECAST METRICS

            total_demand = forecast[
                'predicted_demand'
            ].sum()

            medicine_count = forecast[
                'medicine_id'
            ].nunique()

            date_count = forecast[
                'date'
            ].nunique()

            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Total Predicted Demand",
                f"{total_demand:,.0f} units"
            )

            col2.metric(
                "Medicines Forecasted",
                medicine_count
            )

            col3.metric(
                "Forecast Duration",
                f"{date_count} Days"
            )

            st.caption(
                "Forecast generated using the trained XGBoost model. "
                "Current forecast is based on synthetic historical demo data."
            )

            # MEDICINE FILTER

            st.subheader("📈 Medicine-wise Demand Prediction")

            medicine_options = sorted(
                forecast['medicine_name'].unique().tolist()
            )

            selected_medicine = st.selectbox(
                "Select Medicine",
                medicine_options
            )

            filtered_forecast = forecast[
                forecast['medicine_name'] == selected_medicine
            ].sort_values('date')

            # FORECAST CHART

            forecast_fig = px.line(
                filtered_forecast,
                x='date',
                y='predicted_demand',
                markers=True,
                title=f"7-Day Demand Forecast - {selected_medicine}",
                labels={
                    'date': 'Forecast Date',
                    'predicted_demand': 'Predicted Demand (Units)'
                }
            )

            forecast_fig.update_layout(
                xaxis_title="Date",
                yaxis_title="Predicted Units"
            )

            st.plotly_chart(
                forecast_fig,
                use_container_width=True
            )

            # FORECAST TABLE

            st.subheader("📋 Detailed Demand Forecast")

            st.dataframe(
                filtered_forecast[
                    ['date', 'medicine_id', 'medicine_name',
                     'predicted_demand']
                ],
                use_container_width=True
            )

            # DOWNLOAD REPORT

            csv_data = forecast.to_csv(
                index=False
            ).encode('utf-8')

            st.download_button(
                label="⬇️ Download Complete Forecast Report",
                data=csv_data,
                file_name="PharmaPulse_AI_Demand_Forecast.csv",
                mime="text/csv"
            )

        else:

            st.warning(
                "Forecast file is empty or contains invalid data."
            )

    else:

        st.warning(
            "Demand forecast file not found. "
            "Please run demand_forecast.py first."
        )

    # ---------------------------------
    # FOOTER
    # ---------------------------------

    st.divider()

    st.caption(
        "PharmaPulse AI | Smart Pharmacy Intelligence | "
        "Powered by Python, SQL Server, XGBoost & Streamlit"
    )

except Exception as e:

    st.error(
        f"Database Connection or Query Error: {e}"
    )

    st.info(
        "Please verify SQL Server connection "
        "and database table structure."
    )

# ==========================================
# SMART REPLENISHMENT SECTION
# ==========================================

st.header("Smart Stock Replenishment")

st.caption(
    "Recommendations use live SQL inventory "
    "and the current demo forecast based on synthetic data."
)

import os

replenishment_file = "smart_replenishment_report.csv"

if os.path.exists(replenishment_file):

    replenishment_df = pd.read_csv(replenishment_file)

    total_medicines = len(replenishment_df)

    reorder_df = replenishment_df[
        replenishment_df["suggested_reorder_quantity"] > 0
    ]

    total_reorder = int(
        replenishment_df["suggested_reorder_quantity"].sum()
    )

    col1, col2, col3 = st.columns(3)

    col1.metric("Total Medicines", total_medicines)
    col2.metric("Medicines to Reorder", len(reorder_df))
    col3.metric("Total Suggested Reorder", total_reorder)

    st.subheader("Replenishment Recommendations")

    priority_filter = st.selectbox(
        "Filter by Priority",
        ["ALL", "URGENT", "HIGH", "MEDIUM", "NORMAL"]
    )

    if priority_filter != "ALL":
        display_df = replenishment_df[
            replenishment_df["priority"] == priority_filter
        ]
    else:
        display_df = replenishment_df

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True
    )

    st.subheader("Medicines Requiring Reorder")

    st.dataframe(
        reorder_df,
        use_container_width=True,
        hide_index=True
    )

    csv_data = replenishment_df.to_csv(index=False).encode("utf-8")

    st.download_button(
        label="Download Replenishment Report",
        data=csv_data,
        file_name="smart_replenishment_report.csv",
        mime="text/csv"
    )

else:
    st.warning(
        "Replenishment report not found. "
        "Please run smart_replenishment.py first."
    )

# ==========================================
# INVENTORY INTELLIGENCE
# ==========================================

import os

st.header("Inventory Intelligence")

st.caption(
    "Live SQL inventory analysis: stock levels and "
    "medicine movement classification."
)

intelligence_file = "inventory_intelligence_report.csv"

if os.path.exists(intelligence_file):

    intelligence_df = pd.read_csv(intelligence_file)

    # SUMMARY METRICS
    fast_count = (
        intelligence_df["movement_status"] == "FAST MOVING"
    ).sum()

    slow_count = (
        intelligence_df["movement_status"] == "SLOW MOVING"
    ).sum()

    insufficient_count = (
        intelligence_df["movement_status"] == "INSUFFICIENT DATA"
    ).sum()

    overstock_count = (
        intelligence_df["stock_status"] == "OVERSTOCKED"
    ).sum()

    low_stock_count = (
        intelligence_df["stock_status"] == "LOW STOCK"
    ).sum()

    out_stock_count = (
        intelligence_df["stock_status"] == "OUT OF STOCK"
    ).sum()

    col1, col2, col3 = st.columns(3)

    col1.metric("Fast Moving", int(fast_count))
    col2.metric("Slow Moving", int(slow_count))
    col3.metric("Insufficient Sales Data", int(insufficient_count))

    col4, col5, col6 = st.columns(3)

    col4.metric("Overstocked", int(overstock_count))
    col5.metric("Low Stock", int(low_stock_count))
    col6.metric("Out of Stock", int(out_stock_count))

    # DATA LIMITATION
    if insufficient_count > 0:
        st.info(
            "Movement analysis needs more actual sales history. "
            "Medicines with fewer than 14 distinct sales days "
            "are marked INSUFFICIENT DATA."
        )

    # FILTERS
    st.subheader("Filter Inventory Intelligence")

    movement_options = ["ALL"] + sorted(
        intelligence_df["movement_status"].dropna().unique().tolist()
    )

    stock_options = ["ALL"] + sorted(
        intelligence_df["stock_status"].dropna().unique().tolist()
    )

    filter_col1, filter_col2 = st.columns(2)

    with filter_col1:
        movement_filter = st.selectbox(
            "Movement Status",
            movement_options,
            key="intelligence_movement_filter"
        )

    with filter_col2:
        stock_filter = st.selectbox(
            "Stock Status",
            stock_options,
            key="intelligence_stock_filter"
        )

    display_df = intelligence_df.copy()

    if movement_filter != "ALL":
        display_df = display_df[
            display_df["movement_status"] == movement_filter
        ]

    if stock_filter != "ALL":
        display_df = display_df[
            display_df["stock_status"] == stock_filter
        ]

    st.subheader("Inventory Intelligence Report")

    st.dataframe(
        display_df,
        use_container_width=True,
        hide_index=True
    )

    # DOWNLOAD REPORT
    csv_report = intelligence_df.to_csv(
        index=False
    ).encode("utf-8")

    st.download_button(
        label="Download Inventory Intelligence Report",
        data=csv_report,
        file_name="inventory_intelligence_report.csv",
        mime="text/csv",
        key="download_inventory_intelligence"
    )

else:
    st.warning(
        "Inventory Intelligence report not found. "
        "Run inventory_intelligence.py first."
    )

# ==========================================
# STEP 37 - SMART PHARMACY INSIGHTS
# ==========================================

st.header("Smart Pharmacy Insights")

st.caption(
    "Actionable recommendations using inventory "
    "intelligence and demand forecasting reports."
)

replenishment_path = "smart_replenishment_report.csv"
intelligence_path = "inventory_intelligence_report.csv"

if (
    os.path.exists(replenishment_path)
    and os.path.exists(intelligence_path)
):

    replenishment_data = pd.read_csv(replenishment_path)
    intelligence_data = pd.read_csv(intelligence_path)

    insights_df = replenishment_data.merge(
        intelligence_data[
            ["medicine_id", "movement_status", "stock_status"]
        ],
        on="medicine_id",
        how="left"
    )

    st.subheader("Recommended Actions")

    # REORDER INSIGHTS
    urgent_items = insights_df[
        insights_df["priority"] == "URGENT"
    ]

    high_items = insights_df[
        insights_df["priority"] == "HIGH"
    ]

    overstock_items = insights_df[
        insights_df["stock_status"] == "OVERSTOCKED"
    ]

    low_stock_items = insights_df[
        insights_df["stock_status"] == "LOW STOCK"
    ]

    if len(urgent_items) > 0:
        for _, item in urgent_items.iterrows():
            st.error(
                f"URGENT: {item['medicine_name']} "
                "is out of stock. Immediate review required."
            )

    if len(high_items) > 0:
        for _, item in high_items.iterrows():
            st.warning(
                f"HIGH PRIORITY: {item['medicine_name']} "
                f"has a suggested reorder quantity of "
                f"{int(item['suggested_reorder_quantity'])}."
            )

    if len(overstock_items) > 0:
        for _, item in overstock_items.iterrows():
            st.info(
                f"OVERSTOCK: {item['medicine_name']} "
                "has stock significantly above its reorder level. "
                "Review future purchasing."
            )

    if len(low_stock_items) > 0:
        for _, item in low_stock_items.iterrows():
            st.warning(
                f"LOW STOCK: {item['medicine_name']} "
                "needs inventory monitoring."
            )

    insufficient_items = insights_df[
        insights_df["movement_status"] == "INSUFFICIENT DATA"
    ]

    if len(insufficient_items) > 0:
        st.info(
            f"{len(insufficient_items)} medicines need more "
            "actual sales history for reliable movement analysis."
        )

    st.subheader("Combined Pharmacy Insights")

    st.dataframe(
        insights_df,
        use_container_width=True,
        hide_index=True
    )

else:
    st.warning(
        "Required reports are missing. "
        "Run smart_replenishment.py and "
        "inventory_intelligence.py first."
    )

# ==========================================
# STEP 38 - ONE CLICK REPORT REFRESH
# ==========================================

import subprocess
import sys

st.header("Dashboard Data Management")

st.caption(
    "Refresh inventory intelligence and smart "
    "replenishment reports directly from the dashboard."
)

if st.button("Refresh Inventory & Analytics Reports"):

    with st.spinner("Refreshing pharmacy reports..."):

        scripts = [
            "smart_replenishment.py",
            "inventory_intelligence.py"
        ]

        refresh_success = True

        for script in scripts:

            result = subprocess.run(
                [sys.executable, script],
                capture_output=True,
                text=True,
                cwd=os.path.dirname(os.path.abspath(__file__))
            )

            if result.returncode != 0:
                refresh_success = False
                st.error(f"Error while running {script}")
                st.code(result.stderr)
                break

        if refresh_success:
            st.success("All reports refreshed successfully!")
            st.rerun()
