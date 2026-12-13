
from langchain_chroma import Chroma
from langchain_ollama import OllamaEmbeddings
from langchain_core.documents import Document

print("\nPHARMAPULSE AI - CHROMA TEST\n")

try:
    # Initialize Ollama embeddings
    embeddings = OllamaEmbeddings(
        model="nomic-embed-text"
    )

    # Sample pharmacy documents
    documents = [
        Document(
            page_content="Paracetamol currently has 345 units in stock.",
            metadata={"medicine": "Paracetamol"}
        ),
        Document(
            page_content="Amoxicillin currently has 50 units in stock.",
            metadata={"medicine": "Amoxicillin"}
        )
    ]

    # Create a temporary Chroma vector store
    vector_store = Chroma.from_documents(
        documents=documents,
        embedding=embeddings,
        collection_name="pharmapulse_test"
    )

    # Test similarity search
    results = vector_store.similarity_search(
        "What is the stock of Amoxicillin?",
        k=1
    )

    print("Chroma connection: SUCCESS")
    print("Ollama embeddings: SUCCESS")
    print("\nRetrieved document:\n")

    for document in results:
        print(document.page_content)
        print("Metadata:", document.metadata)

    print("\nCHROMA TEST PASSED")

except Exception as error:
    print("\nCHROMA TEST FAILED")
    print("Error:", error)
