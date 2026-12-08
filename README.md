# 💊 PharmaPulse AI
### AI-Powered Smart Pharmacy & Inventory Intelligence Platform

PharmaPulse AI is an intelligent pharmacy management and inventory analytics platform that combines **Python, SQL Server, Machine Learning, and Streamlit** to support smarter inventory decisions, medicine demand forecasting, expiry monitoring, and data-driven pharmacy operations.

The platform integrates database management, predictive analytics, and interactive visualizations into a unified dashboard.

---

## 📊 Project Dashboard

### Dashboard Overview
![PharmaPulse AI Dashboard Part 1](screenshot/Dashboard_ss%201.jpeg)

### AI Forecasting & Inventory Intelligence
![PharmaPulse AI Dashboard Part 2](screenshot/Dashboard_ss%202.jpeg)

---

## 🚀 Key Features

- **Smart Database Management:** Structured pharmacy database using SQL Server.
- **Batch-wise Inventory Tracking:** Monitor medicine stock and batch details.
- **Expiry Risk Monitoring:** Identify expired, critical, and near-expiry medicine batches.
- **Low Stock Alerts:** Detect medicines requiring replenishment.
- **Sales Analytics:** Analyze medicine-wise sales, revenue, and estimated gross profit.
- **AI Demand Forecasting:** XGBoost-based 7-day medicine demand prediction.
- **Smart Stock Replenishment:** Generate suggested reorder quantities using forecasted demand and safety stock.
- **Inventory Intelligence:** Classify inventory based on stock levels and available sales history.
- **Interactive Dashboard:** Visual analytics using Streamlit and Plotly.
- **Downloadable Reports:** Export inventory, forecasting, and analytics reports.

---

## 🛠️ Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Database | Microsoft SQL Server |
| Database Management | SQL Server Management Studio 22 |
| Data Processing | Pandas, NumPy |
| Machine Learning | XGBoost, Scikit-learn |
| Dashboard | Streamlit |
| Data Visualization | Plotly |
| Database Connectivity | PyODBC |

---

## 🧠 Project Modules

1. Pharmacy Database Management
2. Medicine and Supplier Management
3. Batch-wise Inventory Management
4. Medicine Expiry Monitoring
5. Sales and Purchase Analytics
6. XGBoost Demand Forecasting
7. Smart Stock Replenishment
8. Inventory Intelligence
9. Interactive Streamlit Dashboard
10. Automated Report Refresh

---

## 🏗️ System Architecture

**Data Layer:** SQL Server stores medicine, supplier, batch, sales, and purchase information.

**Processing Layer:** Python and Pandas retrieve and process pharmacy data.

**Machine Learning Layer:** XGBoost generates 7-day medicine demand forecasts.

**Intelligence Layer:** Replenishment recommendations and inventory classifications are generated.

**Presentation Layer:** Streamlit and Plotly display interactive dashboard insights.

---

## ⚙️ Installation & Execution

### 1. Clone the Repository

```bash
git clone https://github.com/praptisonkusre-hub/PharmaPulse-AI.git
cd PharmaPulse-AI
```

### 2. Install Dependencies

```bash
py -m pip install pandas numpy scikit-learn xgboost streamlit plotly pyodbc
```

### 3. Configure SQL Server

- - Install Microsoft SQL Server Express and ODBC Driver 18.
- Create and configure the `PharmaPulse_AI` database using SSMS.
- Execute `database/01_create_tables.sql` to create the seven required tables.
- Insert the required sample pharmacy records and demo transaction data.
- Configure the SQL Server connection string in the Python scripts according to your local setup.

### 4. Run the Demand Forecast

```bash
py demand_forecast.py
```

### 5. Generate Inventory Reports

```bash
py smart_replenishment.py
py inventory_intelligence.py
```

### 6. Launch the Dashboard

```bash
py -m streamlit run app.py
```

Open the local Streamlit URL displayed in the terminal.

---

## 📌 Important Data & Model Disclaimer

- The current XGBoost demand forecasting model is trained using synthetic historical sales data for demonstration.
- The connected SQL Server database contains limited actual demo transactions.
- Current sales history is insufficient for reliable real-world medicine movement classification or model validation.
- Replenishment recommendations are demonstration outputs and require validation using sufficient real pharmacy sales data.

---

## 🔮 Future Scope

- Integration with larger real-world pharmacy datasets.
- Model retraining and validation using historical pharmacy sales.
- Advanced medicine demand prediction.
- Enhanced supplier and purchase optimization.
- Role-based pharmacy user management.
- Cloud deployment and API integration.

---

## 📍 Project Status

**Core Development and Initial Testing Completed**

Further model validation and testing with real pharmacy sales data are required.

---

## 👩‍💻 Developer

**Prapti Sonkusre**

GitHub: [@praptisonkusre-hub](https://github.com/praptisonkusre-hub)

Project: [PharmaPulse AI](https://github.com/praptisonkusre-hub/PharmaPulse-AI)