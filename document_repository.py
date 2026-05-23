import json
import os
import shutil
from datetime import datetime, timezone

from keyword_extraction import searchable_phrases


class DocumentRepository:
    def __init__(self, extraction_folder, upload_folder):
        self.extraction_folder = extraction_folder
        self.upload_folder = upload_folder

    def _group_name(self, upload_id):
        meta_path = os.path.join(self.upload_folder, upload_id, 'meta.json')
        if not os.path.exists(meta_path):
            return ''
        with open(meta_path, encoding='utf-8') as f:
            return json.load(f).get('name', '')

    def load_documents(self, upload_id=None):
        documents = []
        if not os.path.exists(self.extraction_folder):
            return documents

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
                path = os.path.join(extraction_dir, json_file)
                with open(path, encoding='utf-8') as f:
                    data = json.load(f)

                keywords = data.get('keywords') or []
                if keywords:
                    file_name = data.get('file_name', json_file.removesuffix('.json'))
                    upload_path = os.path.join(self.upload_folder, uid, file_name)
                    file_mtime = None
                    if os.path.isfile(upload_path):
                        file_mtime = datetime.fromtimestamp(
                            os.path.getmtime(upload_path),
                            tz=timezone.utc,
                        ).isoformat()

                    documents.append({
                        'upload_id': uid,
                        'group_name': group_name or 'Untitled',
                        'file_name': file_name,
                        'type': data.get('type'),
                        'size_bytes': data.get('size_bytes'),
                        'md5': data.get('md5'),
                        'metadata_created': data.get('metadata_created'),
                        'metadata_modified': data.get('metadata_modified'),
                        'file_mtime': file_mtime,
                        'creator_tool': data.get('creator_tool'),
                        'page_count': data.get('page_count'),
                        'keywords': keywords,
                    })
        return documents

    def delete_group(self, upload_id):
        """Remove a group's uploads and extraction data."""
        for root in (self.upload_folder, self.extraction_folder):
            path = os.path.join(root, upload_id)
            if os.path.isdir(path):
                shutil.rmtree(path)

    def scrub_text_content(self):
        """
        Ensure persisted extraction files contain only metadata + keywords.
        If an old extraction still has text_content, convert it to keywords.
        """
        if not os.path.exists(self.extraction_folder):
            return 0

        updated_files = 0
        for group_entry in os.scandir(self.extraction_folder):
            if not group_entry.is_dir():
                continue
            for file_entry in os.scandir(group_entry.path):
                if not file_entry.is_file() or not file_entry.name.endswith('.json'):
                    continue
                with open(file_entry.path, encoding='utf-8') as f:
                    data = json.load(f)

                raw_text = data.pop('text_content', None)
                if raw_text and not data.get('keywords'):
                    data['keywords'] = searchable_phrases(raw_text)

                if raw_text is not None:
                    with open(file_entry.path, 'w', encoding='utf-8') as f:
                        json.dump(data, f, indent=2, ensure_ascii=False)
                    updated_files += 1

        return updated_files
