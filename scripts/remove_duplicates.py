r"""
Supprime les doublons dans documents_metadata.json et dans knowledge_base/raw/.

Deux fichiers sont considérés doublons si, après suppression du prefix timestamp
(YYYYMMDD_HHMMSS_), ils ont le meme nom de base (ex: Manuel_de_Procedures_ENI-ABT_Livre.pdf).
On garde le premier (plus ancien) et on supprime les autres.

Usage: python scripts/remove_duplicates.py
"""
import os
import re
import sys
import json
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(PROJECT_ROOT, "knowledge_base", "raw")
PROCESSED_DIR = os.path.join(PROJECT_ROOT, "knowledge_base", "processed")
DOCS_METADATA_PATH = os.path.join(PROCESSED_DIR, "documents_metadata.json")


def get_base_key(doc):
    """Retourne une cle unique pour deduplication."""
    if doc.get("type") == "url":
        return ("url", (doc.get("source") or "").strip())
    fp = doc.get("filepath") or doc.get("source") or ""
    if not fp:
        return ("other", doc.get("id", ""))
    filename = os.path.basename(fp)
    # Enlever prefix timestamp YYYYMMDD_HHMMSS_ ou YYYYMMDD_HHMMSS
    base = filename
    m = re.match(r"^(\d{8})_(\d{6})_(.+)$", filename)
    if m:
        base = m.group(3)
    return ("file", base.lower())


def main():
    if not os.path.exists(DOCS_METADATA_PATH):
        print("documents_metadata.json introuvable.")
        return 1

    with open(DOCS_METADATA_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    docs = data.get("documents", [])
    seen = {}
    kept = []
    removed = []

    for doc in docs:
        key = get_base_key(doc)
        if key in seen:
            removed.append(doc)
            continue
        seen[key] = doc
        kept.append(doc)

    if not removed:
        print("Aucun doublon trouve.")
        return 0

    # Mettre a jour documents_metadata.json
    data["documents"] = kept
    data["last_update"] = datetime.now().isoformat()
    with open(DOCS_METADATA_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"{len(removed)} doublon(s) supprime(s) de documents_metadata.json")
    for d in removed:
        src = d.get("filepath") or d.get("source") or d.get("title", "?")
        print(f"  - {os.path.basename(str(src))}")

    # Supprimer les fichiers physiques en double dans raw/
    if os.path.isdir(RAW_DIR):
        deleted_files = []
        for d in removed:
            fp = d.get("filepath") or d.get("source")
            if fp and os.path.isfile(fp):
                try:
                    rel = os.path.relpath(os.path.normpath(fp), os.path.normpath(RAW_DIR))
                    if rel.startswith(".."):
                        continue
                except ValueError:
                    continue
                try:
                    os.remove(fp)
                    deleted_files.append(os.path.basename(fp))
                except OSError as e:
                    print(f"  (impossible de supprimer {fp}: {e})")
        if deleted_files:
            print(f"\n{len(deleted_files)} fichier(s) supprime(s) du dossier raw/:")
            for f in deleted_files:
                print(f"  - {f}")

    print(f"\n{len(kept)} document(s) conserves. Relancez l'entrainement pour mettre a jour l'index.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
