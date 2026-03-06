r"""
Enregistre automatiquement les fichiers de knowledge_base/raw/ dans documents_metadata.json
sans avoir à les uploader manuellement via l'admin.

Usage: python scripts/register_raw_files.py
       ou: venv\Scripts\python scripts/register_raw_files.py
"""
import os
import sys
import json
import uuid
from datetime import datetime

# Racine du projet
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(PROJECT_ROOT, "knowledge_base", "raw")
PROCESSED_DIR = os.path.join(PROJECT_ROOT, "knowledge_base", "processed")
DOCS_METADATA_PATH = os.path.join(PROCESSED_DIR, "documents_metadata.json")

ALLOWED_EXTENSIONS = {'txt', 'pdf', 'docx', 'doc', 'md', 'csv', 'json', 'html', 'htm', 'xlsx', 'png', 'jpg', 'jpeg'}


def main():
    if not os.path.isdir(RAW_DIR):
        print(f"Le dossier {RAW_DIR} n'existe pas.")
        return 1

    # Charger les documents existants
    existing = []
    existing_paths = set()
    if os.path.exists(DOCS_METADATA_PATH):
        with open(DOCS_METADATA_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
            existing = data.get("documents", [])
            for d in existing:
                p = d.get("filepath") or d.get("source") or ""
                if p:
                    existing_paths.add(os.path.normpath(p))

    added = []
    for filename in os.listdir(RAW_DIR):
        filepath = os.path.join(RAW_DIR, filename)
        if not os.path.isfile(filepath):
            continue
        ext = os.path.splitext(filename)[1].lower().lstrip(".")
        if ext not in ALLOWED_EXTENSIONS:
            continue
        norm_path = os.path.normpath(filepath)
        if norm_path in existing_paths:
            continue
        # Titre lisible (sans préfixe timestamp si présent)
        base = filename
        if len(filename) > 18 and filename[8] == "_" and filename[14:16] == "_":
            try:
                int(filename[:8])
                int(filename[9:15])
                base = filename[16:].lstrip("_") or filename
            except ValueError:
                pass
        title = base
        doc = {
            "id": str(uuid.uuid4()),
            "title": title,
            "category": "autre",
            "source": filepath,
            "filepath": filepath,
            "type": "file",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
        }
        existing.append(doc)
        existing_paths.add(norm_path)
        added.append(filename)

    if not added:
        print("Aucun nouveau fichier a enregistrer (tous deja presents).")
        return 0

    os.makedirs(PROCESSED_DIR, exist_ok=True)
    meta = {}
    if os.path.exists(DOCS_METADATA_PATH):
        with open(DOCS_METADATA_PATH, "r", encoding="utf-8") as f:
            meta = json.load(f)
    meta["documents"] = existing
    meta["last_update"] = datetime.now().isoformat()
    meta.setdefault("version", "1.0")

    with open(DOCS_METADATA_PATH, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    print(f"{len(added)} fichier(s) enregistre(s) dans documents_metadata.json :")
    for f in added:
        print(f"  - {f}")
    print("\nRelancez l'entrainement (onglet Entrainement) pour indexer ces documents.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
