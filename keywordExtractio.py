"""Demo script for semantic search. Run: python keywordExtractio.py"""
from semantic_search import SemanticSearchEngine

engine = SemanticSearchEngine('extractions', 'uploads')
engine.build()

query = 'How do systems understand user intent?'
print(f'Query: {query}\n')
print('Top semantic matches:')
for hit in engine.search(query, top_k=5):
    print(
        f"  {hit['score']:.4f} | {hit['group_name']} / {hit['file_name']} "
        f"| {hit['matched_phrase'][:80]}"
    )
