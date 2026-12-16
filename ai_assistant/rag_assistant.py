import os
import re
import math
import pandas as pd

from langchain_ollama import ChatOllama, OllamaEmbeddings
from langchain_chroma import Chroma

from live_inventory import (
    get_live_inventory,
    get_medicine_batches,
    get_expiring_batches,
    get_expired_batches,
    get_non_expired_batches
)

from live_sales import (
    get_live_sales_analytics,
    get_live_sales_transactions
)

from live_purchase import (
    get_live_purchase_analytics,
    get_supplier_purchase_analytics,
    get_purchase_history,
    get_supplier_purchase_history
)


# =========================================================
# CONFIGURATION
# =========================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(BASE_DIR)

CHROMA_PATH = os.path.join(BASE_DIR, "chroma_store")
FORECAST_PATH = os.path.join(PROJECT_DIR, "xgboost_demand_model.json")
DEMAND_FORECAST_PATH = os.path.join(
    PROJECT_DIR,
    "local_7_day_demand_forecast.csv"
)

COLLECTION_NAME = "pharmapulse_knowledge"

MODEL_NAME = "qwen2.5:1.5b"

MAX_HISTORY = 6

conversation_history = []

last_medicine_id = None


# =========================================================
# OLLAMA CONFIGURATION
# =========================================================

try:

    llm = ChatOllama(
        model=MODEL_NAME,
        base_url="http://localhost:11434",
        temperature=0,
        timeout=120
    )

    embeddings = OllamaEmbeddings(
        model="nomic-embed-text",
        base_url="http://localhost:11434"
    )

    vector_store = Chroma(
        collection_name=COLLECTION_NAME,
        persist_directory=CHROMA_PATH,
        embedding_function=embeddings
    )

    OLLAMA_AVAILABLE = True

except Exception as e:

    llm = None
    embeddings = None
    vector_store = None

    OLLAMA_AVAILABLE = False

    print("Ollama initialization error:", e)


# =========================================================
# PROJECT KNOWLEDGE
# =========================================================

PROJECT_KNOWLEDGE = """
PharmaPulse AI is an AI-powered smart pharmacy management
and inventory intelligence platform.

IMPLEMENTED FEATURES:

1. Live pharmacy inventory management.
2. Medicine stock monitoring.
3. Low-stock alerts.
4. Reorder-level monitoring.
5. Medicine batch tracking.
6. Expiry monitoring.
7. Sales analytics.
8. Purchase analytics.
9. Gross profit calculation.
10. Billing and Point of Sale system.
11. Automatic inventory deduction after billing.
12. Seven-day demand forecasting using XGBoost.
13. Smart replenishment suggestions.
14. Streamlit dashboard.
15. AI pharmacy assistant.
16. Intelligent question routing.
17. SQL Server database integration.
18. Chroma-based RAG knowledge retrieval.
19. Local Ollama language model integration.

IMPORTANT FORECASTING LIMITATION:

The demand forecasting model currently uses synthetic sales data.
It has not been sufficiently validated using real pharmacy sales
history. Forecasts should therefore be treated as experimental
estimates, not guaranteed future demand.

NOT CURRENTLY IMPLEMENTED:

1. Automated supplier ordering.
2. Customer prescription management.
3. Fraud detection.
4. Automated delivery tracking.

The assistant must not claim that these features are implemented.

The assistant must not invent SQL database values.
Live inventory and sales figures must come from the database
helper functions.
"""


# =========================================================
# GENERAL HELPERS
# =========================================================

def clean_number(value):

    try:

        if value is None:
            return 0

        if pd.isna(value):
            return 0

        return float(value)

    except (ValueError, TypeError):

        return 0


def display_number(value):

    number = clean_number(value)

    if number.is_integer():
        return str(int(number))

    return f"{number:.2f}"


def normalize_text(value):

    return str(value or "").strip().lower()


def normalize_records(data):

    """
    Converts DataFrame, list or dictionary into list of dictionaries.
    """

    if data is None:
        return []

    if isinstance(data, pd.DataFrame):

        return data.to_dict(orient="records")

    if isinstance(data, dict):

        return [data]

    if isinstance(data, list):

        return data

    return []


def get_value(item, possible_names, default=None):

    if not isinstance(item, dict):
        return default

    normalized = {
        normalize_text(key): value
        for key, value in item.items()
    }

    for name in possible_names:

        key = normalize_text(name)

        if key in normalized:
            return normalized[key]

    return default


# =========================================================
# INVENTORY DATA HELPERS
# =========================================================

def get_stock(item):

    return clean_number(
        get_value(
            item,
            [
                "stock",
                "available_stock",
                "current_stock",
                "total_stock",
                "quantity"
            ],
            0
        )
    )


def get_reorder(item):

    return clean_number(
        get_value(
            item,
            [
                "reorder_level",
                "reorder",
                "minimum_stock",
                "minimum_stock_level"
            ],
            0
        )
    )


def get_batches(item):

    return clean_number(
        get_value(
            item,
            [
                "active_batches",
                "batch_count",
                "total_batches"
            ],
            0
        )
    )


def get_stock_status(item):

    stock = get_stock(item)
    reorder = get_reorder(item)

    if stock <= reorder:
        return "LOW STOCK"

    return "AVAILABLE"


def get_medicine_name(item):

    return str(
        get_value(
            item,
            [
                "medicine_name",
                "medicine",
                "name",
                "product_name"
            ],
            "Unknown"
        )
    )


def get_medicine_id(item):

    return str(
        get_value(
            item,
            [
                "medicine_id",
                "id",
                "product_id"
            ],
            ""
        )
    )


def get_category(item):

    return str(
        get_value(
            item,
            [
                "category",
                "medicine_category",
                "type"
            ],
            ""
        )
    )


def get_inventory():

    try:

        data = get_live_inventory()

        return normalize_records(data)

    except Exception as e:

        print("Inventory database error:", e)

        return []


def get_inventory_recommendations():

    inventory = get_inventory()

    if not inventory:
        return "Unable to retrieve live inventory data from SQL Server."

    out_of_stock = []
    low_stock = []
    adequate_stock = []

    for item in inventory:

        name = get_medicine_name(item)
        stock = get_stock(item)
        reorder = get_reorder(item)

        record = {
            "name": name,
            "stock": stock,
            "reorder": reorder
        }

        if stock <= 0:
            out_of_stock.append(record)

        elif stock <= reorder:
            low_stock.append(record)

        else:
            adequate_stock.append(record)

    lines = [
        "INVENTORY MANAGEMENT RECOMMENDATIONS",
        "",
        f"Total Medicines: {len(inventory)}",
        f"Out of Stock: {len(out_of_stock)}",
        f"Low Stock: {len(low_stock)}",
        f"Adequate Stock: {len(adequate_stock)}",
        ""
    ]

    if out_of_stock:

        lines.append("URGENT - OUT OF STOCK")

        for item in out_of_stock:
            lines.append(
                f"- {item['name']}: 0 units. "
                "Review urgent replenishment."
            )

        lines.append("")

    if low_stock:

        lines.append("REORDER RECOMMENDED")

        for item in low_stock:
            lines.append(
                f"- {item['name']}: "
                f"{display_number(item['stock'])} units "
                f"(Reorder Level: "
                f"{display_number(item['reorder'])}). "
                "Plan replenishment."
            )

        lines.append("")

    if adequate_stock:

        lines.append("STOCK ADEQUATE")

        for item in adequate_stock:
            lines.append(
                f"- {item['name']}: "
                f"{display_number(item['stock'])} units "
                f"(Reorder Level: "
                f"{display_number(item['reorder'])}). "
                "No immediate reorder required."
            )

        lines.append("")

    lines.append(
        "Recommendation: Review low-stock medicines regularly, "
        "prioritize out-of-stock items, and monitor sales before "
        "placing purchase orders."
    )

    return "\n".join(lines)



def get_smart_replenishment_response():

    inventory = get_inventory()

    if not inventory:
        return "Unable to retrieve current inventory."

    if not os.path.exists(DEMAND_FORECAST_PATH):
        return "Demand forecast CSV file is unavailable."

    try:
        forecast = pd.read_csv(DEMAND_FORECAST_PATH)

        required_columns = {
            "medicine_id",
            "predicted_demand",
            "date"
        }
        if not required_columns.issubset(forecast.columns):
            return "Forecast CSV is missing required columns."

        forecast["medicine_id"] = (
            forecast["medicine_id"].astype(str).str.strip()
        )
        forecast["date"] = pd.to_datetime(
            forecast["date"],
            errors="coerce"
        )

        if forecast["date"].isna().any():
            return "Forecast contains invalid dates."

        if forecast["medicine_id"].eq("").any():
            return "Forecast contains invalid medicine IDs."

        if forecast.duplicated(
            subset=["medicine_id", "date"]
        ).any():
            return "Forecast contains duplicate medicine-date records."

        if forecast["date"].dt.normalize().nunique() != 7:
            return "Forecast must contain exactly 7 unique dates."

        records_per_medicine = (
            forecast.groupby("medicine_id")["date"]
            .apply(lambda dates: dates.dt.normalize().nunique())
        )

        if (records_per_medicine != 7).any():
            return "Every medicine must have exactly 7 forecast dates."

        forecast["predicted_demand"] = pd.to_numeric(
            forecast["predicted_demand"],
            errors="coerce"
        )

        forecast = forecast.dropna(
            subset=["medicine_id", "predicted_demand"]
        )

        if forecast.empty:
            return "No valid demand forecast records found."

        demand = (
            forecast.groupby("medicine_id")["predicted_demand"]
            .sum()
            .to_dict()
        )

        results = []

        for item in inventory:

            medicine_id = get_medicine_id(item).strip()
            medicine_name = get_medicine_name(item)
            stock = get_stock(item)
            reorder = get_reorder(item)

            if medicine_id not in demand:
                continue

            predicted_demand = demand[medicine_id]

            safety_stock = math.ceil(predicted_demand * 0.20)

            required_stock = math.ceil(
                predicted_demand + safety_stock
            )

            suggested_quantity = max(
                0,
                required_stock - stock
            )

            if stock <= 0:
                priority = "URGENT"
            elif suggested_quantity > 0:
                priority = "HIGH"
            elif stock <= reorder:
                priority = "MEDIUM"
            else:
                priority = "NORMAL"

            results.append({
                "medicine": medicine_name,
                "stock": stock,
                "reorder_level": reorder,
                "predicted_demand": round(predicted_demand, 2),
                "safety_stock": safety_stock,
                "suggested_quantity": suggested_quantity,
                "priority": priority
            })

        if not results:
            return "No matching medicine IDs found in the forecast."

        priority_order = {
            "URGENT": 0,
            "HIGH": 1,
            "MEDIUM": 2,
            "NORMAL": 3
       }

        results.sort(
           key=lambda x: (
              priority_order.get(x["priority"], 4),
              -x["suggested_quantity"]
            )
    )

        response = (
            "SMART REPLENISHMENT RECOMMENDATIONS\n\n"
            "| Medicine | Current Stock | Reorder Level | "
            "7-Day Demand | Safety Stock | Suggested Order | Priority |\n"
            "|---|---:|---:|---:|---:|---:|---|\n"
        )

        for row in results:
            response += (
                f"| {row['medicine']} "
                f"| {row['stock']} "
                f"| {row['reorder_level']} "
                f"| {row['predicted_demand']} "
                f"| {row['safety_stock']} "
                f"| {row['suggested_quantity']} "
                f"| {row['priority']} |\n"
            )

        total_reorder = sum(
            row["suggested_quantity"] for row in results
        )

        medicines_to_reorder = sum(
            row["suggested_quantity"] > 0 for row in results
        )

        response += (
            f"\nTotal Medicines: {len(results)}"
            f"\nMedicines Requiring Reorder: {medicines_to_reorder}"
            f"\nTotal Suggested Reorder Quantity: {total_reorder} units"
            "\n\nNote: Recommendations use experimental forecasts "
            "based on synthetic historical sales data."
        )

        return response

    except Exception as e:
        print("Smart replenishment error:", e)
        return "Unable to generate smart replenishment recommendations."

def get_demand_forecast_response(question=""):

    inventory = get_inventory()

    if not inventory:
        return "Unable to retrieve medicine inventory."

    if not os.path.exists(DEMAND_FORECAST_PATH):
        return "Demand forecast CSV file is unavailable."

    try:
        forecast = pd.read_csv(DEMAND_FORECAST_PATH)

        required = {"medicine_id", "predicted_demand"}

        if not required.issubset(forecast.columns):
            return "Forecast CSV is missing required columns."

        forecast["medicine_id"] = (
            forecast["medicine_id"].astype(str).str.strip()
        )

        forecast["predicted_demand"] = pd.to_numeric(
            forecast["predicted_demand"],
            errors="coerce"
        )

        forecast = forecast.dropna(
            subset=["medicine_id", "predicted_demand"]
        )
        forecast = forecast[
            forecast["predicted_demand"] >= 0
        ]

        if forecast.empty:
            return "No valid forecast records found."

        demand = (
            forecast.groupby("medicine_id")["predicted_demand"]
            .sum()
            .to_dict()
        )

        response = (
            "COMPLETE 7-DAY MEDICINE DEMAND FORECAST\n\n"
            "| Medicine ID | Medicine | Category | "
            "Predicted 7-Day Demand (Units) |\n"
            "|---|---|---|---:|\n"
        )

        results = []

        for item in inventory:

            medicine_id = get_medicine_id(item).strip()

            if medicine_id not in demand:
                continue

            results.append({
                "id": medicine_id,
                "name": get_medicine_name(item),
                "category": get_category(item),
                "demand": demand[medicine_id]
            })

        results.sort(
            key=lambda x: x["demand"],
            reverse=True
        )

        q = normalize_text(question)

        if not results:
            return "No matching medicines found in forecast."

        if "highest" in q or "maximum" in q:

            highest = results[0]

            return (
                "HIGHEST PREDICTED DEMAND\n\n"
                f"Medicine: {highest['name']}\n"
                f"Predicted 7-Day Demand: "
                f"{highest['demand']:.2f} units"
            )

        for row in results:

            medicine = normalize_text(row["name"])

            if medicine in q and (
                "expected demand" in q
                or "predicted demand" in q
                or "forecast demand" in q
            ):

                return (
                    f"7-DAY DEMAND FORECAST - {row['name']}\n\n"
                    f"Predicted Demand: {row['demand']:.2f} units"
                )




        for row in results:
            response += (
                f"| {row['id']} | {row['name']} "
                f"| {row['category']} "
                f"| {row['demand']:.2f} |\n"
            )

        highest = results[0]

        response += (
            f"\nTotal Medicines Forecasted: {len(results)}"
            f"\nHighest Predicted Demand: {highest['name']}"
            f" ({highest['demand']:.2f} units)"
            "\n\nNote: This forecast is experimental and "
            "based on synthetic historical sales data."
        )

        return response

    except Exception as e:
        print("Demand forecast error:", e)
        return "Unable to generate demand forecast."




# =========================================================
# SALES DATA HELPERS
# =========================================================

def get_sales_data():

    try:

        data = get_live_sales_analytics()

        return data

    except Exception as e:

        print("Sales database error:", e)

        return None


def get_sales_records():

    return normalize_records(get_sales_data())


# =========================================================
# INVENTORY TABLE FORMATTING
# =========================================================

def format_table_header():

    return (
        "| Medicine ID | Medicine | Category | Stock | "
        "Reorder Level | Active Batches | Status |\n"
        "|---|---|---|---:|---:|---:|---|\n"
    )



def format_inventory_table(inventory):

    if not inventory:
        return "No inventory records are currently available."

    print("\nDEBUG: INVENTORY RECORDS RECEIVED:", len(inventory))

    response = "COMPLETE PHARMACY INVENTORY REPORT\n\n"
    response += format_table_header()

    for item in inventory:

        print(
            "FORMATTING:",
            get_medicine_id(item),
            get_medicine_name(item)
        )

        response += (
            f"| {get_medicine_id(item)} "
            f"| {get_medicine_name(item)} "
            f"| {get_category(item)} "
            f"| {display_number(get_stock(item))} "
            f"| {display_number(get_reorder(item))} "
            f"| {display_number(get_batches(item))} "
            f"| {get_stock_status(item)} |\n"
        )

    response += f"\nTotal Medicines: {len(inventory)}"

    response += (
        f"\nTotal Available Stock: "
        f"{display_number(sum(get_stock(x) for x in inventory))} units"
    )

    print("\nDEBUG: AMOXICILLIN PRESENT:",
          any(get_medicine_id(x) == "M002" for x in inventory))

    return response


# =========================================================
# INVENTORY SUMMARY
# =========================================================

def calculate_inventory_summary(inventory):

    total_medicines = len(inventory)

    total_stock = sum(
        get_stock(item)
        for item in inventory
    )

    total_batches = sum(
        get_batches(item)
        for item in inventory
    )

    low_stock = [
        item for item in inventory
        if get_stock(item) <= get_reorder(item)
    ]

    available = [
        item for item in inventory
        if get_stock(item) > get_reorder(item)
    ]

    return {
        "total_medicines": total_medicines,
        "total_stock": total_stock,
        "total_batches": total_batches,
        "low_stock_count": len(low_stock),
        "available_count": len(available),
        "low_stock": low_stock,
        "available": available
    }


# =========================================================
# CONVERSATION MEMORY
# =========================================================

def save_to_memory(question, answer):

    conversation_history.append({
        "question": question,
        "answer": answer
    })

    while len(conversation_history) > MAX_HISTORY:

        conversation_history.pop(0)


def get_conversation_context():

    if not conversation_history:
        return "No previous conversation."

    context = []

    for item in conversation_history:

        context.append(
            f"User: {item['question']}\n"
            f"Assistant: {item['answer']}"
        )

    return "\n".join(context)


# =========================================================
# QUESTION CLASSIFICATION
# =========================================================

def is_inventory_question(question):

    q = normalize_text(question)

    keywords = [
        "inventory",
        "stock",
        "medicine",
        "medicines",
        "reorder",
        "restock",
        "batch",
        "batches",
        "pharmacy",
        "available",
        "shortage",
        "category",
        "quantity",
        "lowest",
        "highest",
        "maximum",
        "minimum",
        "between",
        "equal",
        "greater",
        "less",
        "more than",
        "below",
        "above",
        "not equal",
        "total medicines",
        "low stock",
        "out of stock"
    ]

    return any(word in q for word in keywords)



def is_sales_question(question):

    q = normalize_text(question)

    keywords = [
        "sales",
        "revenue",
        "profit",
        "sold",
        "selling",
        "billing",
        "bill",
        "sales summary",
        "total units",
        "gross profit",
        "financial summary",
        "complete financial summary"
    ]

    return any(word in q for word in keywords)



def is_purchase_question(question):

    q = normalize_text(question)

    keywords = [
        "purchase",
        "purchases",
        "purchased",
        "purchase expenditure",
        "purchase history",
        "purchase amount",
        "supplier purchase",
        "all pharmacy suppliers",
        "all suppliers",
        "list all suppliers",
        "units purchased",
        "total purchased"
    ]

    return any(word in q for word in keywords)


# =========================================================
# MEDICINE RESOLUTION
# =========================================================



def resolve_medicine(question, inventory):

    global last_medicine_id

    q = normalize_text(question)

    # Match complete medicine names only.
    for item in inventory:

        name = normalize_text(get_medicine_name(item))

        if name and re.search(
            r"(?<!\w)" + re.escape(name) + r"(?!\w)",
            q
        ):

            last_medicine_id = get_medicine_id(item)
            return item

    # Match complete medicine IDs only.
    for item in inventory:

        medicine_id = normalize_text(get_medicine_id(item))

        if medicine_id and re.search(
            r"(?<!\w)" + re.escape(medicine_id) + r"(?!\w)",
            q
        ):

            last_medicine_id = get_medicine_id(item)
            return item

    # Only explicit contextual follow-up references.
    follow_up_patterns = [
        r"\bits\b",
        r"\bit\b",
        r"\bthis medicine\b",
        r"\bthat medicine\b",
        r"\biska\b",
        r"\biski\b",
        r"\buska\b",
        r"\buski\b",
        r"\bwhat about\b"
    ]

    is_follow_up = any(
        re.search(pattern, q)
        for pattern in follow_up_patterns
    )

    if last_medicine_id and is_follow_up:

        for item in inventory:

            if get_medicine_id(item) == last_medicine_id:
                return item

    return None



def format_medicine_response(medicine, question):

    name = get_medicine_name(medicine)

    stock = get_stock(medicine)

    reorder = get_reorder(medicine)

    batches = get_batches(medicine)

    status = get_stock_status(medicine)

    q = normalize_text(question)

    if "batch" in q:

        return (
            f"{name} currently has "
            f"{display_number(batches)} active batches."
        )

    if "reorder" in q:

        return (
            f"Medicine: {name}\n"
            f"Reorder Level: {display_number(reorder)} units\n"
            f"Available Stock: {display_number(stock)} units"
        )

    if "stock" in q or "available" in q:

        return (
            f"MEDICINE INVENTORY DETAILS\n\n"
            f"Medicine: {name}\n"
            f"Available Stock: {display_number(stock)} units\n"
            f"Reorder Level: {display_number(reorder)} units\n"
            f"Stock Status: {status}"
        )

    return (
        f"Medicine: {name}\n"
        f"Stock: {display_number(stock)} units\n"
        f"Reorder Level: {display_number(reorder)} units\n"
        f"Active Batches: {display_number(batches)}\n"
        f"Status: {status}"
    )


# =========================================================
# CATEGORY FILTER
# =========================================================

def detect_inventory_category_filter(question, inventory):

    q = normalize_text(question)

    categories = {
        get_category(item)
        for item in inventory
        if get_category(item)
    }

    for category in sorted(categories, key=len, reverse=True):

        if re.search(
            r"\b" + re.escape(category.lower()) + r"\b",
            q
        ):

            return category

    return None


# =========================================================
# STOCK RANGE DETECTION
# =========================================================

def detect_stock_between_comparison(question):

    q = normalize_text(question)

    patterns = [
        r"stock\s+between\s+(\d+)\s+and\s+(\d+)",
        r"between\s+(\d+)\s+and\s+(\d+)\s+(?:units\s+)?stock",
        r"stock\s+from\s+(\d+)\s+to\s+(\d+)",
        r"available\s+stock\s+between\s+(\d+)\s+and\s+(\d+)"
    ]

    for pattern in patterns:

        match = re.search(pattern, q)

        if match:

            first = int(match.group(1))
            second = int(match.group(2))

            return min(first, second), max(first, second)

    return None


def format_filtered_inventory(records, heading):

    if not records:
        return (
            f"{heading}\n\n"
            "No medicines matched the specified conditions."
        )

    response = heading + "\n\n"

    response += (
        "| Medicine | Stock | Reorder Level |\n"
        "|---|---:|---:|\n"
    )

    for item in records:

        response += (
            f"| {get_medicine_name(item)} "
            f"| {display_number(get_stock(item))} "
            f"| {display_number(get_reorder(item))} |\n"
        )

    response += f"\nTotal Medicines Found: {len(records)}"

    return response

# =========================================================
# STOCK NUMERIC COMPARISON
# =========================================================

def detect_numeric_stock_comparison(question):

    q = normalize_text(question)

    patterns = [
        (r"stock\s+(?:greater than|more than|above|over)\s+(\d+)", ">"),
        (r"stock\s+(?:less than|below|under)\s+(\d+)", "<"),
        (r"stock\s+(?:equal to|equals|exactly)\s+(\d+)", "=="),
        (r"stock\s+at least\s+(\d+)", ">="),
        (r"stock\s+at most\s+(\d+)", "<=")
    ]

    for pattern, operator in patterns:

        match = re.search(pattern, q)

        if match:

            return operator, float(match.group(1))

    return None


# =========================================================
# REORDER NUMERIC COMPARISON
# =========================================================


def detect_reorder_numeric_comparison(question):

    q = normalize_text(question)

    number_pattern = r"(\d+(?:\.\d+)?)"

    patterns = [

        # Not Equal to
        (
            rf"reorder level\s+not equal to\s+{number_pattern}",
            "!="
        ),

        # Greater than or equal to
        (
            rf"reorder level\s+(?:greater than or equal to|at least)\s+{number_pattern}",
            ">="
        ),

        # Less than or equal to
        (
            rf"reorder level\s+(?:less than or equal to|at most)\s+{number_pattern}",
            "<="
        ),

        # Greater than
        (
            rf"reorder level\s+(?:greater than|more than|above|over)\s+{number_pattern}",
            ">"
        ),

        # Less than
        (
            rf"reorder level\s+(?:less than|below|under)\s+{number_pattern}",
            "<"
        ),

        # Equal to
        (
            rf"reorder level\s+(?:equal to|equals|exactly)\s+{number_pattern}",
            "=="
        )
    ]

    for pattern, operator in patterns:

        match = re.search(pattern, q)

        if match:
            return operator, float(match.group(1))

    return None


# =========================================================
# COMBINED STOCK + REORDER FILTER
# =========================================================

def compare_values(first, operator, second):

    if operator == ">":
        return first > second

    if operator == "<":
        return first < second

    if operator == ">=":
        return first >= second

    if operator == "<=":
        return first <= second

    if operator == "==":
        return first == second

    if operator == "!=":
        return first != second

    return False








def detect_combined_stock_reorder_filter(question, inventory):

    q = normalize_text(question)

    stock_range = detect_stock_between_comparison(q)

    if not stock_range:
        return None

    minimum_stock, maximum_stock = stock_range

    conditions = []

    # --------------------------------------------------
    # COLUMN-TO-COLUMN COMPARISONS
    # --------------------------------------------------


    column_patterns = [

        # Reorder level compared with stock
        (r"reorder level\s+(?:is\s+)?not equal to\s+stock", "!="),
        (r"reorder level\s+(?:is\s+)?different from\s+stock", "!="),
        (r"reorder level\s+(?:is\s+)?greater than or equal to\s+stock", ">="),
        (r"reorder level\s+(?:is\s+)?less than or equal to\s+stock", "<="),
        (r"reorder level\s+(?:is\s+)?greater than\s+stock", ">"),
        (r"reorder level\s+(?:is\s+)?less than\s+stock", "<"),
        (r"reorder level\s+(?:is\s+)?equal to\s+stock", "=="),
        (r"reorder level\s+(?:is\s+)?same as\s+stock", "=="),

        # Stock compared with reorder level
        (r"stock\s+(?:is\s+)?not equal to\s+reorder level", "!="),
        (r"stock\s+(?:is\s+)?different from\s+reorder level", "!="),
        (r"stock\s+(?:is\s+)?greater than or equal to\s+reorder level", "<="),
        (r"stock\s+(?:is\s+)?less than or equal to\s+reorder level", ">="),
        (r"stock\s+(?:is\s+)?greater than\s+reorder level", "<"),
        (r"stock\s+(?:is\s+)?less than\s+reorder level", ">"),
        (r"stock\s+(?:is\s+)?equal to\s+reorder level", "=="),
        (r"stock\s+(?:is\s+)?same as\s+reorder level", "=="),

        # Natural language comparisons
        (r"stock\s+(?:is\s+)?below\s+(?:the\s+|their\s+)?reorder level", ">"),
        (r"stock\s+(?:is\s+)?under\s+(?:the\s+|their\s+)?reorder level", ">"),
        (r"stock\s+(?:is\s+)?above\s+(?:the\s+|their\s+)?reorder level", "<"),
        (r"stock\s+(?:is\s+)?over\s+(?:the\s+|their\s+)?reorder level", "<"),
        (r"below\s+(?:the\s+|its\s+|their\s+)?reorder level", ">"),
        (r"under\s+(?:the\s+|its\s+|their\s+)?reorder level", ">")
    ]

    for pattern, operator in column_patterns:

        if re.search(pattern, q):

            conditions.append({
                "operator": operator,
                "value": None,
                "type": "stock",
                "field": "reorder"
            })

            break

    # --------------------------------------------------
    # NUMERIC COMPARISON PATTERNS
    # --------------------------------------------------

    number_pattern = r"(\d+(?:\.\d+)?)"

    numeric_patterns = [

        (
            rf"(?:(reorder level|stock)\s+)?(?:is\s+)?(?:greater than or equal to|at least)\s+{number_pattern}",
            ">="
        ),

        (
            rf"(?:(reorder level|stock)\s+)?(?:is\s+)?(?:less than or equal to|at most)\s+{number_pattern}",
            "<="
        ),

        (
            rf"(?:(reorder level|stock)\s+)?(?:is\s+)?(?:greater than|more than|above|over)\s+{number_pattern}",
            ">"
        ),

        (
            rf"(?:(reorder level|stock)\s+)?(?:is\s+)?(?:less than|below|under)\s+{number_pattern}",
            "<"
        ),

        (
            rf"(?<!or )(?:(reorder level|stock)\s+)?(?:is\s+)?(?:equal to|equals|exactly)\s+{number_pattern}",
            "=="
        )
    ]

    # --------------------------------------------------
    # EXTRACT CONDITIONS IN ORIGINAL QUESTION ORDER
    # --------------------------------------------------

    all_matches = []

    for pattern, operator in numeric_patterns:

        for match in re.finditer(pattern, q):

            all_matches.append({
                "start": match.start(),
                "operator": operator,
                "field": match.group(1),
                "value": float(match.group(2))
            })

    all_matches.sort(key=lambda x: x["start"])

    last_field = "reorder"

    for match in all_matches:

        if match["field"] is not None:
            last_field = match["field"].lower()

        conditions.append({
            "operator": match["operator"],
            "value": match["value"],
            "type": "numeric",
            "field": last_field
        })

    if not conditions:
        return None

    # --------------------------------------------------
    # APPLY ALL CONDITIONS
    # --------------------------------------------------

    filtered = []

    for item in inventory:

        stock = get_stock(item)
        reorder = get_reorder(item)

        # Initial stock range
        if not (minimum_stock <= stock <= maximum_stock):
            continue

        matches_all = True

        for condition in conditions:

            if condition["type"] == "stock":

                left_value = reorder
                right_value = stock

            elif condition["field"] == "stock":

                left_value = stock
                right_value = condition["value"]

            else:

                left_value = reorder
                right_value = condition["value"]

            if not compare_values(
                left_value,
                condition["operator"],
                right_value
            ):

                matches_all = False
                break

        if matches_all:
            filtered.append(item)

    first_condition = conditions[0]

    return {
        "records": filtered,
        "minimum_stock": minimum_stock,
        "maximum_stock": maximum_stock,
        "operator": first_condition["operator"],
        "numeric_value": first_condition["value"],
        "conditions": conditions
    }


# =========================================================
# INVENTORY RANKING
# =========================================================


def detect_inventory_ranking_intent(question):

    q = normalize_text(question)

    # Highest reorder level
    if any(phrase in q for phrase in [
        "highest reorder",
        "maximum reorder",
        "highest reorder level",
        "maximum reorder level",
        "largest reorder"
    ]):
        return "highest_reorder"

    # Lowest reorder level
    if any(phrase in q for phrase in [
        "lowest reorder",
        "minimum reorder",
        "lowest reorder level",
        "minimum reorder level",
        "smallest reorder"
    ]):
        return "lowest_reorder"

    # Highest available stock
    if any(phrase in q for phrase in [
        "highest stock",
        "maximum stock",
        "highest available stock",
        "maximum available stock",
        "most available stock",
        "largest stock"
    ]):
        return "highest_stock"

    # Lowest available stock
    if any(phrase in q for phrase in [
        "lowest stock",
        "minimum stock",
        "lowest available stock",
        "minimum available stock",
        "least available stock",
        "least stock",
        "smallest stock"
    ]):
        return "lowest_stock"

    return None


def fast_inventory_ranking_response(question, inventory):

    intent = detect_inventory_ranking_intent(question)

    if not intent or not inventory:
        return None

    if intent == "highest_reorder":

        value = max(get_reorder(x) for x in inventory)

        records = [
            x for x in inventory
            if get_reorder(x) == value
        ]

        heading = "MEDICINES WITH HIGHEST REORDER LEVEL"

    elif intent == "lowest_reorder":

        value = min(get_reorder(x) for x in inventory)

        records = [
            x for x in inventory
            if get_reorder(x) == value
        ]

        heading = "MEDICINES WITH LOWEST REORDER LEVEL"

    elif intent == "highest_stock":

        value = max(get_stock(x) for x in inventory)

        records = [
            x for x in inventory
            if get_stock(x) == value
        ]

        heading = "MEDICINE WITH HIGHEST AVAILABLE STOCK"

    else:

        value = min(get_stock(x) for x in inventory)

        records = [
            x for x in inventory
            if get_stock(x) == value
        ]

        heading = "MEDICINE WITH LOWEST AVAILABLE STOCK"

    response = heading + "\n\n"

    for item in records:

        if "reorder" in intent:

            response += (
                f"Medicine: {get_medicine_name(item)}\n"
                f"Reorder Level: {display_number(value)} units\n\n"
            )

        else:

            response += (
                f"Medicine: {get_medicine_name(item)}\n"
                f"Available Stock: {display_number(value)} units\n\n"
            )

    return response.strip()



def fast_expiring_batches_response(question):

    q = normalize_text(question)

    # Handle expiry loss prevention advice

    expiry_loss_keywords = [
        "reduce medicine expiry losses",
        "reduce expiry losses",
        "prevent medicine expiry losses",
        "prevent expiry losses",
        "avoid medicine expiry",
        "minimize expiry losses",
        "how can i reduce expiry",
        "how to reduce expiry",
        "expiry loss prevention"
    ]

    if any(keyword in q for keyword in expiry_loss_keywords):

        batches = get_expiring_batches(90)

        lines = [
            "MEDICINE EXPIRY LOSS PREVENTION RECOMMENDATIONS",
            "",
            "1. Follow FEFO (First Expiry, First Out).",
            "   Dispense eligible stock with the earliest expiry first.",
            "",
            "2. Monitor near-expiry batches regularly.",
            "   Review batches daily or weekly.",
            "",
            "3. Avoid overstocking.",
            "   Use sales trends and demand forecasts before ordering.",
            "",
            "4. Purchase smaller quantities when appropriate.",
            "   Avoid buying more stock than expected demand requires.",
            "",
            "5. Coordinate with suppliers.",
            "   Discuss return or batch-rotation arrangements where",
            "   supplier policies permit.",
            "",
            "6. Maintain proper stock rotation.",
            "",
            "7. Never dispense expired medicines.",
            "   Segregate expired stock and follow applicable disposal",
            "   procedures.",
            "",
            f"Currently identified batches expiring within 90 days: {len(batches)}"
        ]

        if batches:
            lines.append("")
            lines.append("PRIORITY BATCHES TO REVIEW")

            for batch in batches:
                lines.append(
                    f"- {batch['medicine_name']} | "
                    f"Batch: {batch['batch_number']} | "
                    f"Quantity: {batch['quantity']} | "
                    f"Expiry: {batch['expiry_date']} | "
                    f"Days Remaining: {batch['days_remaining']}"
                )

        return "\n".join(lines)



    # Handle already expired batches separately
    expired_keywords = [
        "expired",
        "already expired",
        "past expiry"
    ]

    is_expired_query = (
        any(keyword in q for keyword in expired_keywords)
        and not re.search(
            r"\b(?:not|never)\s+(?:yet\s+)?expired\b",
            q
        )
    )

    # Handle upcoming expiry queries
    expiry_keywords = [
        "expiring",
        "expiry",
        "expire",
        "expires"
    ]

    if is_expired_query:

        batches = get_expired_batches()

        if not batches:
            return "No expired medicine batches with available stock were found."

        response = "EXPIRED MEDICINE BATCHES\n\n"

        total_quantity = 0

        for batch in batches:

            quantity = batch["quantity"] or 0
            total_quantity += quantity

            response += (
                f"Medicine: {batch['medicine_name']}\n"
                f"Batch Number: {batch['batch_number']}\n"
                f"Quantity: {quantity}\n"
                f"Expiry Date: {batch['expiry_date']}\n"
                f"Days Expired: {batch['days_expired']}\n\n"
            )

        response += (
            "EXPIRED BATCH SUMMARY\n\n"
            f"Total Expired Batches: {len(batches)}\n"
            f"Total Expired Stock: {total_quantity} units"
        )

        return response

        # Handle all non-expired batch queries
    is_not_expired_query = bool(
        re.search(
            r"\b(?:not|never)\s+(?:yet\s+)?expired\b",
            q
        )
    )

    if is_not_expired_query:

        batches = get_non_expired_batches()

        if not batches:
            return "No non-expired medicine batches with available stock were found."

        response = "ALL NON-EXPIRED MEDICINE BATCHES\n\n"

        total_quantity = 0

        for batch in batches:

            quantity = batch["quantity"] or 0
            total_quantity += quantity

            response += (
                f"Medicine: {batch['medicine_name']}\n"
                f"Batch Number: {batch['batch_number']}\n"
                f"Quantity: {quantity}\n"
                f"Expiry Date: {batch['expiry_date']}\n"
                f"Days Remaining: {batch['days_remaining']}\n\n"
            )

        response += (
            "NON-EXPIRED STOCK SUMMARY\n\n"
            f"Total Valid Batches: {len(batches)}\n"
            f"Total Available Stock: {total_quantity} units"
        )

        return response
    if not any(word in q for word in expiry_keywords):
        return None

    # Extract requested expiry period
    days_match = re.search(
        r"\b(?:within|next|in)\s+(\d+)\s+days?\b",
        q
    )

    days_limit = int(days_match.group(1)) if days_match else 90

    batches = get_expiring_batches(days_limit)

    if not batches:
        return (
            f"No medicine batches are expiring "
            f"within the next {days_limit} days."
        )

    response = (
        f"MEDICINE BATCHES EXPIRING WITHIN {days_limit} DAYS\n\n"
    )
    total_quantity = 0
    critical_count = 0
    warning_count = 0
    upcoming_count = 0

    for batch in batches:

        quantity = batch["quantity"] or 0
        days = batch["days_remaining"]

        total_quantity += quantity

        if days <= 30:
            status = "CRITICAL"
            critical_count += 1

        elif days <= 60:
            status = "WARNING"
            warning_count += 1

        else:
            status = "UPCOMING"
            upcoming_count += 1

        response += (
            f"Medicine: {batch['medicine_name']}\n"
            f"Batch Number: {batch['batch_number']}\n"
            f"Quantity: {quantity}\n"
            f"Expiry Date: {batch['expiry_date']}\n"
            f"Days Remaining: {days}\n"
            f"Expiry Status: {status}\n\n"
        )

    response += (
        "EXPIRY ALERT SUMMARY\n\n"
        f"Critical Batches (0-30 Days): {critical_count}\n"
        f"Warning Batches (31-60 Days): {warning_count}\n"
        f"Upcoming Batches (61-90 Days): {upcoming_count}\n\n"
        f"Total Expiring Batches: {len(batches)}\n"
        f"Total Affected Stock: {total_quantity} units"
    )

    return response


def fast_medicine_batch_response(question):

    q = normalize_text(question)




# Let general expiry questions reach inventory handling
    expiry_keywords = [
    "expiring within",
    "expire within",
    "expiry within",
    "expiring soon",
    "expiry monitoring",
    "expiry report",
    "batches expiring",
    "batch expiry"
     ]

    if any(keyword in q for keyword in expiry_keywords):
      return None

# Only handle individual medicine batch questions
    if "batch" not in q and "batches" not in q:
      return None

    # Get live inventory
    inventory = get_inventory()

    # Handle requests for all active medicine batches

    all_batches_keywords = [
        "all active batches",
        "all active medicine batches",
        "show all batches",
        "list all batches",
        "batches of all medicines",
        "active batches for all medicines"
    ]

    if (
        any(keyword in q for keyword in all_batches_keywords)
        and not resolve_medicine(question, inventory)
    ):
        batches = get_non_expired_batches()

        if not batches:
            return "No active medicine batches with available stock were found."

        total_quantity = 0

        response = "ALL ACTIVE MEDICINE BATCHES\n\n"

        for batch in batches:

            quantity = batch["quantity"] or 0
            total_quantity += quantity

            response += (
                f"Medicine: {batch['medicine_name']}\n"
                f"Batch Number: {batch['batch_number']}\n"
                f"Quantity: {quantity}\n"
                f"Expiry Date: {batch['expiry_date']}\n"
                f"Days Remaining: {batch['days_remaining']}\n\n"
            )

        response += (
            "ACTIVE BATCH SUMMARY\n\n"
            f"Total Active Batches: {len(batches)}\n"
            f"Total Available Stock: {total_quantity} units"
        )

        return response


    # Identify medicine explicitly mentioned in question
    medicine = resolve_medicine(question, inventory)

    # Do not use previous conversation medicine automatically
    if not medicine:
        return (
            "Please specify the medicine name "
            "to view its active batches."
        )

    medicine_name = get_medicine_name(medicine)

    # Fetch active, non-expired batches
    batches = get_medicine_batches(medicine_name)

    if not batches:
        return (
            f"No active batches found for {medicine_name}. "
            "The medicine currently has no available batch stock."
        )

    total_quantity = 0

    response = f"ACTIVE BATCH DETAILS - {medicine_name}\n\n"

    for batch in batches:

        quantity = batch["quantity"] or 0
        total_quantity += quantity

        response += (
            f"Batch Number: {batch['batch_number']}\n"
            f"Quantity: {quantity}\n"
            f"Expiry Date: {batch['expiry_date']}\n\n"
        )

    response += (
        f"Total Active Batches: {len(batches)}\n"
        f"Total Batch Stock: {total_quantity} units"
    )

    return response

# =========================================================
# INVENTORY RESPONSE
# =========================================================


def fast_inventory_response(question):

    inventory = get_inventory()

    if not inventory:
        return "Unable to retrieve live inventory data from SQL Server."

    q = normalize_text(question)

    # 1. Combined stock range and reorder filter

    combined = detect_combined_stock_reorder_filter(
        question,
        inventory
    )

    if combined is not None:

        comparison_labels = {
            "!=": "NOT EQUAL TO",
            "==": "EQUAL TO",
            ">": "GREATER THAN",
            ">=": "GREATER THAN OR EQUAL TO",
            "<": "LESS THAN",
            "<=": "LESS THAN OR EQUAL TO"
        }

        condition_parts = []

        for condition in combined["conditions"]:

            operator = condition["operator"]

            comparison_text = comparison_labels.get(
                operator,
                "MATCHING"
            )

            if condition["type"] == "numeric":

                field_name = (
                    "STOCK"
                    if condition["field"] == "stock"
                    else "REORDER LEVEL"
                )

                condition_text = (
                    f"{field_name} "
                    f"{comparison_text} "
                    f"{display_number(condition['value'])}"
                )

            else:

                condition_text = (
                    f"REORDER LEVEL "
                    f"{comparison_text} STOCK"
                )

            condition_parts.append(condition_text)

        condition_text = " AND ".join(condition_parts)

        heading = (
            f"MEDICINES WITH STOCK BETWEEN "
            f"{combined['minimum_stock']} AND "
            f"{combined['maximum_stock']} "
            f"AND {condition_text}"
        )

        return format_filtered_inventory(
            combined["records"],
            heading
        )

    # 2. Ranking questions

    ranking = fast_inventory_ranking_response(
        question,
        inventory
    )

    if ranking is not None:
        return ranking


            # Reorder level compared with current stock

    reverse_comparison = re.search(
        r"reorder level\s+(?:is\s+)?"
        r"(greater than or equal to|less than or equal to|"
        r"greater than|less than|equal to|not equal to)\s+"
        r"(?:their\s+|the\s+)?(?:current\s+)?stock",
        q
    )

    if reverse_comparison:

        operator_text = reverse_comparison.group(1)

        operator_map = {
            "greater than or equal to": ">=",
            "less than or equal to": "<=",
            "greater than": ">",
            "less than": "<",
            "equal to": "==",
            "not equal to": "!="
        }

        operator = operator_map[operator_text]

        filtered = [
            item for item in inventory
            if compare_values(
                get_reorder(item),
                operator,
                get_stock(item)
            )
        ]

        return format_filtered_inventory(
            filtered,
            "MEDICINES WHERE REORDER LEVEL IS "
            f"{operator_text.upper()} CURRENT STOCK"
        )



    # COMPLETE INVENTORY SUMMARY - MUST RUN BEFORE LOW STOCK FILTER

    if (
        "inventory summary" in q
        or "complete inventory" in q
        or "inventory overview" in q
        or "full inventory" in q
        or "inventory report" in q
    ):

        total_medicines = len(inventory)

        active_batches = sum(
            get_batches(item) for item in inventory
        )

        total_stock = sum(
            get_stock(item) for item in inventory
        )

        available_items = [
            item for item in inventory
            if get_stock(item) > get_reorder(item)
        ]

        low_stock_items = [
            item for item in inventory
            if get_stock(item) > 0
            and get_stock(item) <= get_reorder(item)
        ]

        out_of_stock_items = [
            item for item in inventory
            if get_stock(item) <= 0
        ]

        return (
            "COMPLETE INVENTORY SUMMARY\n\n"
            f"Total Medicines: {total_medicines}\n"
            f"Total Active Batches: {display_number(active_batches)}\n"
            f"Total Stock Units: {display_number(total_stock)}\n"
            f"Available Medicines: {len(available_items)}\n"
            f"Low Stock Medicines: {len(low_stock_items)}\n"
            f"Out of Stock Medicines: {len(out_of_stock_items)}"
        )


    # ACTIVE MEDICINE BATCH COUNT - BEFORE AVAILABILITY FILTER

    # ACTIVE MEDICINE BATCH COUNT

    if (
        ("active" in q and ("batch" in q or "batches" in q))
        or "total batches" in q
    ):

        total_batches = sum(
            get_batches(item) for item in inventory
        )

        return (
            f"The pharmacy currently has "
            f"{display_number(total_batches)} active batches."
        )



        # Available stock NOT between two quantities

    stock_not_between_match = re.search(
        r"(?:available\s+)?stock\s+(?:is\s+)?not\s+between\s+(\d+)\s+and\s+(\d+)",
        q
    )

    if stock_not_between_match:

        lower_limit = int(stock_not_between_match.group(1))
        upper_limit = int(stock_not_between_match.group(2))

        if lower_limit > upper_limit:
            lower_limit, upper_limit = upper_limit, lower_limit

        filtered = [
            item for item in inventory
            if (
                get_stock(item) < lower_limit
                or get_stock(item) > upper_limit
            )
        ]

        return format_filtered_inventory(
            filtered,
            f"MEDICINES WITH AVAILABLE STOCK NOT BETWEEN {lower_limit} AND {upper_limit} UNITS"
        )


        # Available stock between two quantities

    stock_range_match = re.search(
        r"(?:available\s+)?stock\s+(?:is\s+)?between\s+(\d+)\s+and\s+(\d+)",
        q
    )

    if stock_range_match:

        lower_limit = int(stock_range_match.group(1))
        upper_limit = int(stock_range_match.group(2))

        if lower_limit > upper_limit:
            lower_limit, upper_limit = upper_limit, lower_limit

        filtered = [
            item for item in inventory
            if lower_limit <= get_stock(item) <= upper_limit
        ]

        return format_filtered_inventory(
            filtered,
            f"MEDICINES WITH AVAILABLE STOCK BETWEEN {lower_limit} AND {upper_limit} UNITS"
        )



    # Numeric reorder level comparison


    reorder_match = re.search(
      r"reorder(?:\s+level)?\s+(?:is\s+)?"
      r"(not equal to|greater than or equal to|less than or equal to|"
      r"greater than|more than|above|over|"
      r"less than|below|under|"
      r"exactly equal to|equal to|exactly|at most|at least)\s+(\d+)",
      q
    )


    if reorder_match:

        operator = reorder_match.group(1)
        limit = int(reorder_match.group(2))

        if operator == "not equal to":

            filtered = [
                item for item in inventory
                if get_reorder(item) != limit
            ]

            title = f"MEDICINES WITH REORDER LEVEL NOT EQUAL TO {limit}"

        elif operator in ("greater than", "more than", "above", "over"):

            filtered = [
                item for item in inventory
                if get_reorder(item) > limit
            ]

            title = f"MEDICINES WITH REORDER LEVEL ABOVE {limit}"

        elif operator in ("greater than or equal to", "at least"):

            filtered = [
                item for item in inventory
                if get_reorder(item) >= limit
            ]

            title = f"MEDICINES WITH REORDER LEVEL GREATER THAN OR EQUAL TO {limit}"

        elif operator in ("less than", "below", "under"):

            filtered = [
                item for item in inventory
                if get_reorder(item) < limit
            ]

            title = f"MEDICINES WITH REORDER LEVEL BELOW {limit}"

        elif operator in ("less than or equal to", "at most"):

            filtered = [
                item for item in inventory
                if get_reorder(item) <= limit
            ]

            title = f"MEDICINES WITH REORDER LEVEL LESS THAN OR EQUAL TO {limit}"

        elif operator in ("exactly equal to", "equal to", "exactly"):

             filtered = [
                item for item in inventory
                if get_reorder(item) == limit
            ]

             title = f"MEDICINES WITH REORDER LEVEL EQUAL TO {limit}"



        else:

            filtered = [
                item for item in inventory
                if get_reorder(item) == limit
            ]

            title = f"MEDICINES WITH REORDER LEVEL EQUAL TO {limit}"

        return format_filtered_inventory(filtered, title)



        # Numeric available stock comparison

    stock_limit_match = re.search(
        r"(?:available\s+)?stock\s+(?:is\s+)?"
        r"(not equal to|less than or equal to|greater than or equal to|"
        r"less than|below|under|greater than|more than|above|over|"
        r"exactly|equal to|at most|at least)\s+(\d+)",
        q
    )

    if stock_limit_match:

        operator = stock_limit_match.group(1)
        limit = int(stock_limit_match.group(2))

        if operator == "not equal to":

            filtered = [
                item for item in inventory
                if get_stock(item) != limit
            ]

            title = f"MEDICINES WITH STOCK NOT EQUAL TO {limit} UNITS"

        elif operator in ("less than", "below", "under"):

            filtered = [
                item for item in inventory
                if get_stock(item) < limit
            ]

            title = f"MEDICINES WITH AVAILABLE STOCK BELOW {limit} UNITS"

        elif operator in ("less than or equal to", "at most"):

            filtered = [
                item for item in inventory
                if get_stock(item) <= limit
            ]

            title = f"MEDICINES WITH AVAILABLE STOCK LESS THAN OR EQUAL TO {limit} UNITS"

        elif operator in ("greater than", "more than", "above", "over"):

            filtered = [
                item for item in inventory
                if get_stock(item) > limit
            ]

            title = f"MEDICINES WITH AVAILABLE STOCK ABOVE {limit} UNITS"

        elif operator in ("greater than or equal to", "at least"):

            filtered = [
                item for item in inventory
                if get_stock(item) >= limit
            ]

            title = f"MEDICINES WITH AVAILABLE STOCK GREATER THAN OR EQUAL TO {limit} UNITS"

        else:

            filtered = [
                item for item in inventory
                if get_stock(item) == limit
            ]

            title = f"MEDICINES WITH EXACTLY {limit} UNITS AVAILABLE STOCK"

        return format_filtered_inventory(filtered, title)


# Strict stock above reorder level

    if (
    re.search(
        r"stock\s+(?:is\s+)?(?:strictly\s+)?"
        r"(?:greater than|above|over)\s+"
        r"(?:the\s+|their\s+)?reorder level",
        q
    )
    ):

        filtered = [
          item for item in inventory
          if get_stock(item) > get_reorder(item)
        ]

        return format_filtered_inventory(
          filtered,
          "MEDICINES WITH STOCK ABOVE REORDER LEVEL"
       )

    # Stock greater than or equal to reorder level

    if re.search(
        r"stock\s+(?:is\s+)?"
        r"greater than or equal to\s+"
        r"(?:the\s+|their\s+)?reorder level",
        q
    ):

        filtered = [
            item for item in inventory
            if get_stock(item) >= get_reorder(item)
        ]

        return format_filtered_inventory(
            filtered,
            "MEDICINES WITH STOCK GREATER THAN OR EQUAL TO REORDER LEVEL"
        )


    # 3. Stock range

    stock_range = detect_stock_between_comparison(question)

    if stock_range:

        minimum, maximum = stock_range

        filtered = [
            item for item in inventory
            if minimum <= get_stock(item) <= maximum
        ]

        return format_filtered_inventory(
            filtered,
            f"MEDICINES WITH STOCK BETWEEN {minimum} AND {maximum}"
        )

    # 4. Numeric stock comparison

    numeric_stock = detect_numeric_stock_comparison(question)

    if numeric_stock:

        return fast_numeric_stock_response(
            question,
            inventory
        )

        # Reorder level NOT between two quantities

    reorder_not_between_match = re.search(
        r"reorder(?:\s+level)?\s+(?:is\s+)?not\s+between\s+(\d+)\s+and\s+(\d+)",
        q
    )

    if reorder_not_between_match:

        lower_limit = int(reorder_not_between_match.group(1))
        upper_limit = int(reorder_not_between_match.group(2))

        if lower_limit > upper_limit:
            lower_limit, upper_limit = upper_limit, lower_limit

        filtered = [
            item for item in inventory
            if (
                get_reorder(item) < lower_limit
                or get_reorder(item) > upper_limit
            )
        ]

        return format_filtered_inventory(
            filtered,
            f"MEDICINES WITH REORDER LEVEL NOT BETWEEN {lower_limit} AND {upper_limit}"
        )

        # Reorder level between two quantities

    reorder_range_match = re.search(
        r"reorder(?:\s+level)?\s+(?:is\s+)?between\s+(\d+)\s+and\s+(\d+)",
        q
    )

    if reorder_range_match:

        lower_limit = int(reorder_range_match.group(1))
        upper_limit = int(reorder_range_match.group(2))

        if lower_limit > upper_limit:
            lower_limit, upper_limit = upper_limit, lower_limit

        filtered = [
            item for item in inventory
            if lower_limit <= get_reorder(item) <= upper_limit
        ]

        return format_filtered_inventory(
            filtered,
            f"MEDICINES WITH REORDER LEVEL BETWEEN {lower_limit} AND {upper_limit}"
        )

    # 5. Numeric reorder comparison

    reorder_comparison = detect_reorder_numeric_comparison(question)

    if reorder_comparison:

        operator, value = reorder_comparison

        filtered = [
            item for item in inventory
            if compare_values(
                get_reorder(item),
                operator,
                value
            )
        ]

        return format_filtered_inventory(
            filtered,
            "MEDICINES MATCHING REORDER LEVEL CONDITION"
        )

       # 6. Stock NOT equal to reorder level

    if (
        "stock" in q
        and "reorder" in q
        and (
            "not equal" in q
            or "different from" in q
        )
    ):

        filtered = [
            item for item in inventory
            if get_stock(item) != get_reorder(item)
        ]

        return format_filtered_inventory(
            filtered,
            "MEDICINES WITH STOCK NOT EQUAL TO REORDER LEVEL"
        )

    # 7. Equal stock and reorder level

    elif (
        "stock" in q
        and "reorder" in q
        and (
            "equal" in q
            or "same" in q
        )
        and not re.search(
            r"\b(?:greater|less)\s+than\s+or\s+equal\b",
            q
        )
    ):

        filtered = [
            item for item in inventory
            if get_stock(item) == get_reorder(item)
        ]

        return format_filtered_inventory(
            filtered,
            "MEDICINES WITH EQUAL STOCK AND REORDER LEVEL"
        )

        # Stock less than or equal to reorder level

    if re.search(
        r"stock\s+(?:is\s+)?"
        r"less than or equal to\s+"
        r"(?:the\s+|their\s+)?reorder level",
        q
    ):

        filtered = [
            item for item in inventory
            if get_stock(item) <= get_reorder(item)
        ]

        return format_filtered_inventory(
            filtered,
            "MEDICINES WITH STOCK LESS THAN OR EQUAL TO REORDER LEVEL"
        )




# Strict stock below reorder level

    if re.search(
        r"(?:stock\s+(?:is\s+)?(?:strictly\s+)?less than\s+(?:the\s+|their\s+)?reorder level)"
        r"|(?:below\s+(?:the\s+|their\s+)?reorder level)"
        r"|(?:stock\s+below\s+(?:the\s+|their\s+)?reorder level)",
        q
    ):

        filtered = [
            item for item in inventory
            if get_stock(item) < get_reorder(item)
        ]

        return format_filtered_inventory(
           filtered,
           "MEDICINES WITH STOCK LESS THAN REORDER LEVEL"
       )

    # 8. Low stock medicines

    if (
        "low stock" in q
        or "restock" in q
        or "shortage" in q
        or "requiring restocking" in q
    ):

        filtered = [
            item for item in inventory
            if get_stock(item) <= get_reorder(item)
        ]

        return format_filtered_inventory(
            filtered,
            "MEDICINES REQUIRING RESTOCKING"
        )

    # List medicines currently low in stock
    if (
        "low stock" in q
        or "low-stock" in q
        or "low in stock" in q
        or "low on stock" in q
        or "restock" in q
    ) and (
       "which" in q
        or "list" in q
        or "show" in q
        or ("medicines" in q and "how many" not in q)
   ):
        low_stock_items = [
           item for item in inventory
           if get_stock(item) > 0
           and get_stock(item) <= get_reorder(item)
        ]

        return format_filtered_inventory(
          low_stock_items,
          "MEDICINES CURRENTLY LOW IN STOCK"
       )


        # Count currently low-stock medicines

    if (
        re.search(r"\b(how many|number of|count)\b", q)
        and re.search(r"\blow[\s-]*stock\b|\blow in stock\b", q)
    ):

        low_stock_items = [
            item for item in inventory
            if get_stock(item) <= get_reorder(item)
        ]

        return (
            f"There are {len(low_stock_items)} medicines "
            f"currently low in stock."
        )


        # Total available stock quantity

    if (
        re.search(r"\b(how many|total|overall)\b", q)
        and re.search(
            r"\b(total units|units of medicine|stock quantity|"
            r"available units|available stock units|total available stock)\b",
            q
        )
        and re.search(r"\b(pharmacy|medicine|inventory|stock)\b", q)
    ):

        total_stock = sum(
            get_stock(item) for item in inventory
        )

        return (
            f"The pharmacy currently has "
            f"{total_stock} units of available medicine stock."
        )
        # Generic inventory filters must run before medicine resolution.

    # ALL MEDICINES WITH CURRENT STOCK
    if (
        "all medicines" in q
        and any(word in q for word in [
            "stock", "inventory", "quantity"
        ])
        and not re.search(
            r"\b(zero stock|no stock|out of stock|out-of-stock|zero)\b",
            q
        )
    ):
        return format_filtered_inventory(
            inventory,
            "CURRENT STOCK OF ALL MEDICINES"
        )

    # ZERO STOCK / OUT OF STOCK
    if (
        re.search(r"\b(zero stock|no stock|out of stock|out-of-stock)\b", q)
        or (
            re.search(r"\bzero\b", q)
            and re.search(r"\b(stock|quantity|units)\b", q)
        )
    ) and any(word in q for word in ["show", "list", "which", "medicines"]):

        filtered = [
            item for item in inventory
            if get_stock(item) <= 0
        ]

        return format_filtered_inventory(
            filtered,
            "MEDICINES WITH ZERO STOCK"
        )

    # STOCK BELOW REORDER LEVEL
    if (
        re.search(r"\b(below|under)\s+(?:the\s+)?reorder level\b", q)
        or re.search(r"\bstock\s+(?:is\s+)?below\s+(?:the\s+)?reorder level\b", q)
    ):

        filtered = [
            item for item in inventory
            if get_stock(item) < get_reorder(item)
        ]

        return format_filtered_inventory(
            filtered,
            "MEDICINES WITH STOCK BELOW REORDER LEVEL"
        )

    # STOCK SORTING
    if (
        "sort" in q
        or "sorted" in q
        or "ascending" in q
        or "descending" in q
        or "lowest to highest" in q
        or "highest to lowest" in q
    ) and "stock" in q:

        descending = (
            "highest to lowest" in q
            or "descending" in q
            or "descending order" in q
        )

        sorted_inventory = sorted(
            inventory,
            key=lambda item: get_stock(item),
            reverse=descending
        )

        heading = (
            "MEDICINES SORTED BY STOCK - HIGHEST TO LOWEST"
            if descending
            else "MEDICINES SORTED BY STOCK - LOWEST TO HIGHEST"
        )

        return format_filtered_inventory(
            sorted_inventory,
            heading
        )

    # AVERAGE STOCK FILTERS
    if (
        "average stock" in q
        or "average inventory stock" in q
        or "average stock level" in q
    ) and (
        "above average" in q
        or "below average" in q
        or "greater than average" in q
        or "less than average" in q
    ):

        average_stock = (
            sum(get_stock(item) for item in inventory)
            / len(inventory)
        )

        if (
            "above average" in q
            or "greater than average" in q
        ):

            filtered = [
                item for item in inventory
                if get_stock(item) > average_stock
            ]

            heading = (
                "MEDICINES WITH STOCK ABOVE AVERAGE "
                f"({average_stock:.2f} UNITS)"
            )

        else:

            filtered = [
                item for item in inventory
                if get_stock(item) < average_stock
            ]

            heading = (
                "MEDICINES WITH STOCK BELOW AVERAGE "
                f"({average_stock:.2f} UNITS)"
            )

        return format_filtered_inventory(
            filtered,
            heading
        )


    # 9. Count medicines currently available in inventory
        # Individual medicine query
    # Handle specific medicine before generic inventory counts.

    medicine = resolve_medicine(question, inventory)

    if medicine:
        return format_medicine_response(
            medicine,
            question
        )
    # Available means stock greater than zero.
    # It includes both AVAILABLE and LOW STOCK medicines.

    if (
        re.search(r"\b(how many|number of|count|total)\b", q)
        and (
            "available in inventory" in q
            or "available in stock" in q
            or "currently available" in q
            or "medicines available" in q
        )
    ):

        available_items = [
            item for item in inventory
            if get_stock(item) > 0
        ]

        low_stock_items = [
            item for item in inventory
            if get_stock(item) > 0
            and get_stock(item) <= get_reorder(item)
        ]

        sufficient_stock_items = [
            item for item in inventory
            if get_stock(item) > get_reorder(item)
        ]

        out_of_stock_items = [
            item for item in inventory
            if get_stock(item) <= 0
        ]

        return (
            f"There are {len(available_items)} medicines "
            f"currently available in inventory.\n\n"
            f"AVAILABLE status: {len(sufficient_stock_items)} medicines\n"
            f"LOW STOCK status: {len(low_stock_items)} medicines\n"
            f"OUT OF STOCK: {len(out_of_stock_items)} medicines."
        )

    # Medicines with sufficient stock only

    if "available medicines" in q or "sufficient stock" in q:

        filtered = [
            item for item in inventory
            if get_stock(item) > get_reorder(item)
        ]

        return format_filtered_inventory(
            filtered,
            "MEDICINES WITH SUFFICIENT STOCK"
        )

        # List medicines currently out of stock
    if (
        "out of stock" in q
        or "out-of-stock" in q
    ) and (
        "which" in q
        or "list" in q
        or "show" in q
        or "medicines" in q
    ) and not re.search(r"\b(how many|number of|count|total)\b", q):

        out_of_stock_items = [
            item for item in inventory
            if get_stock(item) <= 0
        ]

        return format_filtered_inventory(
            out_of_stock_items,
            "MEDICINES CURRENTLY OUT OF STOCK"
        )



            # COUNT OUT-OF-STOCK MEDICINES

    if (
        re.search(r"\b(how many|number of|count|total)\b", q)
        and (
            "out of stock" in q
            or "out-of-stock" in q
        )
    ):

        out_of_stock_items = [
            item for item in inventory
            if get_stock(item) <= 0
        ]

        return (
            f"There are {len(out_of_stock_items)} "
            f"medicines currently out of stock."
        )



            # Count currently available medicines

    if (
        re.search(r"\b(how many|number of|count)\b", q)
        and re.search(
            r"\bavailable\s+(?:in\s+)?stock\b|\bcurrently available\b",
            q
        )
    ):

        available_items = [
            item for item in inventory
            if get_stock(item) > get_reorder(item)
        ]

        return (
            f"There are {len(available_items)} medicines "
            f"currently available in stock."
        )




    # 10. Inventory totals

    if (
        "total medicines" in q
        or "how many medicines" in q
        or "number of medicines" in q
    ):

        return (
            f"There are {len(inventory)} medicines "
            "registered in the pharmacy inventory."
        )

    if "total stock" in q or "total available stock" in q:

        total = sum(get_stock(x) for x in inventory)

        return (
            f"Total available pharmacy stock: "
            f"{display_number(total)} units."
        )

    if "active batches" in q or "total batches" in q:

        total = sum(get_batches(x) for x in inventory)

        return (
            f"The pharmacy currently has "
            f"{display_number(total)} active batches."
        )

    # 11. Inventory summary

    if (
        "inventory summary" in q
        or "inventory overview" in q
        or "complete inventory" in q
        or "full inventory" in q
        or "inventory report" in q
        or "all medicines" in q
    ):

        return format_inventory_table(inventory)

    # 12. Stock percentage

    if "percentage" in q and "stock" in q:

        total = sum(get_stock(x) for x in inventory)

        if total == 0:
            return "Total stock is zero."

        response = "MEDICINE STOCK DISTRIBUTION\n\n"

        for item in inventory:

            percentage = (
                get_stock(item) / total
            ) * 100

            response += (
                f"{get_medicine_name(item)}: "
                f"{percentage:.2f}%\n"
            )

        return response

    return None


# =========================================================
# SALES RESPONSE HELPERS
# =========================================================

def find_numeric_field(records, possible_names):

    for record in records:

        value = get_value(
            record,
            possible_names,
            None
        )

        if value is not None:

            return clean_number(value)

    return None



def fast_sales_response(question):

    # ==========================================
    # SALES TRANSACTION HISTORY AND DATE QUERIES
    # ==========================================

    q = normalize_text(question)

    transaction_keywords = [
        "sales history",
        "complete sales history",
        "sales transaction",
        "latest transaction",
        "latest sale",
        "today sales",
        "todays sales",
        "yesterday sales",
        "sales made on",
        "sales on",
        "sales by date",
        "date wise sales",
        "date-wise sales",
        "total number of sales",
        "number of sales",
        "transaction count",
        "yesterdays sales",
        "last 7 days",
        "last seven days",
        "past 7 days",
        "past seven days",
        "revenue for each transaction",
        "total revenue for each transaction",
    ]

    clean_q = q.replace("'", "").replace("â€™", "")

    is_transaction_query = any(
        keyword in clean_q for keyword in transaction_keywords
    )

    if is_transaction_query:

        try:
            transaction_data = get_live_sales_transactions()

        except Exception as e:
            print("Sales transaction error:", e)
            return "Unable to retrieve sales transaction history."

        if transaction_data is None or transaction_data.empty:
            return "No sales transactions found."

        # Normalize transaction dates
        transaction_data["sale_date"] = pd.to_datetime(
            transaction_data["sale_date"]
        )

        # Count distinct sales, not detail rows
        transaction_count = transaction_data["sale_id"].nunique()

        # Total transaction history

        if (
            "total number of sales" in q
            or "number of sales" in q
            or "transaction count" in q
            or "how many sales transactions" in q
            or "how many transactions" in q
            or "how many total sales transactions" in q
        ):

            return (
                "TOTAL SALES TRANSACTIONS\n\n"
                f"Total Transactions: {transaction_count}"
            )

        # Latest transaction
        if "latest" in q:
            latest = transaction_data[
                transaction_data["sale_id"]
                == transaction_data["sale_id"].max()
            ]

            first = latest.iloc[0]

            response = (
                "LATEST SALES TRANSACTION\n\n"
                f"Sale ID: {first['sale_id']}\n"
                f"Date: {first['sale_date']}\n"
                f"Total Amount: â‚¹{first['total_amount']:.2f}\n"
                "Items:\n"
            )

            for _, row in latest.iterrows():
                response += (
                    f"- {row['medicine_name']}: "
                    f"{row['quantity_sold']} units\n"
                )

            return response

        # Today's and yesterday's sales
        today = pd.Timestamp.now().normalize()

        clean_q = q.replace("'", "").replace("â€™", "")

        if "yesterday" in clean_q:
            target_date = today - pd.Timedelta(days=1)

        elif "today" in clean_q:
            target_date = today

        else:
            target_date = None


        # Extract explicit date from the question
        if target_date is None:

            date_patterns = [
                r"\b\d{1,2}\s+[A-Za-z]+\s+\d{4}\b",
                r"\b\d{4}-\d{2}-\d{2}\b",
                r"\b\d{1,2}-\d{1,2}-\d{4}\b",
                r"\b\d{1,2}/\d{1,2}/\d{4}\b"
            ]

            for pattern in date_patterns:

                match = re.search(pattern, question)

                if match:
                    parsed_date = pd.to_datetime(
                        match.group(0),
                        dayfirst=True,
                        errors="coerce"
                    )

                    if pd.notna(parsed_date):
                        target_date = parsed_date.normalize()
                        break

        # Generate date-wise sales report
        if target_date is not None:

            daily = transaction_data[
                transaction_data["sale_date"].dt.normalize()
                == target_date
            ]

            if daily.empty:
                return (
                    "NO SALES FOUND\n\n"
                    f"No sales transactions found for "
                    f"{target_date.strftime('%d %B %Y')}."
                )

            daily_count = daily["sale_id"].nunique()

            daily_revenue = (
                daily.groupby("sale_id")["total_amount"].first().sum()
            )

            response = (
                "DATE-WISE SALES REPORT\n\n"
                f"Date: {target_date.strftime('%d %B %Y')}\n"
                f"Transactions: {daily_count}\n"
                f"Total Revenue: â‚¹{daily_revenue:.2f}\n\n"
                "TRANSACTION DETAILS\n"
            )

            for sale_id, group in daily.groupby("sale_id", sort=False):

                first = group.iloc[0]

                response += (
                    f"\nSale ID: {sale_id}\n"
                    f"Time: {first['sale_date'].strftime('%H:%M:%S')}\n"
                    f"Amount: â‚¹{first['total_amount']:.2f}\n"
                )

                for _, row in group.iterrows():
                    response += (
                        f"- {row['medicine_name']}: "
                        f"{row['quantity_sold']} units\n"
                    )

            return response

                        # Generic date-wise sales summary
        if (
            "sales by date" in clean_q
            or "date wise sales" in clean_q
            or "date-wise sales" in clean_q
        ):

            # Keep exactly one row per sales transaction
            transaction_summary = (
                transaction_data
                .sort_values("sale_date")
                .drop_duplicates(subset="sale_id")
                .copy()
            )

            transaction_summary["sale_day"] = (
                transaction_summary["sale_date"].dt.normalize()
            )

            daily_summary = (
                transaction_summary.groupby("sale_day")
                .agg(
                    transactions=("sale_id", "nunique"),
                    total_revenue=("total_amount", "sum")
                )
                .reset_index()
                .sort_values("sale_day", ascending=False)
            )

            response = "DATE-WISE SALES SUMMARY\n\n"

            for _, row in daily_summary.iterrows():
                response += (
                    f"Date: {row['sale_day'].strftime('%d %B %Y')}\n"
                    f"Transactions: {int(row['transactions'])}\n"
                    f"Total Revenue: â‚¹{row['total_revenue']:.2f}\n\n"
                )

            return response

        # Last 7 days sales history
        if (
            "last 7 days" in q
            or "last seven days" in q
            or "past 7 days" in q
            or "past seven days" in q
        ):

            today = pd.Timestamp.now().normalize()
            start_date = today - pd.Timedelta(days=6)

            recent_sales = transaction_data[
                transaction_data["sale_date"].dt.normalize().between(
                    start_date,
                    today
                )
            ]

            if recent_sales.empty:
                return "No sales transactions found in the last 7 days."

            recent_count = recent_sales["sale_id"].nunique()

            response = (
                "SALES HISTORY - LAST 7 DAYS\n\n"
                f"Period: {start_date.strftime('%d %B %Y')} "
                f"to {today.strftime('%d %B %Y')}\n"
                f"Total Transactions: {recent_count}\n\n"
            )

            for sale_id, group in recent_sales.groupby(
                "sale_id", sort=False
            ):

                first = group.iloc[0]

                response += (
                    f"Sale ID: {sale_id}\n"
                    f"Date: {first['sale_date']}\n"
                    f"Amount: â‚¹{first['total_amount']:.2f}\n"
                )

                for _, row in group.iterrows():
                    response += (
                        f"- {row['medicine_name']}: "
                        f"{row['quantity_sold']} units\n"
                    )

                response += "\n"

            return response
                # Revenue for each sales transaction
        if (
            "revenue for each transaction" in q
            or "total revenue for each transaction" in q
        ):

            response = (
                "TRANSACTION-WISE SALES REVENUE\n\n"
            )

            for sale_id, group in transaction_data.groupby(
                "sale_id", sort=False
            ):

                first = group.iloc[0]

                response += (
                    f"Sale ID: {sale_id}\n"
                    f"Date: {first['sale_date']}\n"
                    f"Revenue: â‚¹{float(first['total_amount']):.2f}\n\n"
                )

            return response



        # Complete sales history
        if "history" in q or "transaction" in q:

            response = (
                "COMPLETE SALES TRANSACTION HISTORY\n\n"
                f"Total Transactions: {transaction_count}\n\n"
            )

            for sale_id, group in transaction_data.groupby(
                "sale_id", sort=False
            ):

                first = group.iloc[0]

                response += (
                    f"Sale ID: {sale_id}\n"
                    f"Date: {first['sale_date']}\n"
                    f"Amount: â‚¹{first['total_amount']:.2f}\n"
                )

                for _, row in group.iterrows():
                    response += (
                        f"- {row['medicine_name']}: "
                        f"{row['quantity_sold']} units\n"
                    )

                response += "\n"

            return response


    data = get_sales_data()

    if data is None:
        return "Unable to retrieve live sales data from SQL Server."

    q = normalize_text(question)

    # Convert data into records
    if isinstance(data, pd.DataFrame):
        records = data.to_dict(orient="records")

    elif isinstance(data, dict):
        records = [data]

    elif isinstance(data, list):
        records = data

    else:
        return "Sales data is available in an unsupported format."

    if not records:
        return "No sales records are currently available."

    # Calculate totals across ALL medicine records
    def calculate_total(field):

        values = []

        for record in records:

            value = record.get(field)

            if value is not None:
                try:
                    values.append(float(value))
                except (ValueError, TypeError):
                    continue

        if not values:
            return None

        return sum(values)

    units = calculate_total("total_quantity_sold")
    revenue = calculate_total("total_revenue")
    profit = calculate_total("estimated_gross_profit")
    cogs = calculate_total("total_cogs")

    medicine_count = len({
        str(record.get("medicine_name"))
        for record in records
        if record.get("medicine_name") is not None
    })


    # Lowest quantity sold medicine
    if (
       "lowest" in q
        or "minimum" in q
        or "least" in q
    ) and (
          "quantity" in q
           or "units" in q
    ):

        lowest = min(
           records,
           key=lambda record: float(
              record.get("total_quantity_sold", 0)
           )
        )

        return (
          "LOWEST QUANTITY SOLD MEDICINE\n\n"
          f"Medicine: {lowest.get('medicine_name')}\n"
          f"Units Sold: {display_number(lowest.get('total_quantity_sold'))}"
        )


    # Highest quantity sold medicine
    if (
        "highest" in q
        or "maximum" in q
        or "most" in q
    ) and (
           "quantity" in q
        or "units" in q
    ):

        highest = max(
          records,
          key=lambda record: float(
              record.get("total_quantity_sold", 0)
        )
    )

        return (
          "HIGHEST QUANTITY SOLD MEDICINE\n\n"
           f"Medicine: {highest.get('medicine_name')}\n"
           f"Units Sold: {display_number(highest.get('total_quantity_sold'))}"
        )


    # Medicine-specific units sold
    if (
        ("unit" in q or "quantity" in q)
        and ("sold" in q or "sale" in q)
    ):

        for record in records:

            medicine_name = record.get("medicine_name")

            if (
                medicine_name
                and normalize_text(medicine_name) in q
            ):
                return (
                    "MEDICINE-WISE UNITS SOLD\n\n"
                    f"Medicine: {medicine_name}\n"
                    f"Units Sold: {display_number(record.get('total_quantity_sold'))} units"
                )

    # Unknown medicine mentioned in the question
        if " of " in f" {q} " or " for " in f" {q} ":
            return (
                "MEDICINE NOT FOUND\n\n"
                "No sales records found for the specified medicine."
            )

    # Total units sold
    if (
        ("unit" in q or "quantity" in q)
        and ("sold" in q or "sale" in q)
    ):

    # Do not intercept combined financial summary questions
        if (
            "revenue" not in q
            and "profit" not in q
            and "margin" not in q
            and "summary" not in q
        ):

            if units is not None:
                return (
                    "TOTAL PHARMACY UNITS SOLD\n\n"
                    f"Total Units Sold: {display_number(units)} units"
                )

    # Lowest revenue medicine
    if (
        "lowest" in q
        or "minimum" in q
        or "least" in q
    ) and "revenue" in q:

        lowest = min(
          records,
          key=lambda record: float(
              record.get("total_revenue", 0)
          )
        )

        return (
          "LOWEST REVENUE MEDICINE\n\n"
          f"Medicine: {lowest.get('medicine_name')}\n"
          f"Sales Revenue: â‚¹{float(lowest.get('total_revenue', 0)):.2f}\n"
          f"Units Sold: {lowest.get('total_quantity_sold')}"
        )


        # Highest revenue medicine
    if (
        "highest" in q
        or "maximum" in q
        or "most" in q
    ) and "revenue" in q:

        highest = max(
        records,
        key=lambda record: float(
            record.get("total_revenue", 0)
            )
        )

        return (
          "HIGHEST REVENUE MEDICINE\n\n"
          f"Medicine: {highest.get('medicine_name')}\n"
          f"Sales Revenue: â‚¹{float(highest.get('total_revenue', 0)):.2f}\n"
          f"Units Sold: {highest.get('total_quantity_sold')}"
       )

        # Medicine-wise revenue and gross profit comparison
    if (
        "revenue" in q
        and "profit" in q
        and (
            "comparison" in q
            or "compare" in q
        )
    ):
        response = (
            "MEDICINE-WISE REVENUE AND PROFIT COMPARISON\n\n"
            "| Medicine | Revenue | COGS | Gross Profit | Profit Margin |\n"
            "|---|---:|---:|---:|---:|\n"
        )

        for record in records:
            medicine = record.get("medicine_name", "Unknown")
            med_revenue = float(record.get("total_revenue") or 0)
            med_cogs = float(record.get("total_cogs") or 0)
            med_profit = float(record.get("estimated_gross_profit") or 0)

            med_margin = (
                (med_profit / med_revenue) * 100
                if med_revenue > 0
                else 0
            )

            response += (
                f"| {medicine} "
                f"| Rs. {med_revenue:.2f} "
                f"| Rs. {med_cogs:.2f} "
                f"| Rs. {med_profit:.2f} "
                f"| {med_margin:.2f}% |\n"
            )

        return response

        # Gross profit for each medicine
    if (
        "gross profit" in q
        and (
            "each medicine" in q
            or "every medicine" in q
            or "all medicines" in q
        )
    ):

        response = (
            "MEDICINE-WISE GROSS PROFIT\n\n"
            "| Medicine | Gross Profit |\n"
            "|---|---:|\n"
        )

        for record in records:
            medicine = record.get("medicine_name", "Unknown")
            med_profit = float(
                record.get("estimated_gross_profit") or 0
            )

            response += (
                f"| {medicine} | Rs. {med_profit:.2f} |\n"
            )

        return response


    # Complete financial summary
    if (
        "financial summary" in q
        or (
            "revenue" in q
            and "cogs" in q
            and "profit" in q
            and "margin" in q
        )
    ):

        response = "COMPLETE PHARMACY FINANCIAL SUMMARY\n\n"

        if revenue is not None:
            response += f"Total Revenue: â‚¹{revenue:.2f}\n"

        if cogs is not None:
            response += f"Total COGS: â‚¹{cogs:.2f}\n"

        if profit is not None:
            response += f"Gross Profit: â‚¹{profit:.2f}\n"

        if revenue is not None and revenue > 0 and profit is not None:
            margin = (profit / revenue) * 100
            response += f"Gross Profit Margin: {margin:.2f}%"

        return response


        # Medicine-specific COGS
    if (
        "cogs" in q
        or "cost of goods sold" in q
        or "cost of goods" in q
    ):

        for record in records:

            medicine_name = record.get("medicine_name")

            if (
                medicine_name
                and normalize_text(medicine_name) in q
            ):
                return (
                    "MEDICINE-WISE COST OF GOODS SOLD\n\n"
                    f"Medicine: {medicine_name}\n"
                    f"COGS: â‚¹{float(record.get('total_cogs', 0)):.2f}"
                )

        if (
            "cogs for " in q
            or "cogs of " in q
            or "cost of goods sold for " in q
            or "cost of goods sold of " in q
            or "cost of goods for " in q
            or "cost of goods of " in q
        ):
            return (
                "MEDICINE NOT FOUND\n\n"
                "No sales records found for the specified medicine."
            )

    # Total Cost of Goods Sold (COGS)
    if (
        "cogs" in q
        or "cost of goods sold" in q
        or "cost of goods" in q
    ):
        if cogs is not None:
          return (
             "TOTAL COST OF GOODS SOLD\n\n"
             f"Total COGS: â‚¹{cogs:.2f}"
          )


        # Highest gross profit medicine

    if (
        ("highest" in q or "maximum" in q or "most" in q)
        and ("gross profit" in q or "profit" in q)
        ):

        highest = max(
            records,
                key=lambda record: float(
                record.get("estimated_gross_profit") or 0
            )
        )

        return (
                "HIGHEST GROSS PROFIT MEDICINE\n\n"
                f"Medicine: {highest.get('medicine_name')}\n"
                f"Estimated Gross Profit: â‚¹{float(highest.get('estimated_gross_profit') or 0):.2f}\n"
                f"Sales Revenue: â‚¹{float(highest.get('total_revenue') or 0):.2f}\n"
                f"Units Sold: {display_number(highest.get('total_quantity_sold'))}"
        )


        # Lowest gross profit medicine

    if (
        ("lowest" in q or "minimum" in q or "least" in q)
        and ("gross profit" in q or "profit" in q)
    ):

        lowest = min(
            records,
            key=lambda record: float(
                record.get("estimated_gross_profit") or 0
            )
        )

        return (
            "LOWEST GROSS PROFIT MEDICINE\n\n"
            f"Medicine: {lowest.get('medicine_name')}\n"
            f"Estimated Gross Profit: â‚¹{float(lowest.get('estimated_gross_profit') or 0):.2f}\n"
            f"Sales Revenue: â‚¹{float(lowest.get('total_revenue') or 0):.2f}\n"
            f"Units Sold: {display_number(lowest.get('total_quantity_sold'))}"
        )
        # Medicine-specific combined revenue and gross profit
    if (
        "revenue" in q
        and ("profit" in q or "gross profit" in q)
    ):

        for record in records:

            medicine_name = record.get("medicine_name")

            if (
                medicine_name
                and normalize_text(medicine_name) in q
            ):

                revenue_value = float(
                    record.get("total_revenue") or 0
                )

                profit_value = float(
                    record.get("estimated_gross_profit") or 0
                )

                return (
                    "MEDICINE-WISE SALES AND PROFIT SUMMARY\n\n"
                    f"Medicine: {medicine_name}\n"
                    f"Sales Revenue: â‚¹{revenue_value:.2f}\n"
                    f"Estimated Gross Profit: â‚¹{profit_value:.2f}"
                )




        # Combined revenue, units and gross profit question
    if (
        "revenue" in q
        and "profit" in q
    ):

        response = "TOTAL PHARMACY SALES SUMMARY\n\n"

        if revenue is not None:
            response += f"Total Sales Revenue: â‚¹{revenue:.2f}\n"

        if units is not None:
            response += f"Total Units Sold: {display_number(units)} units\n"

        if profit is not None:
            response += f"Estimated Gross Profit: â‚¹{profit:.2f}\n"

        if revenue is not None and revenue > 0 and profit is not None:
            margin = (profit / revenue) * 100
            response += f"Gross Profit Margin: {margin:.2f}%\n"

        return response


        # Medicine-specific revenue
    if "revenue" in q:

        for record in records:

            medicine_name = record.get("medicine_name")

            if (
                medicine_name
                and normalize_text(medicine_name) in q
            ):
                return (
                    "MEDICINE-WISE SALES REVENUE\n\n"
                    f"Medicine: {medicine_name}\n"
                    f"Sales Revenue: â‚¹{float(record.get('total_revenue', 0)):.2f}"
                )

        if "generated" in q or "revenue of" in q or "revenue for" in q:
            return (
                "MEDICINE NOT FOUND\n\n"
                "No sales records found for the specified medicine."
            )


    # Total sales revenue
    if "revenue" in q:

        if revenue is not None:
            return (
                "TOTAL PHARMACY SALES REVENUE\n\n"
                f"Total Sales Revenue: â‚¹{revenue:.2f}"
            )
            # Overall pharmacy gross profit margin
    if (
        "margin" in q
        and ("profit" in q or "sales" in q or "overall" in q)
    ):

        if revenue is not None and revenue > 0 and profit is not None:
            margin = (profit / revenue) * 100

            return (
                "OVERALL PHARMACY PROFIT MARGIN\n\n"
                f"Total Revenue: Rs. {revenue:.2f}\n"
                f"Gross Profit: Rs. {profit:.2f}\n"
                f"Overall Gross Profit Margin: {margin:.2f}%"
            )


            # Medicine-specific gross profit
    if "profit" in q:

        for record in records:

            medicine_name = record.get("medicine_name")

            if (
                medicine_name
                and normalize_text(medicine_name) in q
            ):
                return (
                    "MEDICINE-WISE GROSS PROFIT\n\n"
                    f"Medicine: {medicine_name}\n"
                    f"Estimated Gross Profit: â‚¹{float(record.get('estimated_gross_profit', 0)):.2f}"
                )

        if "generated by" in q or "profit of" in q or "profit for" in q:
            return (
                "MEDICINE NOT FOUND\n\n"
                "No sales records found for the specified medicine."
            )




    # Total gross profit
    if (
        "profit" in q
        and "revenue" not in q
        and "total sales" not in q
        and "summary" not in q
        and "overall" not in q
    ):

        if profit is not None:
            return (
                "TOTAL PHARMACY GROSS PROFIT\n\n"
                f"Estimated Gross Profit: â‚¹{profit:.2f}"
            )

    # Overall sales summary
    if (
        "summary" in q
        or "overall" in q
        or "total sales" in q
        or "complete sales" in q
    ):
        response = "OVERALL PHARMACY SALES SUMMARY\n\n"

        if revenue is not None:
            response += (
                f"Total Sales Revenue: â‚¹{revenue:.2f}\n"
            )

        if units is not None:
            response += (
                f"Total Units Sold: {display_number(units)} units\n"
            )

        if profit is not None:
            response += (
                f"Estimated Gross Profit: â‚¹{profit:.2f}\n"
            )
        if cogs is not None:
            response += (
                f"Total COGS: Rs. {cogs:.2f}\n"
            )

        if revenue is not None and revenue > 0 and profit is not None:
            margin = (profit / revenue) * 100
            response += (
                f"Gross Profit Margin: {margin:.2f}%\n"
            )

        response += (
            f"Total Medicines Sold: {medicine_count}"
        )

        return response


    # Medicine-specific sales details
    for record in records:

       medicine_name = str(
         record.get("medicine_name", "")
       )

       if normalize_text(medicine_name) in q:

        return (
            "MEDICINE-WISE SALES DETAILS\n\n"
            f"Medicine: {medicine_name}\n"
            f"Units Sold: {display_number(record.get('total_quantity_sold'))}\n"
            f"Sales Revenue: â‚¹{float(record.get('total_revenue', 0)):.2f}\n"
            f"Estimated Gross Profit: â‚¹{float(record.get('estimated_gross_profit', 0)):.2f}"
        )

           # Unknown medicine in complete sales details query
    if (
        "sales details" in q
        or "sales details for" in q
    ) and (
        " for " in f" {q} "
        or " of " in f" {q} "
    ):
        return (
            "MEDICINE NOT FOUND\n\n"
            "No sales records found for the specified medicine."
        )

    # Item-wise sales report
    response = "PHARMACY SALES ANALYTICS\n\n"

    columns = list(records[0].keys())

    response += "| " + " | ".join(columns) + " |\n"
    response += "|" + "|".join(["---"] * len(columns)) + "|\n"

    for record in records:

        values = [
            str(record.get(column, ""))
            for column in columns
        ]

        response += "| " + " | ".join(values) + " |\n"

    return response



# =========================================================
# FAST PURCHASE RESPONSE
# =========================================================

def fast_purchase_response(question):

    q = normalize_text(question)

    try:

        data = get_live_purchase_analytics()

        if data is None:
            return "Unable to retrieve live purchase data from SQL Server."
                # Purchase details by purchase ID

        purchase_id_match = re.search(
            r"\bpurchase\s+id\s*#?\s*(\d+)\b",
            q
        )

        if purchase_id_match:
            purchase_id = int(purchase_id_match.group(1))

            history = get_purchase_history()

            if history.empty:
                return "No purchase history found."

            history["purchase_id"] = pd.to_numeric(
                history["purchase_id"],
                errors="coerce"
            )

            matching_purchase = history[
                history["purchase_id"] == purchase_id
            ]

            if matching_purchase.empty:
                return (
                    "PURCHASE NOT FOUND\n\n"
                    f"No purchase found with ID: {purchase_id}"
                )

            return (
                f"PURCHASE DETAILS - ID {purchase_id}\n\n"
                + matching_purchase.to_string(index=False)
            )


        # Latest purchase

        if (
            "latest purchase" in q
            or "most recent purchase" in q
            or "last purchase" in q
        ):

            history = get_purchase_history()

            if history.empty:
                return "No purchase history found."

            history["purchase_date"] = pd.to_datetime(
                history["purchase_date"],
                errors="coerce"
            )

            latest_purchase = history.sort_values(
                "purchase_date",
                ascending=False
            ).head(1)

            return (
                "LATEST PURCHASE\n\n"
                + latest_purchase.to_string(index=False)
            )


        # Average purchase amount

        if (
            "average purchase amount" in q
            or "average purchase" in q
            or "avg purchase amount" in q
            or "mean purchase amount" in q
        ):

            history = get_purchase_history()

            if history.empty:
                return "No purchase history found."

            average_amount = pd.to_numeric(
                history["total_amount"],
                errors="coerce"
            ).mean()

            if pd.isna(average_amount):
                return "Unable to calculate average purchase amount."

            return (
                "AVERAGE PURCHASE AMOUNT\n\n"
                f"Average Purchase Amount: â‚¹{average_amount:.2f}"
            )


                        # Supplier-specific purchase details

        suppliers = get_supplier_purchase_analytics()

        is_supplier_history_query = (
    (
        "purchase details" in q
        or "purchase history" in q
        or "purchases from" in q
        or "purchases for" in q
    )
    and not any(
        phrase in q
        for phrase in [
            "how many purchases",
            "how many purchase",
            "number of purchases",
            "purchase count",
            "count of purchases",
            "any purchase",
            "any purchases",
            "purchase status",
            "made any purchase",
            "made any purchases"
        ]
    )
)

        if is_supplier_history_query:

            for _, supplier in suppliers.iterrows():

                supplier_name = supplier["supplier_name"]

                if normalize_text(supplier_name) in q:

                    history = get_supplier_purchase_history(
                        supplier_name
                    )

                    if history.empty:
                        return (
                            "NO PURCHASE RECORDS FOUND\n\n"
                            f"Supplier: {supplier_name}"
                        )

                    return (
                        f"PURCHASE DETAILS - {supplier_name}\n\n"
                        + history.to_string(index=False)
                    )

        if (
            re.search(r"\b(?:for|from)\b", q)
            and not re.search(
            r"\b\d{1,2}\s+[a-z]+\s+\d{4}\b"
            r"|\b\d{1,2}[/-]\d{1,2}[/-]\d{4}\b",
            q
        )
        and not any(
                   phrase in q
                   for phrase in [
            "how much have we purchased from",
            "how much did we purchase from",
            "purchase amount from",
            "amount spent on purchases from",
            "how many purchases",
            "how many purchase",
            "number of purchases",
            "purchase count",
            "count of purchases"
        ]
    )
    and "each supplier" not in q
    and "for each supplier" not in q
    and "by supplier" not in q
):
                return (
                    "SUPPLIER NOT FOUND\n\n"
                    "No purchase records found for the specified supplier."
                )


                # Supplier with minimum number of purchases

        if (
            "lowest number of purchases" in q
            or "lowest purchase count" in q
            or "minimum number of purchases" in q
            or "fewest purchases" in q
            or "minimum purchase count" in q
        ):

            suppliers = get_supplier_purchase_analytics()

            if suppliers.empty:
                return "No supplier purchase records found."

            min_count = suppliers["total_purchase_count"].min()

            lowest_suppliers = suppliers[
                suppliers["total_purchase_count"] == min_count
            ]

            response = "SUPPLIERS WITH MINIMUM PURCHASES\n\n"

            for _, record in lowest_suppliers.iterrows():
                response += (
                    f"Supplier: {record['supplier_name']}\n"
                    f"Purchase Count: {int(min_count)}\n"
                    f"Purchase Amount: â‚¹{float(record['total_purchase_amount']):.2f}\n\n"
                )

            return response.strip()


                        # Lowest purchase amount supplier

        if (
            "lowest purchase amount" in q
            or "lowest total purchase amount" in q
            or "lowest purchasing supplier" in q
            or (
                "supplier has the lowest" in q
                and "amount" in q
                and "units" not in q
                and "quantity" not in q
                and "purchase count" not in q
                and "number of purchases" not in q
            )
        ):

            suppliers = get_supplier_purchase_analytics()

            if suppliers.empty:
                return "No supplier purchase records found."

            min_amount = suppliers["total_purchase_amount"].min()

            lowest_suppliers = suppliers[
                suppliers["total_purchase_amount"] == min_amount
            ]

            response = "SUPPLIERS WITH LOWEST PURCHASE AMOUNT\n\n"

            for _, record in lowest_suppliers.iterrows():

                response += (
                    f"Supplier: {record['supplier_name']}\n"
                    f"Purchase Count: {int(record['total_purchase_count'])}\n"
                    f"Purchase Amount: â‚¹{float(min_amount):.2f}\n\n"
                )

            return response.strip()

        # Highest purchase amount supplier
        if (
            "highest purchase amount" in q
            or "highest total purchase amount" in q
            or "which supplier has the highest total purchase amount" in q
            or "highest purchasing supplier" in q
        ):

            suppliers = get_supplier_purchase_analytics()

            if suppliers.empty:
                return "No supplier purchase records found."

            top_supplier = suppliers.loc[
                suppliers["total_purchase_amount"].idxmax()
            ]

            return (
                "HIGHEST PURCHASE AMOUNT SUPPLIER\n\n"
                f"Supplier: {top_supplier['supplier_name']}\n"
                f"Purchase Count: {top_supplier['total_purchase_count']}\n"
                f"Purchase Amount: â‚¹{float(top_supplier['total_purchase_amount']):.2f}"
            )

        # Supplier with maximum number of purchases
        if (
            "highest number of purchases" in q
            or "highest purchase count" in q
            or "maximum number of purchases" in q
            or "maximum purchases" in q
            or "most purchases" in q
            or "maximum purchase count" in q
            or "maximum number of purchase" in q
        ):

            suppliers = get_supplier_purchase_analytics()

            if suppliers.empty:
                return "No supplier purchase records found."

            top_supplier = suppliers.loc[
                suppliers["total_purchase_count"].idxmax()
            ]

            return (
                "SUPPLIER WITH MAXIMUM PURCHASES\n\n"
                f"Supplier: {top_supplier['supplier_name']}\n"
                f"Purchase Count: {top_supplier['total_purchase_count']}\n"
                f"Purchase Amount: â‚¹{float(top_supplier['total_purchase_amount']):.2f}"
            )


                # Supplier-specific purchase count

        for _, supplier in suppliers.iterrows():

            supplier_name = supplier["supplier_name"]

            if (
                normalize_text(supplier_name) in q
                and (
                    "how many purchases" in q
                    or "number of purchases" in q
                    or "purchase count" in q
                    or "count of purchases" in q
                )
            ):

                return (
                    f"SUPPLIER PURCHASE COUNT\n\n"
                    f"Supplier: {supplier_name}\n"
                    f"Total Purchases: {supplier['total_purchase_count']}"
                )

                        # Unknown supplier purchase count

        if (
            (
                "how many purchases" in q
                or "how many purchase" in q
                or "purchases have been made" in q
                or "number of purchases from" in q
            )
            and re.search(r"\b(?:for|from)\b", q)
            and "each supplier" not in q
        ):

            return (
                "SUPPLIER NOT FOUND\n\n"
                "No purchase records found for the specified supplier."
            )


               # Total purchase count
        if (
            (
                "count" in q
                or "number of purchases" in q
                or "how many purchases" in q
                or "how many purchase" in q
                or "purchases have been made" in q
            )
            and "supplier" not in q
            and "expenditure" not in q
            and "purchase amount" not in q
            and "purchase cost" not in q
            and "spent" not in q
            and "summary" not in q
        ):

            return (
                "TOTAL PURCHASE COUNT\n\n"
                f"Total Purchases: {data['total_purchase_count']}"
            )

                # Supplier with highest total units purchased
        if (
            (
                ("highest" in q and ("units" in q or "quantity" in q))
                or ("most" in q and ("quantity" in q or "units" in q))
            )
            and "supplier" in q
        ):
            suppliers = get_supplier_purchase_analytics()

            if suppliers.empty:
                return "No supplier purchase records found."


            max_units = suppliers["total_units_purchased"].max()

            top_suppliers = suppliers[
                suppliers["total_units_purchased"] == max_units
            ]

            response = "SUPPLIER WITH HIGHEST UNITS PURCHASED\n\n"

            for _, record in top_suppliers.iterrows():
                response += (
                    f"Supplier: {record['supplier_name']}\n"
                    f"Total Units Purchased: {int(max_units)}\n\n"
                )

            return response.strip()


                    # Supplier with lowest total units purchased
        if (
            (
                ("lowest" in q and ("units" in q or "quantity" in q))
                or (
                    "least" in q
                    and (
                        "quantity" in q
                        or "medicines" in q
                        or "units" in q
                    )
                )
            )
            and "supplier" in q
        ):

            if suppliers.empty:
                return "No supplier purchase records found."

            min_units = suppliers["total_units_purchased"].min()

            lowest_suppliers = suppliers[
                suppliers["total_units_purchased"] == min_units
            ]

            response = "SUPPLIER WITH LOWEST UNITS PURCHASED\n\n"

            for _, record in lowest_suppliers.iterrows():
                response += (
                    f"Supplier: {record['supplier_name']}\n"
                    f"Total Units Purchased: {int(min_units)}\n\n"
                )

            return response.strip()
                # Total units purchased

        if (
            (
                "unit" in q
                or "units" in q
                or "quantity" in q
            )
            and (
                "purchas" in q
                or "bought" in q
            )
            and "supplier" not in q
            and not any(
                word in q
                for word in [
                    "highest",
                    "lowest",
                    "maximum",
                    "minimum",
                    "most",
                    "least"
                ]
            )
        ):

            return (
                "TOTAL UNITS PURCHASED\n\n"
                f"Total Units Purchased: {data['total_units_purchased']}"
            )

                # Supplier-specific purchase amount

        for _, supplier in suppliers.iterrows():

            supplier_name = supplier["supplier_name"]

            if (
                normalize_text(supplier_name) in q
                and (
                    "how much have we purchased from" in q
                    or "how much did we purchase from" in q
                    or "purchase amount from" in q
                    or "amount spent on purchases from" in q
                )
            ):

                return (
                    f"SUPPLIER PURCHASE AMOUNT\n\n"
                    f"Supplier: {supplier_name}\n"
                    f"Total Purchase Amount: â‚¹{float(supplier['total_purchase_amount']):.2f}"
                )

                    # Unknown supplier purchase amount

        if (
            "how much have we purchased from" in q
            or "how much did we purchase from" in q
            or "purchase amount from" in q
            or "amount spent on purchases from" in q
        ):

            return (
                "SUPPLIER NOT FOUND\n\n"
                "No purchase records found for the specified supplier."
            )

                        # Total purchase expenditure

        if (
            (
                "expenditure" in q
                or "total purchase amount" in q
                or "total purchase expenditure" in q
                or "total purchase cost" in q
                or "purchase cost" in q
                or "how much have we spent" in q
                or "how much did we spend" in q
            )
            and "supplier" not in q
            and "summary" not in q
        ):

            # Combined purchase count and expenditure
            if (
                "how many purchases" in q
                or "how many purchase" in q
                or "number of purchases" in q
                or "purchases have been made" in q
                or "purchase count" in q
            ):
                return (
                    "TOTAL PURCHASE SUMMARY\n\n"
                    f"Total Purchases: {data['total_purchase_count']}\n"
                    f"Total Purchase Expenditure: â‚¹{float(data['total_purchase_expenditure']):.2f}"
                )

            return (
                "TOTAL PURCHASE EXPENDITURE\n\n"
                f"Total Purchase Expenditure: â‚¹{float(data['total_purchase_expenditure']):.2f}"
            )

                # List all pharmacy suppliers

        if (
            (
                "all pharmacy suppliers" in q
                or "show all suppliers" in q
                or "list all suppliers" in q
                or "all suppliers" in q
            )
            and "history" not in q
            and "purchase records" not in q
            and "summary" not in q
            and "analytics" not in q
        ):

            suppliers = get_supplier_purchase_analytics()

            if suppliers.empty:
                return "No pharmacy suppliers found."

            response = "ALL PHARMACY SUPPLIERS\n\n"

            for index, supplier in enumerate(
                suppliers["supplier_name"].tolist(),
                start=1
            ):
                response += f"{index}. {supplier}\n"

            return response.strip()


                # Supplier-specific purchase status

        for _, supplier in suppliers.iterrows():

            supplier_name = supplier["supplier_name"]

            if (
                normalize_text(supplier_name) in q
                and (
                    "is there any purchase" in q
                    or "any purchase from" in q
                    or "has any purchase" in q
                    or "have any purchases" in q
                    or "made any purchases" in q
                    or "made any purchase" in q
                    or "have any purchase records" in q
                    or "has any purchase records" in q
                )
            ):

                count = int(supplier["total_purchase_count"])

                if count > 0:
                    status = "Purchases found."
                else:
                    status = "No purchases found."

                return (
                    f"SUPPLIER PURCHASE STATUS\n\n"
                    f"Supplier: {supplier_name}\n"
                    f"Purchase Count: {count}\n"
                    f"Purchase Status: {status}"
                )


                    # Complete supplier-wise purchase breakdown
        if (
            "supplier" in q
            and (
                "breakdown" in q
                or (
                    "purchase count" in q
                    and "amount" in q
                    and "units" in q
                )
            )
        ):

            suppliers = get_supplier_purchase_analytics()

            if suppliers.empty:
                return "No supplier purchase records found."

            response = "SUPPLIER-WISE PURCHASE BREAKDOWN\n\n"

            for _, record in suppliers.iterrows():

                response += (
                    f"Supplier: {record['supplier_name']}\n"
                    f"Purchase Count: {int(record['total_purchase_count'])}\n"
                    f"Purchase Amount: â‚¹{float(record['total_purchase_amount']):.2f}\n"
                    f"Units Purchased: {int(record['total_units_purchased'])}\n\n"
                )

            return response.strip()


                    # Supplier-wise total units purchased
        if (
            "units" in q
            and (
            "supplier" in q
            or "each supplier" in q
    )
            and "highest" not in q
            and "lowest" not in q
            and "most" not in q
            and "least" not in q
        ):

            suppliers = get_supplier_purchase_analytics()

            if suppliers.empty:
                return "No supplier purchase records found."

            response = "TOTAL UNITS PURCHASED BY SUPPLIER\n\n"

            for _, record in suppliers.iterrows():

                response += (
                    f"Supplier: {record['supplier_name']}\n"
                    f"Total Units Purchased: "
                    f"{int(record['total_units_purchased'])}\n\n"
                )

            return response.strip()

        # Supplier-wise purchase analytics
        if (
    (
        "supplier" in q
        or "supplier-wise" in q
    )
    and "history" not in q
    and "purchase records" not in q
    and "summary" not in q
    and "highest" not in q
    and "lowest" not in q
    and "most" not in q
    and "least" not in q
):
            suppliers = get_supplier_purchase_analytics()

            if suppliers.empty:
                return "No supplier purchase records found."

            response = "SUPPLIER-WISE PURCHASE ANALYTICS\n\n"

            for _, record in suppliers.iterrows():

                response += (
                    f"Supplier: {record['supplier_name']}\n"
                    f"Purchase Count: {record['total_purchase_count']}\n"
                    f"Purchase Amount: â‚¹{float(record['total_purchase_amount']):.2f}\n"
                    f"Units Purchased: {int(record['total_units_purchased'])}\n\n"
                )

            return response.strip()

                # Date-wise and date-range purchase history

        date_pattern = (
            r"\d{1,2}\s+[a-z]+\s+\d{4}"
            r"|\d{1,2}[/-]\d{1,2}[/-]\d{4}"
        )

        date_range_match = re.search(
            rf"\b({date_pattern})\s+(?:to|and)\s+({date_pattern})\b",
            q
        )

        date_match = re.search(
            rf"\b({date_pattern})\b",
            q
        )

        if (
            "purchase" in q
            and (
                "today" in q
                or "yesterday" in q
                or date_match
            )
        ):

            history = get_purchase_history()

            if history.empty:
                return "No purchase history found."

            history["purchase_date"] = pd.to_datetime(
                history["purchase_date"],
                errors="coerce"
            )

            # Date-range purchase history

            if date_range_match:

                start_date = pd.to_datetime(
                    date_range_match.group(1),
                    dayfirst=True,
                    errors="coerce"
                )

                end_date = pd.to_datetime(
                    date_range_match.group(2),
                    dayfirst=True,
                    errors="coerce"
                )

                if pd.isna(start_date) or pd.isna(end_date):
                    return "Invalid purchase date range."

                start_date = start_date.normalize()
                end_date = end_date.normalize()

                if start_date > end_date:
                    return "Invalid date range. Start date must be before end date."

                filtered_history = history[
                    history["purchase_date"].dt.normalize().between(
                        start_date,
                        end_date,
                        inclusive="both"
                    )
                ]

                if filtered_history.empty:
                    return (
                        "No purchases found between "
                        f"{start_date.strftime('%d %B %Y')} and "
                        f"{end_date.strftime('%d %B %Y')}."
                    )

                return (
                    "PURCHASE HISTORY BY DATE RANGE\n\n"
                    + filtered_history.to_string(index=False)
                )

            # Single-date purchase history

            target_date = pd.Timestamp.now().normalize()

            if date_match:

                target_date = pd.to_datetime(
                    date_match.group(1),
                    dayfirst=True,
                    errors="coerce"
                )

                if pd.isna(target_date):
                    return "Invalid purchase date."

                target_date = target_date.normalize()

            elif "yesterday" in q:
                target_date = target_date - pd.Timedelta(days=1)

            filtered_history = history[
                history["purchase_date"].dt.normalize() == target_date
            ]

            if filtered_history.empty:

                if date_match:
                    date_label = target_date.strftime("%d %B %Y")
                else:
                    date_label = (
                        "yesterday" if "yesterday" in q else "today"
                    )

                return f"No purchases found for {date_label}."

            return (
                "PURCHASE HISTORY BY DATE\n\n"
                + filtered_history.to_string(index=False)
            )
                # Purchase history grouped by supplier
        if (
            "each supplier" in q
            or "for each supplier" in q
            or "by supplier" in q
        ):

            suppliers = get_supplier_purchase_analytics()
            response = "PURCHASE HISTORY BY SUPPLIER\n\n"
            if suppliers.empty:
               return "No supplier purchase records found."

            for _, supplier in suppliers.iterrows():

                name = supplier["supplier_name"]
                count = int(supplier["total_purchase_count"])

                response += f"Supplier: {name}\n"

                if count == 0:
                    response += "No purchase records found.\n\n"
                    continue

                supplier_history = get_supplier_purchase_history(name)

                response += (
                    supplier_history.to_string(index=False)
                    + "\n\n"
                )

            return response.strip()
        if (
            "history" in q
            or "purchase records" in q
        ):
            history = get_purchase_history()


            if history.empty:
                return "No purchase history found."

            return (
                "COMPLETE PURCHASE HISTORY\n\n"
                + history.to_string(index=False)
            )

        # Default purchase summary
        return (
            "PHARMACY PURCHASE SUMMARY\n\n"
            f"Total Purchase Count: {data['total_purchase_count']}\n"
            f"Total Purchase Expenditure: â‚¹{data['total_purchase_expenditure']:.2f}\n"
            f"Total Units Purchased: {data['total_units_purchased']}"
        )

    except Exception as e:

        return f"Purchase analytics error: {str(e)}"

# =========================================================
# RAG RESPONSE
# =========================================================

def rag_response(question):

    if not OLLAMA_AVAILABLE or llm is None:

        return (
            "The local AI model is currently unavailable. "
            "Please check whether Ollama is running."
        )

    try:

        documents = []

        if vector_store is not None:

            documents = vector_store.similarity_search(
                question,
                k=3
            )

        retrieved_context = "\n\n".join(
            document.page_content
            for document in documents
        )

        inventory = get_inventory()

        inventory_context = ""

        if inventory:

            inventory_context = format_inventory_table(
                inventory
            )

        sales_data = get_sales_data()

        sales_context = str(sales_data)

        conversation_context = get_conversation_context()

        prompt = f"""
You are PharmaPulse AI, an intelligent pharmacy
management and inventory assistant.

PROJECT KNOWLEDGE:
{PROJECT_KNOWLEDGE}

RETRIEVED KNOWLEDGE:
{retrieved_context}

LIVE INVENTORY DATA:
{inventory_context}

LIVE SALES DATA:
{sales_context}

PREVIOUS CONVERSATION:
{conversation_context}

USER QUESTION:
{question}

STRICT RULES:

1. Answer only what the user asks.
2. Do not invent inventory or sales values.
3. For live SQL values, use the supplied live data.
4. If information is unavailable, clearly say so.
5. Do not claim unimplemented features are available.
6. Mention that forecasting uses synthetic sales data
   when the user asks about forecast reliability.
7. Keep answers clear, concise and professional.
8. Do not provide medical diagnosis or prescribe medicines.
9. Do not confuse stock quantity with reorder level.

Answer:
"""

        result = llm.invoke(prompt)

        answer = getattr(
            result,
            "content",
            str(result)
        )

        return str(answer).strip()

    except Exception as e:

        return (
            "RAG assistant encountered an error: "
            f"{str(e)}"
        )



# =========================================================
# COMPLETE PHARMACY BUSINESS REPORT
# =========================================================

def fast_complete_business_report():

    try:

        # 1. LIVE INVENTORY DATA
        inventory = get_inventory()

        if not inventory:
            return "Unable to retrieve live inventory data."

        total_medicines = len(inventory)

        total_stock = sum(
            get_stock(item) for item in inventory
        )

        total_batches = sum(
            get_batches(item) for item in inventory
        )

        available_medicines = sum(
            1 for item in inventory
            if get_stock(item) > get_reorder(item)
        )

        low_stock_medicines = sum(
            1 for item in inventory
            if 0 < get_stock(item) <= get_reorder(item)
        )

        out_of_stock_medicines = sum(
            1 for item in inventory
            if get_stock(item) <= 0
        )

        # 2. LIVE SALES DATA
        sales_data = get_sales_data()

        if isinstance(sales_data, pd.DataFrame):
            sales_records = sales_data.to_dict(
                orient="records"
            )
        elif isinstance(sales_data, dict):
            sales_records = [sales_data]
        elif isinstance(sales_data, list):
            sales_records = sales_data
        else:
            return "Unable to process live sales data."

        def total_sales_field(field):

            total = 0.0

            for record in sales_records:

                value = record.get(field, 0)

                if value is not None:
                    total += float(value)

            return total

        total_revenue = total_sales_field(
            "total_revenue"
        )

        total_cogs = total_sales_field(
            "total_cogs"
        )

        gross_profit = total_sales_field(
            "estimated_gross_profit"
        )

        total_units_sold = total_sales_field(
            "total_quantity_sold"
        )

        gross_profit_margin = (
            (gross_profit / total_revenue) * 100
            if total_revenue > 0 else 0
        )

        # 3. LIVE PURCHASE DATA
        purchase_data = get_live_purchase_analytics()

        if purchase_data is None:
            return "Unable to retrieve live purchase data."

        total_purchases = purchase_data[
            "total_purchase_count"
        ]

        purchase_expenditure = purchase_data[
            "total_purchase_expenditure"
        ]

        total_units_purchased = purchase_data[
            "total_units_purchased"
        ]


    # 4. PROFESSIONAL BUSINESS REPORT

        report = (
        "â•”â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•—\n"
        "              PHARMAPULSE AI\n"
        "       COMPLETE PHARMACY BUSINESS REPORT\n"
        "â•šâ•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•\n\n"

        "ðŸ“¦ 1. INVENTORY OVERVIEW\n"
        "â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€\n"
        f"Total Medicines        : {total_medicines:,}\n"
        f"Active Batches         : {total_batches:,.0f}\n"
        f"Total Stock Units      : {total_stock:,.0f}\n"
        f"Available Medicines    : {available_medicines:,}\n"
        f"Low Stock Medicines    : {low_stock_medicines:,}\n"
        f"Out of Stock Medicines : {out_of_stock_medicines:,}\n\n"

        "ðŸ’° 2. SALES PERFORMANCE\n"
        "â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€\n"
        f"Total Revenue          : â‚¹{total_revenue:,.2f}\n"
        f"Total Units Sold       : {total_units_sold:,.0f}\n"
        f"Cost of Goods Sold     : â‚¹{total_cogs:,.2f}\n"
        f"Gross Profit           : â‚¹{gross_profit:,.2f}\n"
        f"Gross Profit Margin    : {gross_profit_margin:.2f}%\n\n"

        "ðŸ›’ 3. PURCHASE OVERVIEW\n"
        "â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€\n"
        f"Total Purchases        : {total_purchases:,}\n"
        f"Purchase Expenditure   : â‚¹{purchase_expenditure:,.2f}\n"
        f"Units Purchased        : {total_units_purchased:,}\n\n"

        "ðŸ“Š 4. FINANCIAL SUMMARY\n"
        "â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•\n"
        f"Sales Revenue          : â‚¹{total_revenue:,.2f}\n"
        f"Cost of Goods Sold     : â‚¹{total_cogs:,.2f}\n"
        f"Gross Profit           : â‚¹{gross_profit:,.2f}\n"
        f"Purchase Expenditure   : â‚¹{purchase_expenditure:,.2f}\n"
        "â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•\n\n"

        "Report generated using live pharmacy data.\n"
        "PharmaPulse AI | Smart Pharmacy Intelligence"
        )

        return report



    except Exception as e:

        return (
            f"Complete business report error: {str(e)}"
        )


# =========================================================
# MAIN PHARMACY ASSISTANT
# =========================================================

def ask_pharmacy_assistant(question):

    try:

        question = str(question).strip()

        if not question:

            return "Please enter a question."

        response = None



        # Purchase questions FIRST

        if is_purchase_question(question):

            response = fast_purchase_response(question)

            if response is not None:

                save_to_memory(question, response)

                return response



        # Complete Pharmacy Business Report FIRST

        q = normalize_text(question)

        if (
            "complete pharmacy business report" in q
            or "complete business report" in q
            or "overall pharmacy report" in q
            or "complete pharmacy report" in q
            or "complete business summary" in q
):
            response = fast_complete_business_report()
            save_to_memory(question, response)
            return response



                # Individual Medicine Batch Details FIRST

        batch_response = fast_medicine_batch_response(question)

        if batch_response is not None:

            save_to_memory(question, batch_response)

            return batch_response


        # General Expiry Monitoring

        expiry_response = fast_expiring_batches_response(question)

        if expiry_response is not None:

            save_to_memory(question, expiry_response)

            return expiry_response




                # Sales questions FIRST
        # Prevent medicine-related sales queries from going to inventory.

        if is_sales_question(question):

            response = fast_sales_response(question)

            if response is not None:

                save_to_memory(question, response)

                return response


        # Demand forecast questions

        q = normalize_text(question)

        forecast_keywords = [
            "demand forecast",
            "demand prediction",
            "predicted demand",
            "forecasted demand",
            "expected demand",
            "7 day forecast",
            "seven day forecast"
        ]

        if any(keyword in q for keyword in forecast_keywords):

            response = get_demand_forecast_response(question)

            save_to_memory(question, response)

            return response



        # Smart replenishment questions

        q = normalize_text(question)

        replenishment_keywords = [
            "smart replenishment",
            "replenishment suggestion",
            "replenishment recommendations",
            "suggested reorder",
            "reorder suggestions",
            "suggest reorder",
            "how much should we reorder",
            "what should we reorder"
        ]

        if any(keyword in q for keyword in replenishment_keywords):

            response = get_smart_replenishment_response()

            save_to_memory(question, response)

            return response


        # Inventory management recommendations

        q = normalize_text(question)

        inventory_recommendation_keywords = [
            "inventory management recommendations",
            "inventory management recommendation",
            "inventory recommendations",
            "inventory recommendation",
            "manage inventory",
            "inventory management advice"
        ]

        if any(
            keyword in q
            for keyword in inventory_recommendation_keywords
        ):

            response = get_inventory_recommendations()

            save_to_memory(question, response)

            return response




        # Inventory questions SECOND

        if is_inventory_question(question):

            response = fast_inventory_response(question)

            if response is not None:

                save_to_memory(question, response)

                return response


        # General questions use RAG

        response = rag_response(question)

        if response:

            save_to_memory(question, response)

            return response

        return (
            "I could not generate a response. "
            "Please try rephrasing your question."
        )

    except Exception as e:

        return (
            "Error while processing your question: "
            f"{str(e)}"
        )
