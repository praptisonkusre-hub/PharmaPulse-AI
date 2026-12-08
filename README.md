
# PharmaPulse AI
### AI-Powered Smart Pharmacy & Inventory Intelligence Platform

PharmaPulse AI is a smart pharmacy management and analytics
project that combines SQL Server, Python, Machine Learning,
and Streamlit to support inventory monitoring and
data-driven pharmacy operations.

## Key Features

- Pharmacy medicine and supplier database management
- Batch-wise inventory and expiry tracking
- Low-stock alerts
- Sales and purchase analytics
- XGBoost-based 7-day medicine demand forecasting
- Smart stock replenishment recommendations
- Inventory intelligence and stock classification
- Interactive Streamlit dashboard
- Downloadable inventory and analytics reports

## Technology Stack

- Python
- SQL Server
- SQL Server Management Studio
- Pandas and NumPy
- XGBoost
- Scikit-learn
- Streamlit
- Plotly
- PyODBC

## Project Modules

1. Database Management
2. Inventory Management
3. Sales and Purchase Analytics
4. Medicine Expiry Monitoring
5. Demand Forecasting
6. Smart Replenishment
7. Inventory Intelligence
8. Interactive Dashboard

## Important Data Note

The current demand forecasting model uses synthetic
historical sales data for demonstration.

The connected SQL Server database contains limited
actual demo transactions. More real sales history is
required before reliable real-world demand predictions
or medicine movement classifications can be claimed.

## How to Run

1. Install the required Python packages.
2. Configure the SQL Server connection.
3. Run the required database setup scripts.
4. Generate the inventory and forecasting reports.
5. Launch the dashboard:

```bash
py -m streamlit run app.py
```

## Project Status

Core development and initial testing completed.
Further validation with real pharmacy sales data is required.
