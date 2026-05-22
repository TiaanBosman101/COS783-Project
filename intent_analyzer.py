

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from typing import List, Optional, Protocol

import requests
from sentence_transformers import SentenceTransformer, util

# ========== Output data wrapper ==========

@dataclass
class ExpandedTerm:
    """A single expansion term with its similarity score and rank."""
    term: str
    score: float    # cosine similarity to original keyword (0.0 - 1.0)
    rank: int       # final rank (1 = most relevant)
    source: str     # 'original' or 'llm'


class LLMBackend(Protocol):
    def generate(self, prompt: str) -> str: ...


class OllamaBackend:
    def __init__(self, model: str = "llama3.2",
                 host: str = "http://localhost:11434",
                 temperature: float = 0.3):
        self.model = model
        self.host = host
        self.temperature = temperature

    def generate(self, prompt: str) -> str:
        resp = requests.post(
            f"{self.host}/api/generate",
            json={
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": self.temperature},
            },
            timeout=120,
        )
        resp.raise_for_status()
        return resp.json()["response"]


# =========== Context Prompt ============

EXPANSION_PROMPT = """\
You are assisting a digital forensics investigator who is searching through
documents (PDFs, Word documents, plain text files) and their metadata for a
keyword.

The investigator's keyword is: "{keyword}"
{context_block}

Generate related terms, synonyms, and concepts that should ALSO be searched
to find relevant documents. Consider:
    - Direct synonyms and near-synonyms
    - Common abbreviations and acronyms
    - Alternative spellings and common misspellings
    - Domain-specific terminology
    - Related entities, actions, or concepts that frequently co-occur
    - Both formal and informal / slang variants

Return ONLY a JSON array of strings. No markdown fences, no commentary.
Include 15-25 entries. Do NOT include the original keyword itself.
"""

def _build_prompt(keyword: str, context: Optional[str] = None) -> str:
    if context:
        ctx_block = f'Additional context from the investigator: "{context}"'
    else:
        ctx_block = ""
    return EXPANSION_PROMPT.format(keyword=keyword, context_block=ctx_block)


# =========== JSON extraction (LLMs sometimes wrap output in markdown despite the prompt)

def _extract_json_list(text: str) -> List[str]:
    """Pull the first JSON array of strings out of arbitrary LLM output."""
    cleaned = re.sub(r"```(?:json)?", "", text).replace("```", "")
    match = re.search(r"\[.*?\]", cleaned, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON array found in LLM output:\n{text}")
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Malformed JSON in LLM output: {exc}\n---\n{text}"
        ) from exc
    if not isinstance(data, list) or not all(isinstance(x, str) for x in data):
        raise ValueError(f"Expected a list of strings, got: {type(data)}")
    return [s.strip() for s in data if s.strip()]


# ========== Analyzer ==========

class IntentAnalyzer:

    def __init__(self,
                 llm: LLMBackend,
                 embedding_model: str = "all-MiniLM-L6-v2",
                 min_score: float = 0.2):
        self.llm = llm
        self.embedder = SentenceTransformer(embedding_model)
        self.min_score = min_score

    def analyze(self,
                keyword: str,
                context: Optional[str] = None,
                top_k: Optional[int] = None) -> List[ExpandedTerm]:
      
        if not keyword or not keyword.strip():
            raise ValueError("keyword must be a non-empty string")
        keyword = keyword.strip()

        # 1. Ask the LLM for candidate expansions
        prompt = _build_prompt(keyword, context)
        raw = self.llm.generate(prompt)
        candidates = _extract_json_list(raw)

        # Deduplicate and drop the original keyword
        seen = {keyword.lower()}
        unique: List[str] = []
        for c in candidates:
            key = c.lower()
            if key and key not in seen:
                seen.add(key)
                unique.append(c)

        # Result always starts with the original keyword at rank 1
        results = [ExpandedTerm(term=keyword, score=1.0,
                                rank=1, source="original")]

        if not unique:
            return results

        # 2. Embed and score
        embeddings = self.embedder.encode(
            [keyword] + unique, convert_to_tensor=True,
        )
        keyword_emb, candidate_embs = embeddings[0], embeddings[1:]
        scores = util.cos_sim(keyword_emb, candidate_embs)[0].tolist()

        # 3. Filter, sort, rank
        scored = [
            (term, float(score))
            for term, score in zip(unique, scores)
            if score >= self.min_score
        ]
        scored.sort(key=lambda x: x[1], reverse=True)

        if top_k is not None:
            scored = scored[:top_k]

        for i, (term, score) in enumerate(scored, start=2):
            results.append(ExpandedTerm(
                term=term,
                score=round(score, 4),
                rank=i,
                source="llm",
            ))
        return results

    @staticmethod
    def to_dict(results: List[ExpandedTerm]) -> List[dict]:
        """Convert results to plain dicts (useful when calling search APIs)."""
        return [asdict(r) for r in results]

# ========== Demo ==========

if __name__ == "__main__":
    backend: LLMBackend = OllamaBackend(model="llama3.2")

    analyzer = IntentAnalyzer(llm=backend)

    test_cases = [
        ("money laundering", None),
        ("hacking", "investigation involves a corporate data breach"),
        ("embezzlement", None),
    ]

    for keyword, context in test_cases:
        print(f"\n=== Expansions for {keyword!r} "
              f"{'(context: ' + context + ')' if context else ''} ===")
        results = analyzer.analyze(keyword, context=context, top_k=15)
        for r in results:
            print(f"  {r.rank:>2}. [{r.score:.3f}] {r.term:<35} ({r.source})")