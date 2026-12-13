
from langchain_ollama import OllamaEmbeddings
from langchain_community.vectorstores import FAISS


# Load embedding model
embeddings = OllamaEmbeddings(
    model="nomic-embed-text"
)

# Load existing FAISS database
vector_store = FAISS.load_local(
    "ai_assistant/vector_store/pharmacy_index",
    embeddings,
    allow_dangerous_deserialization=True
)

# Ask a natural-language question
question = "Which medicines have low stock?"

print("\nQuestion:", question)

# Search relevant documents
results = vector_store.similarity_search(
    question,
    k=5
)

print("\nRetrieved Pharmacy Information:\n")

for index, document in enumerate(results, start=1):

    print(f"\nResult {index}")
    print("-" * 40)

    print(document.page_content)

    print("Source:", document.metadata.get("source"))


print("\nSemantic search test completed!")
