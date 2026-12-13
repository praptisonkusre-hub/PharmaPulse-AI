
import os
import pyodbc

from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings
from langchain_core.documents import Document


print("\nPHARMAPULSE AI - BUILDING CHROMA VECTOR STORE\n")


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


def get_database_documents():
    connection = get_connection()
    documents = []

    try:
        cursor = connection.cursor()

        # LIVE INVENTORY DATA
        cursor.execute("""
            SELECT
                medicine_id,
                medicine_name,
                category,
                reorder_level,
                available_stock,
                active_batches,
                stock_status
            FROM dbo.vw_inventory_status;
        """)

        inventory_rows = cursor.fetchall()

        for row in inventory_rows:
            content = (
                f"Medicine: {row.medicine_name}. "
                f"Medicine ID: {row.medicine_id}. "
                f"Category: {row.category}. "
                f"Available stock: {row.available_stock} units. "
                f"Reorder level: {row.reorder_level} units. "
                f"Active batches: {row.active_batches}. "
                f"Stock status: {row.stock_status}."
            )

            documents.append(
                Document(
                    page_content=content,
                    metadata={
                        "source": "live_inventory",
                        "medicine_id": str(row.medicine_id),
                        "medicine_name": str(row.medicine_name)
                    }
                )
            )

        # LIVE SALES ANALYTICS
        cursor.execute("""
            SELECT
                medicine_name,
                total_quantity_sold,
                total_revenue,
                estimated_gross_profit
            FROM dbo.vw_medicine_sales_analytics;
        """)

        sales_rows = cursor.fetchall()

        for row in sales_rows:
            content = (
                f"Sales analytics for {row.medicine_name}. "
                f"Total quantity sold: {row.total_quantity_sold}. "
                f"Total revenue: {row.total_revenue}. "
                f"Estimated gross profit: "
                f"{row.estimated_gross_profit}."
            )

            documents.append(
                Document(
                    page_content=content,
                    metadata={
                        "source": "sales_analytics",
                        "medicine_name": str(row.medicine_name)
                    }
                )
            )

    finally:
        connection.close()

    return documents


def build_chroma_store():
    documents = get_database_documents()

    if not documents:
        raise ValueError("No database documents found.")

    print(f"Database documents retrieved: {len(documents)}")

    embeddings = OllamaEmbeddings(
        model="nomic-embed-text"
    )

    store_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "chroma_store"
    )

    vector_store = Chroma.from_documents(
        documents=documents,
        embedding=embeddings,
        collection_name="pharmapulse_knowledge",
        persist_directory=store_path
    )

    print("\nCHROMA VECTOR STORE CREATED SUCCESSFULLY")
    print("Stored documents:", len(documents))
    print("Storage location:", store_path)

    # Verify retrieval
    results = vector_store.similarity_search(
        "Which medicines have low stock?",
        k=5
    )

    print("\nRETRIEVAL VERIFICATION\n")

    for document in results:
        print(document.page_content)
        print("-" * 60)


if __name__ == "__main__":
    try:
        build_chroma_store()
    except Exception as error:
        print("\nCHROMA BUILD FAILED")
        print("Error:", error)
