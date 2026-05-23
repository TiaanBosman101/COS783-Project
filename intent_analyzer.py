

"""Simple local demo for the current flow:
1) Semantic search over extracted keywords
2) LM reasoning over metadata + keywords for matched documents
"""
from document_repository import DocumentRepository
from lm_assistant import DocumentLMAssistant
from semantic_search import SemanticSearchEngine


if __name__ == "__main__":
    query = "usb"
    question = "Which matched document talks about mounting from a USB?"

    search_engine = SemanticSearchEngine("extractions", "uploads")
    search_results = search_engine.search(query, top_k=5)

    repository = DocumentRepository("extractions", "uploads")
    docs = repository.load_documents()

    assistant = DocumentLMAssistant(model="llama3.2")
    answer = assistant.ask(
        question=question,
        documents=docs,
        search_query=query,
        search_results=search_results,
    )

    print(f"Search query: {query}")
    print("Semantic matches:")
    for result in search_results:
        print(
            f"  - {result['file_name']} "
            f"({result['group_name']}, {result['score']:.3f})"
        )
    print("\nLM answer:")
    print(answer)