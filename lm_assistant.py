import json

import requests


PROMPT_TEMPLATE = """You are helping with document triage.

You can ONLY use the provided document metadata and keywords below.
Do not invent files. If evidence is weak, say so clearly.

{search_context}
User question: {question}

Documents:
{documents_json}

Date fields (ISO 8601 when present):
- metadata_modified: last edit time embedded in the file (PDF/DOCX)
- metadata_created: creation time embedded in the file
- file_mtime: last time the uploaded file was saved on disk (use when embedded dates are missing, e.g. TXT)

For questions about "last edited", "most recent", "newest", or "oldest", compare these dates across ALL listed documents and name the winner(s). Prefer metadata_modified, then file_mtime, then metadata_created.

Reply with:
1) Best matching document(s) by file_name
2) Short reason grounded in metadata/keywords/dates
3) Confidence (high/medium) dont mention anything you are not at least medium confident about
If none are relevant, explicitly answer "No relevant document found".
"""

METADATA_QUERY_HINTS = (
    'edited', 'modified', 'last', 'latest', 'newest', 'oldest',
    'recent', 'created', 'when was', 'most recent',
)


def is_metadata_query(question):
    q = (question or '').lower()
    return any(hint in q for hint in METADATA_QUERY_HINTS)


class DocumentLMAssistant:
    def __init__(self, model='llama3.2', host='http://localhost:11434', temperature=0.2):
        self.model = model
        self.host = host
        self.temperature = temperature

    def _build_search_context(self, search_query, search_results, metadata_query=False):
        if metadata_query:
            return (
                "This is a metadata/temporal question. Use ALL documents below "
                "(ordered by best available edit time, newest first). "
                "Ignore semantic relevance."
            )
        if not search_query:
            return "No semantic search filter provided."
        if not search_results:
            return f'Semantic search query was "{search_query}" but no results were found.'

        result_names = [r['file_name'] for r in search_results]
        return (
            f'Semantic search query was "{search_query}". '
            f'The following files matched: {", ".join(result_names)}. '
            "Prioritize these files unless another file is clearly better."
        )

    def _best_edit_time(self, doc):
        return doc.get('metadata_modified') or doc.get('file_mtime') or doc.get('metadata_created') or ''


    def ask(self, question, documents, search_query=None, search_results=None):
        if not question or not question.strip():
            return "Please enter a question for the language model."
        if not documents:
            return "No documents with extracted keywords are available yet."

        search_results = search_results or []
        metadata_query = is_metadata_query(question)
        docs_for_prompt = sorted(
            documents,
            key=self._best_edit_time,
            reverse=True,
        ) if metadata_query else documents

        compact_docs = []
        for doc in docs_for_prompt:
            compact_docs.append({
                'file_name': doc['file_name'],
                'group_name': doc['group_name'],
                'type': doc.get('type'),
                'size_bytes': doc.get('size_bytes'),
                'metadata_created': doc.get('metadata_created'),
                'metadata_modified': doc.get('metadata_modified'),
                'file_mtime': doc.get('file_mtime'),
                'creator_tool': doc.get('creator_tool'),
                'page_count': doc.get('page_count'),
                'keywords': doc.get('keywords', [])[:35],
            })

        prompt = PROMPT_TEMPLATE.format(
            search_context=self._build_search_context(
                search_query, search_results, metadata_query=metadata_query,
            ),
            question=question.strip(),
            documents_json=json.dumps(compact_docs, ensure_ascii=False, indent=2),
        )

        try:
            resp = requests.post(
                f'{self.host}/api/generate',
                json={
                    'model': self.model,
                    'prompt': prompt,
                    'stream': False,
                    'options': {'temperature': self.temperature},
                },
                timeout=120,
            )
            resp.raise_for_status()
            return resp.json().get('response', '').strip() or "LM returned an empty response."
        except Exception as exc:
            return f"LM request failed: {exc}"
