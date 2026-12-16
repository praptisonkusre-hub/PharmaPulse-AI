
from langchain_ollama import ChatOllama, OllamaEmbeddings

# 1. Connect to local LLM
llm = ChatOllama(
    model="qwen2.5:1.5b",
    temperature=0
)

# 2. Connect to embedding model
embeddings = OllamaEmbeddings(
    model="nomic-embed-text"
)

# 3. Test LLM
print("\nTesting Qwen LLM...")

response = llm.invoke(
    "Explain pharmacy inventory management in 3 simple points."
)

print("\nLLM Response:")
print(response.content)

# 4. Test Embedding Model
print("\nTesting Nomic Embeddings...")

vector = embeddings.embed_query(
    "Pharmacy inventory and medicine stock management"
)

print("Embedding test successful!")
print("Vector dimensions:", len(vector))
print("\nBoth models are working!")
