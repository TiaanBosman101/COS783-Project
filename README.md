# COS783 Project

## Setup

```bash
python -m venv .venv
.venv/Scripts/activate
pip install -r requirements.txt
```

## Run

```bash
python app.py
```

## Semantic search

On upload, each file's text is analyzed for keywords and chunks. Use the search box on the home page to find files by meaning (synonyms and paraphrases work, not only exact words).

## Structure

```
uploads/              # raw uploaded files, grouped by UUID
extractions/          # extracted metadata, text, and keywords per file
keyword_extraction.py # keyword and chunk extraction
semantic_search.py    # FAISS + sentence-transformers search
template/             # HTML templates
```
