# ðŸ’Š PharmaPulse AI

### AI-Powered Smart Pharmacy & Inventory Intelligence Platform

PharmaPulse AI is a smart pharmacy management and inventory intelligence platform built using Python, Microsoft SQL Server, Machine Learning, and Streamlit.

It integrates pharmacy operations with predictive analytics to support inventory monitoring, medicine demand forecasting, expiry tracking, billing, purchase management, and intelligent stock replenishment.

**Key Highlights**
- Real-time inventory and sales insights using SQL Server.
- XGBoost-based 7-day medicine demand forecasting.
- AI-powered pharmacy assistant using Ollama, LangChain, and Chroma RAG.
- Smart replenishment recommendations and What-If inventory simulation.
- Interactive Streamlit dashboard with Plotly visualizations.

**Project Type:** End-to-End Python, SQL, Machine Learning & Generative AI Project

## ðŸ“Š Project Dashboard

The following screenshots showcase the PharmaPulse AI dashboard and its key features.

### Dashboard Overview

![PharmaPulse AI Dashboard 1](screenshot/Dashboard_1.jpeg)
![PharmaPulse AI Dashboard 2](screenshot/Dashboard_2.jpeg)
![PharmaPulse AI Dashboard 3](screenshot/Dashboard_3.jpeg)
![PharmaPulse AI Dashboard 4](screenshot/Dashboard_4.jpeg)
![PharmaPulse AI Dashboard 5](screenshot/Dashboard_5.jpeg)
![PharmaPulse AI Dashboard 6](screenshot/Dashboard_6.jpeg)
![PharmaPulse AI Dashboard 7](screenshot/Dashboard_7.jpeg)

---

## ðŸš€ Key Features

- **Smart Database Management:** Structured pharmacy database using SQL Server.
- **Batch-wise Inventory Tracking:** Monitor medicine stock and batch details.
- **Expiry Risk Monitoring:** Identify expired, critical, and near-expiry medicine batches.
- **Low Stock Alerts:** Detect medicines requiring replenishment.
- **Billing & Point of Sale (POS):** Process medicine sales and automatically update inventory stock.
- **Sales Analytics:** Analyze medicine-wise sales, revenue, and estimated gross profit.
- **Purchase Management:** Maintain purchase records and supplier information.
- **AI Demand Forecasting:** XGBoost-based 7-day medicine demand prediction.
- **Smart Stock Replenishment:** Generate suggested reorder quantities using forecasted demand and safety stock.
- **Inventory Intelligence:** Classify inventory based on stock levels and available sales history.
- **AI Pharmacy Assistant:** Answer pharmacy-related questions using live database information and a RAG-based knowledge system.
- **Interactive Dashboard:** Visual analytics using Streamlit and Plotly.
- **Downloadable Reports:** Export inventory, forecasting, and analytics reports.

---

## ðŸ› ï¸ Technology Stack

| Category | Technologies |
|---|---|
| Programming Language | Python |
| Database | Microsoft SQL Server |
| Database Management | SQL Server Management Studio 22 |
| Data Processing | Pandas, NumPy |
| Machine Learning | XGBoost |
| Dashboard | Streamlit |
| Data Visualization | Plotly |
| Database Connectivity | PyODBC |
| Local LLM | Ollama |
| LLM Integration | LangChain Core, LangChain Ollama |
| RAG Framework | LangChain Chroma, ChromaDB |
| Embedding Model | nomic-embed-text |

---

## ðŸ§© Project Modules

1. Pharmacy Database Management
2. Medicine and Supplier Management
3. Batch-wise Inventory Management
4. Medicine Expiry Monitoring
5. Billing and Point of Sale (POS)
6. Sales and Purchase Analytics
7. XGBoost Demand Forecasting
8. Smart Stock Replenishment
9. Inventory Intelligence
10. RAG-Based AI Pharmacy Assistant
11. Interactive Streamlit Dashboard
12. Dashboard Data Refresh and Caching

---

## ðŸ—ï¸ System Architecture

**Data Layer:** SQL Server stores medicine, supplier, batch, sales, and purchase information.

**Processing Layer:** Python and Pandas retrieve and process pharmacy data.

**Machine Learning Layer:** XGBoost generates 7-day medicine demand forecasts.

**Intelligence Layer:** Replenishment recommendations and inventory classifications are generated.

**AI Assistant Layer:** Ollama, LangChain Core, LangChain Ollama, LangChain Chroma, and ChromaDB support retrieval-augmented pharmacy question answering.

**Presentation Layer:** Streamlit and Plotly display interactive dashboard insights.

---

## âš™ï¸ Installation & Execution

### 1. Clone the Repository

```bash
git clone https://github.com/praptisonkusre-hub/PharmaPulse-AI.git
cd PharmaPulse-AI
```

### 2. Install Dependencies

```bash
py -m pip install -r requirements.txt
```

### 3. Configure SQL Server

- Install Microsoft SQL Server Express and ODBC Driver 18.
- Create and configure the `PharmaPulse_AI` database using SSMS.
- Execute `database/01_create_tables.sql` to create the required tables.
- Insert the required sample pharmacy records and demo transaction data.
- Configure the SQL Server connection string in the Python scripts according to your local setup.

### 4. Configure the AI Assistant

- Install Ollama.
- Pull the required chat model:

```bash
ollama pull qwen2.5:1.5b
```

- Pull the embedding model:

```bash
ollama pull nomic-embed-text
```

- Ensure Ollama is running before using the AI assistant.

### 5. Run the Demand Forecast

```bash
py demand_forecast.py
```

### 6. Generate Inventory Reports

```bash
py smart_replenishment.py
py inventory_intelligence.py
```

### 7. Launch the Dashboard

```bash
py -m streamlit run app.py
```

Open the local Streamlit URL displayed in the terminal.
### 8. Run Model Evaluation

Ensure `sales_data.csv` is available in the project root.

```bash
py evaluate_demand_model.py
```

Evaluation reports, performance metrics, and visualizations will be generated in the `model_evaluation/` directory.

---

## ðŸ“Œ Important Data & Model Disclaimer

- The current XGBoost demand forecasting model is trained using synthetic historical sales data for demonstration.
- The connected SQL Server database contains limited actual demo transactions.
- Current sales history is insufficient for reliable real-world medicine movement classification or model validation.
- Replenishment recommendations are demonstration outputs and require validation using sufficient real pharmacy sales data.
- AI assistant responses involving live inventory, sales, and purchase information depend on the connected SQL Server database.

---
## Model Evaluation & Performance

The project includes a separate demand forecasting evaluation workflow to assess model performance using a chronological train-test split.

### Evaluation Methodology

- Dataset: 3,650 synthetic medicine sales records.
- Medicines: 10.
- Training records: 2,860.
- Testing records: 720.
- Training period ends: 20 October 2025.
- Testing period: 21 October 2025 â€“ 31 December 2025.
- Evaluation uses one-step-ahead predictions with actual historical observations for lag features.

### Evaluation Metrics

The following metrics are used:

- **MAE (Mean Absolute Error):** Measures average absolute prediction error.
- **RMSE (Root Mean Squared Error):** Penalizes larger prediction errors.
- **MAPE (Mean Absolute Percentage Error):** Measures average percentage error.
- **WAPE (Weighted Absolute Percentage Error):** Measures total absolute error relative to total actual demand.

### Model Comparison

The evaluation model is compared against a 7-day moving-average baseline.

| Model | MAE | RMSE | MAPE | WAPE |
|---|---:|---:|---:|---:|
| Moving Average | 3.7893 | 4.7463 | 24.3737% | 19.5618% |
| XGBoost | 3.7790 | 4.7436 | 24.1249% | 19.5089% |

XGBoost achieved slightly lower errors than the moving-average baseline on this synthetic test dataset. The improvement is marginal and requires validation on real pharmacy sales data.

### Additional Evaluation Outputs

The evaluation workflow generates:

- Actual vs Predicted visualization.
- XGBoost feature importance.
- Permutation feature importance.
- Medicine-wise evaluation metrics.
- Training vs Testing performance comparison.
- Model comparison report.

### Training vs Testing Performance

| Metric | Training | Testing |
|---|---:|---:|
| MAE | 2.9545 | 3.7790 |
| RMSE | 3.7493 | 4.7436 |
| MAPE | 19.0546% | 24.1249% |
| WAPE | 15.0474% | 19.5089% |

The higher test error indicates a generalization gap. Further validation is needed before considering the model suitable for real-world deployment.

### Run Model Evaluation

```bash
py evaluate_demand_model.py
```

Evaluation reports and visualizations are generated in the `model_evaluation/` directory.

## What-If Inventory Analysis

The project includes an interactive What-If Inventory Analysis page to explore hypothetical inventory scenarios using current stock and forecasted demand.

Features include:

- Select an individual medicine.
- Adjust hypothetical stock quantity.
- Increase or decrease forecasted demand.
- Modify safety stock percentage.
- Compare baseline and hypothetical replenishment requirements.
- Visualize suggested order quantities and replenishment priority.

The analysis is read-only and does not modify the SQL Server inventory.

The forecast used by this page is illustrative and depends on the available synthetic demand data.

## ðŸ”® Future Scope

- Integration with larger real-world pharmacy datasets.
- Model retraining and validation using historical pharmacy sales.
- Advanced medicine demand prediction.
- Enhanced supplier and purchase optimization.
- Role-based pharmacy user management.
- Cloud deployment and API integration.

---

## ðŸ“Š Project Status

**Core Development and Initial Testing Completed**

Further model validation and testing with real pharmacy sales data are required.

---

## ðŸ‘©â€ðŸ’» Developer

**Prapti Sonkusre**

GitHub: [@praptisonkusre-hub](https://github.com/praptisonkusre-hub)

Project: [PharmaPulse AI](https://github.com/praptisonkusre-hub/PharmaPulse-AI)


---

## âœ… Project Testing & Validation

The project has undergone functional and technical testing.

### Functional Testing
- Dashboard metrics and inventory monitoring.
- Billing calculations and thermal receipt generation.
- Sales revenue, units sold, and gross profit verification.
- Purchase management.
- Low-stock and medicine expiry alerts.
- AI assistant responses using live SQL data.
- Seven-day demand forecasting.
- What-If inventory simulation.

### Technical Validation
- Python compilation completed successfully.
- Dependency validation completed using `pip check`.
- Git whitespace validation completed using `git diff --check`.
- Forecast data validated for missing records and duplicate medicine-date entries.

### Limitations
- Demand forecasting currently uses synthetic historical sales data.
- Model performance requires validation using real pharmacy sales data.
- Replenishment recommendations are demonstration outputs.

**Project Status: Core Development and Initial Functional Testing Completed.**
