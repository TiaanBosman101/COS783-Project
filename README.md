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

## Structure

```
uploads/       # raw uploaded files, grouped by UUID
extractions/   # extracted metadata + text per file, grouped by UUID
template/      # HTML templates
```
