# LM Setup (Ollama)

## 1) Install Ollama

### Windows
```
irm https://ollama.com/install.ps1 | iex
```

### Linux / Mac
```
curl -fsSL https://ollama.com/install.sh | sh
```

## 2) Pull a local model
```
ollama pull llama3.2
```

## 3) Start Ollama server
```
ollama serve
```

## 4) Install Python dependencies

### Windows
```
.venv\Scripts\activate
```

### Linux / Mac
```
source .venv/bin/activate
```

```
pip install -r requirements.txt
```

## 5) Use in the app
Run:
```
python app.py
```

Then in the web UI:
1. Upload documents
2. Run semantic search
3. Ask LM follow-up questions using "Ask language model"

The LM is only given each document's metadata + extracted keywords (not full stored text).


