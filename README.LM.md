# Install Ollama (LLM manager)

#### Windows:
```
irm https://ollama.com/install.ps1 | iex
```

#### Unix (Linux & Mac):
```
curl -fsSL https://ollama.com/install.sh | sh
```

Then download the llama3.2 model
```
ollama pull llama3.2
```

Initialize local server
```
ollama serve
```

# Install python dependencies (I updated requirements.txt)

### Set dir

#### Windows:
```
.venv/bin/activate
```

#### Unix (Linux & Mac):

```
source .venv/bin/activate
```
### Install dependencies:
```
pip install -r requirements.txt
```

# There is a demo prepared

```
python intent_analyzer.py
```


