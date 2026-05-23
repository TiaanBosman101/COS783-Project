# main flask app - handles all the routing and file upload logic
# basically the entry point for the whole thing

import os
import uuid
import json
from flask import Flask, request, render_template, redirect, url_for
from werkzeug.utils import secure_filename
import extractor
from document_repository import DocumentRepository
from lm_assistant import DocumentLMAssistant, is_metadata_query
from semantic_search import SemanticSearchEngine

app = Flask(__name__, template_folder='template')

# where we store the raw files and the extracted metadata seperately
# keeping them apart makes it easier to work with downstream
BASE_UPLOAD_FOLDER = 'uploads'
BASE_EXTRACTION_FOLDER = 'extractions'
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'docx', 'doc'}

app.config['UPLOAD_FOLDER'] = BASE_UPLOAD_FOLDER
app.config['EXTRACTION_FOLDER'] = BASE_EXTRACTION_FOLDER

search_engine = SemanticSearchEngine(BASE_EXTRACTION_FOLDER, BASE_UPLOAD_FOLDER)
doc_repo = DocumentRepository(BASE_EXTRACTION_FOLDER, BASE_UPLOAD_FOLDER)
lm_assistant = DocumentLMAssistant()

# Cleanup/migrate legacy extraction files once at startup.
doc_repo.scrub_text_content()


def render_home(query='', scope='', results=None, lm_question='', lm_response=''):
    return render_template(
        'index.html',
        upload_id=str(uuid.uuid4()),
        groups=load_groups(),
        query=query,
        scope=scope or '',
        results=results or [],
        lm_question=lm_question,
        lm_response=lm_response,
    )

def allowed_file(filename):
    # checks if extension matches the allowed ones
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def load_groups():
    # reads all the upload folders and builds a list of groups to show on the UI
    # each group is identified by its uuid folder name
    folder = app.config['UPLOAD_FOLDER']
    if not os.path.exists(folder):
        return []
    groups = []
    for entry in os.scandir(folder):
        if not entry.is_dir():
            continue
        meta_path = os.path.join(entry.path, 'meta.json')
        if not os.path.exists(meta_path):
            continue
        with open(meta_path) as f:
            meta = json.load(f)
        groups.append({
            'id': entry.name,
            'name': meta.get('name', ''),
            'count': len(meta.get('files', [])),
            'mtime': os.path.getmtime(meta_path),
        })
    # sort newest first so recent uploads appear at the top
    groups.sort(key=lambda g: g['mtime'], reverse=True)
    return groups

@app.route('/')
def index():
    query = request.args.get('q', '').strip()
    scope = request.args.get('scope', '').strip() or None
    results = search_engine.search(query, upload_id=scope) if query else []
    return render_home(query=query, scope=scope, results=results)

@app.route('/uploads/<upload_id>', methods=['POST'])
def upload_files(upload_id):
    # the upload_id comes from the hidden field in the form, generated on page load
    files = request.files.getlist('files[]')
    if not files or files[0].filename == '':
        return redirect(url_for('index'))

    upload_path = os.path.join(app.config['UPLOAD_FOLDER'], upload_id)
    extraction_path = os.path.join(app.config['EXTRACTION_FOLDER'], upload_id)
    os.makedirs(upload_path, exist_ok=True)
    os.makedirs(extraction_path, exist_ok=True)

    saved = []
    for file in files:
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filepath = os.path.join(upload_path, filename)
            file.save(filepath)
            saved.append(filename)

            # run extraction imediately after saving, one json per file
            result = extractor.extract_file(filepath)
            with open(os.path.join(extraction_path, filename + '.json'), 'w', encoding='utf-8') as f:
                json.dump(result, f, indent=2, ensure_ascii=False)

    # meta.json tracks the group name and which files belong to it
    with open(os.path.join(upload_path, 'meta.json'), 'w', encoding='utf-8') as f:
        json.dump({'name': '', 'files': saved}, f)

    search_engine.invalidate()
    doc_repo.scrub_text_content()
    return redirect(url_for('index'))

@app.route('/uploads/<upload_id>/name', methods=['POST'])
def set_name(upload_id):
    # just updates the name field in meta.json, everything else stays the same
    meta_path = os.path.join(app.config['UPLOAD_FOLDER'], upload_id, 'meta.json')
    if not os.path.exists(meta_path):
        return redirect(url_for('index'))
    with open(meta_path, encoding='utf-8') as f:
        meta = json.load(f)
    meta['name'] = request.form.get('name', '').strip()
    with open(meta_path, 'w', encoding='utf-8') as f:
        json.dump(meta, f)
    return redirect(url_for('index'))


@app.route('/uploads/<upload_id>/delete', methods=['POST'])
def delete_group(upload_id):
    meta_path = os.path.join(app.config['UPLOAD_FOLDER'], upload_id, 'meta.json')
    if os.path.exists(meta_path):
        doc_repo.delete_group(upload_id)
        search_engine.invalidate()
    return redirect(url_for('index'))


@app.route('/lm/ask', methods=['POST'])
def ask_lm():
    question = request.form.get('lm_question', '').strip()
    query = request.form.get('q', '').strip()
    scope = request.form.get('scope', '').strip() or None

    metadata_query = is_metadata_query(question)
    retrieval_query = query if query else (question if not metadata_query else '')
    results = (
        search_engine.search(retrieval_query, upload_id=scope, top_k=8, min_score=0.18)
        if retrieval_query else []
    )
    documents = doc_repo.load_documents(upload_id=scope)

    if results and not metadata_query:
        selected_keys = {(r['upload_id'], r['file_name']) for r in results}
        documents = [
            d for d in documents
            if (d['upload_id'], d['file_name']) in selected_keys
        ]

    lm_response = lm_assistant.ask(
        question=question,
        documents=documents,
        search_query=retrieval_query,
        search_results=results,
    )
    return render_home(
        query=query,
        scope=scope,
        results=results,
        lm_question=question,
        lm_response=lm_response,
    )

if __name__ == '__main__':
    app.run(debug=True)
