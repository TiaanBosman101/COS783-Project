# handles all the metadata and text extraction for uploaded files
# each file type needs slightly different logic so theres a private function per type
# the main entry point is extract_file() at the bottom

import os
import hashlib
import zipfile
import re
from datetime import datetime

from keyword_extraction import searchable_phrases


def _md5(filepath):
    # read in chunks so we dont load the whole file into memory at once
    h = hashlib.md5()
    with open(filepath, 'rb') as f:
        for chunk in iter(lambda: f.read(8192), b''):
            h.update(chunk)
    return h.hexdigest()


def _parse_pdf_date(s):
    # pdf dates are stored in a wierd format
    # we just want the first 14 chars (YYYYMMDDHHmmSS) and convert to iso
    if not s:
        return None
    if s.startswith('D:'):
        s = s[2:]
    try:
        return datetime.strptime(s[:14], '%Y%m%d%H%M%S').isoformat()
    except Exception:
        return s or None


def _extract_pdf(filepath):
    # pymupdf gives us the metadata dict and lets us pull text page by page
    # creator is the app that made the original doc, producer is what made the pdf
    import pymupdf as fitz
    doc = fitz.open(filepath)
    meta = doc.metadata or {}
    page_count = doc.page_count
    text = ''.join(page.get_text() for page in doc)
    doc.close()
    return {
        'metadata_created': _parse_pdf_date(meta.get('creationDate')),
        'metadata_modified': _parse_pdf_date(meta.get('modDate')),
        'creator_tool': meta.get('creator') or meta.get('producer') or None,
        'page_count': page_count,
        'raw_text': text.strip() or None,
    }


def _extract_docx(filepath):
    # docx files are just zip archives under the hood
    # core_properties has created/modified/author but NOT the application name
    # for that we have open docProps/app.xml manualy
    from docx import Document
    doc = Document(filepath)
    props = doc.core_properties

    creator_tool = None
    page_count = None
    try:
        with zipfile.ZipFile(filepath) as z:
            if 'docProps/app.xml' in z.namelist():
                with z.open('docProps/app.xml') as f:
                    content = f.read().decode('utf-8', errors='replace')
                m = re.search(r'<Application>(.*?)</Application>', content)
                p = re.search(r'<Pages>(.*?)</Pages>', content)
                creator_tool = m.group(1) if m else None
                page_count = int(p.group(1)) if p else None
    except Exception:
        pass

    text = '\n'.join(para.text for para in doc.paragraphs).strip()

    return {
        'metadata_created': props.created.isoformat() if props.created else None,
        'metadata_modified': props.modified.isoformat() if props.modified else None,
        'creator_tool': creator_tool or props.author or None,
        'page_count': page_count,
        'raw_text': text or None,
    }


def _extract_txt(filepath):
    # plain text has no real metadata so most fields will be null
    # errors=replace so weird encodings dont crash everything
    with open(filepath, 'r', errors='replace') as f:
        text = f.read()
    return {
        'metadata_created': None,
        'metadata_modified': None,
        'creator_tool': None,
        'page_count': None,
        'raw_text': text.strip() or None,
    }


def extract_file(filepath):
    # main function - gathers the basic file info then delegates to the
    # type specific extractor. if extraction fails we still return the
    # base fields so the record isnt completly empty
    ext = os.path.splitext(filepath)[1].lower().lstrip('.')

    base = {
        'file_name': os.path.basename(filepath),
        'type': ext,
        'size_bytes': os.path.getsize(filepath),
        'md5': _md5(filepath),
    }

    try:
        if ext == 'pdf':
            details = _extract_pdf(filepath)
        elif ext == 'docx':
            details = _extract_docx(filepath)
        elif ext == 'txt':
            details = _extract_txt(filepath)
        else:
            # .doc and anything else - old binary formats are a pain
            # not worth pulling in a full office dependency just for this
            details = {
                'metadata_created': None,
                'metadata_modified': None,
                'creator_tool': None,
                'page_count': None,
                'raw_text': None,
            }
    except Exception as e:
        details = {
            'metadata_created': None,
            'metadata_modified': None,
            'creator_tool': None,
            'page_count': None,
            'raw_text': None,
            'extraction_error': str(e),
        }
    raw_text = details.pop('raw_text', None) or details.pop('text_content', None)
    if raw_text:
        details['keywords'] = searchable_phrases(raw_text)

    return {**base, **details}
