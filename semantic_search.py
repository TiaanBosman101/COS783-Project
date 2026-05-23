import os
import json
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

MODEL_NAME = 'all-MiniLM-L6-v2'


def load_embedding_model():
    """Load sentence-transformers model from local cache when possible."""
    try:
        return SentenceTransformer(MODEL_NAME, local_files_only=True)
    except (OSError, ValueError):
        # First run only: download once from Hugging Face, then cached locally.
        return SentenceTransformer(MODEL_NAME)


class SemanticSearchEngine:
    def __init__(self, extraction_folder, upload_folder):
        self.extraction_folder = extraction_folder
        self.upload_folder = upload_folder
        self._model = None
        self._index = None
        self._entries = []
        self._scoped_upload_id = None

    def invalidate(self):
        self._index = None
        self._entries = []
        self._scoped_upload_id = None

    @property
    def model(self):
        if self._model is None:
            self._model = load_embedding_model()
        return self._model

    def _group_name(self, upload_id):
        meta_path = os.path.join(self.upload_folder, upload_id, 'meta.json')
        if not os.path.exists(meta_path):
            return ''
        with open(meta_path, encoding='utf-8') as f:
            return json.load(f).get('name', '')

    def _load_extraction(self, upload_id, json_name):
        path = os.path.join(self.extraction_folder, upload_id, json_name)
        with open(path, encoding='utf-8') as f:
            return json.load(f)

    def load_entries(self, upload_id=None):
        entries = []
        if not os.path.exists(self.extraction_folder):
            return entries

        upload_ids = [upload_id] if upload_id else [
            e.name for e in os.scandir(self.extraction_folder) if e.is_dir()
        ]

        for uid in upload_ids:
            extraction_dir = os.path.join(self.extraction_folder, uid)
            if not os.path.isdir(extraction_dir):
                continue
            group_name = self._group_name(uid)

            for json_file in os.listdir(extraction_dir):
                if not json_file.endswith('.json'):
                    continue
                data = self._load_extraction(uid, json_file)
                phrases = data.get('keywords')
                if not phrases:
                    continue

                file_name = data.get('file_name', json_file.removesuffix('.json'))
                for phrase in phrases:
                    entries.append({
                        'upload_id': uid,
                        'group_name': group_name,
                        'file_name': file_name,
                        'phrase': phrase,
                        'file_type': data.get('type', ''),
                    })
        return entries

    def build(self, upload_id=None):
        self._scoped_upload_id = upload_id
        self._entries = self.load_entries(upload_id)
        if not self._entries:
            self._index = None
            return

        texts = [e['phrase'] for e in self._entries]
        embeddings = np.array(self.model.encode(texts), dtype=np.float32)
        faiss.normalize_L2(embeddings)

        dim = embeddings.shape[1]
        self._index = faiss.IndexFlatIP(dim)
        self._index.add(embeddings)

    def search(self, query, top_k=10, upload_id=None, min_score=0.25):
        if upload_id != self._scoped_upload_id or self._index is None:
            self.build(upload_id)

        query = query.strip()
        if not query or not self._entries or self._index is None:
            return []

        query_embedding = np.array(self.model.encode([query]), dtype=np.float32)
        faiss.normalize_L2(query_embedding)

        k = min(max(top_k * 3, top_k), len(self._entries))
        scores, indices = self._index.search(query_embedding, k)

        by_file = {}
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or score < min_score:
                continue
            entry = self._entries[idx]
            key = (entry['upload_id'], entry['file_name'])
            current = by_file.get(key)
            if current is None or score > current['score']:
                by_file[key] = {
                    'upload_id': entry['upload_id'],
                    'group_name': entry['group_name'] or 'Untitled',
                    'file_name': entry['file_name'],
                    'file_type': entry['file_type'],
                    'matched_phrase': entry['phrase'],
                    'score': float(score),
                }

        results = sorted(by_file.values(), key=lambda r: r['score'], reverse=True)
        return results[:top_k]
