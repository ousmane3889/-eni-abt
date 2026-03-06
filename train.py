# train.py
import os
import json
import pickle
import logging
import subprocess
import tempfile
import re
import html
import sys
import time
from datetime import datetime
from typing import List, Dict, Any
import numpy as np
try:
    import faiss
    FAISS_AVAILABLE = True
except ModuleNotFoundError:
    faiss = None
    FAISS_AVAILABLE = False
try:
    from langchain_text_splitters import RecursiveCharacterTextSplitter
except ModuleNotFoundError:
    RecursiveCharacterTextSplitter = None
try:
    from sentence_transformers import SentenceTransformer
except ModuleNotFoundError:
    SentenceTransformer = None
import requests
try:
    from PyPDF2 import PdfReader
except ModuleNotFoundError:
    PdfReader = None
try:
    import docx2txt
except ModuleNotFoundError:
    docx2txt = None
try:
    import markdown
except ModuleNotFoundError:
    markdown = None
try:
    from bs4 import BeautifulSoup
except ModuleNotFoundError:
    BeautifulSoup = None
try:
    import pytesseract
    from PIL import Image
    TESSERACT_AVAILABLE = True
except (ModuleNotFoundError, ImportError):
    pytesseract = None
    TESSERACT_AVAILABLE = False
try:
    from pdf2image import convert_from_path
    PDF2IMAGE_AVAILABLE = True
except ModuleNotFoundError:
    convert_from_path = None
    PDF2IMAGE_AVAILABLE = False
try:
    import openpyxl
    OPENPYXL_AVAILABLE = True
except ModuleNotFoundError:
    openpyxl = None
    OPENPYXL_AVAILABLE = False
import csv
import unicodedata
from urllib.parse import urlparse

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Constantes de segmentation : 300-500 mots, chevauchement 10-15%
CHARS_PER_WORD = 5
DEFAULT_CHUNK_MAX_WORDS = 500
DEFAULT_CHUNK_MIN_WORDS = 300
DEFAULT_CHUNK_OVERLAP_PERCENT = 12


class SimpleTextSplitter:
    """Fallback splitter : respecte phrases et séparateurs (paragraphe, phrase)."""

    def __init__(self, chunk_size=2500, chunk_overlap=300, separators=None, **_kwargs):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.separators = separators or ["\n\n", "\n", ". ", "! ", "? ", " ", ""]

    def split_text(self, text: str) -> List[str]:
        if not text or not text.strip():
            return []
        chunks = []
        remaining = text.strip()
        while remaining:
            if len(remaining) <= self.chunk_size:
                chunks.append(remaining.strip())
                break
            block = remaining[: self.chunk_size + 1]
            best_pos = -1
            for sep in self.separators:
                if not sep:
                    continue
                pos = block.rfind(sep)
                if pos > self.chunk_size // 2:
                    best_pos = max(best_pos, pos + len(sep))
            if best_pos <= 0:
                best_pos = block.rfind(" ") + 1 or self.chunk_size
            chunk = remaining[:best_pos].strip()
            if chunk:
                chunks.append(chunk)
            overlap_start = max(0, best_pos - self.chunk_overlap)
            remaining = remaining[overlap_start:].lstrip()
        return chunks

class KnowledgeBaseTrainer:
    def __init__(self, base_dir="knowledge_base"):
        self.project_root = os.path.dirname(os.path.abspath(__file__))
        self.base_dir = base_dir if os.path.isabs(base_dir) else os.path.join(self.project_root, base_dir)
        self.raw_dir = os.path.join(self.base_dir, "raw")
        self.processed_dir = os.path.join(self.base_dir, "processed")
        self.index_dir = os.path.join(self.base_dir, "index")
        self.donnees_dir = os.path.join(self.base_dir, "donnees_eni")
        
        # Créer les dossiers s'ils n'existent pas
        for d in [self.raw_dir, self.processed_dir, self.index_dir]:
            os.makedirs(d, exist_ok=True)
        
        # Configuration embeddings (local ou OpenAI)
        self.openai_api_key = os.getenv('OPENAI_API_KEY')
        self.embedding_model = os.getenv('EMBEDDING_MODEL', 'sentence-transformers/all-MiniLM-L6-v2')
        self.embedding_provider = os.getenv(
            'EMBEDDING_PROVIDER',
            'local' if self.embedding_model.startswith('sentence-transformers/') else 'openai'
        ).strip().lower()
        self.embedding_endpoint = os.getenv('OPENAI_EMBEDDINGS_URL', 'https://api.openai.com/v1/embeddings')
        default_dim = '384' if self.embedding_provider == 'local' else '1536'
        self.embedding_fallback_dim = int(os.getenv('EMBEDDING_DIM', default_dim))
        self.embedding_max_retries = int(os.getenv('OPENAI_EMBEDDINGS_MAX_RETRIES', '2'))
        self.embedding_retry_base_sec = float(os.getenv('OPENAI_EMBEDDINGS_RETRY_BASE_SEC', '1.0'))
        self.local_embedder = None
        
        self.aux_python = os.path.join(self.project_root, "venv", "Scripts", "python.exe")
        self.pdf_extractor = 'native' if PdfReader is not None else ('venv-fallback' if os.path.exists(self.aux_python) else 'none')

        # Segmentation : 300-500 mots, chevauchement 10-15%
        max_words = int(os.getenv("CHUNK_MAX_WORDS", str(DEFAULT_CHUNK_MAX_WORDS)))
        overlap_pct = float(os.getenv("CHUNK_OVERLAP_PERCENT", str(DEFAULT_CHUNK_OVERLAP_PERCENT)))
        self._chunk_size_chars = max(DEFAULT_CHUNK_MIN_WORDS * CHARS_PER_WORD, min(max_words * CHARS_PER_WORD, 4000))
        self._chunk_overlap_chars = int(self._chunk_size_chars * (overlap_pct / 100.0))
        _separators = ["\n\n\n", "\n\n", "\n", ". ", "! ", "? ", "; ", ", ", " ", ""]
        splitter_cls = RecursiveCharacterTextSplitter or SimpleTextSplitter
        self.text_splitter = splitter_cls(
            chunk_size=self._chunk_size_chars,
            chunk_overlap=self._chunk_overlap_chars,
            separators=_separators,
        )

    def _prepare_text_for_segmentation(self, text: str) -> str:
        """Prépare le texte : sections cohérentes, ne pas couper phrases, préserver tableaux et listes."""
        if not text or not text.strip():
            return text
        lines = text.split("\n")
        out = []
        i = 0

        def is_table_line(ln: str) -> bool:
            s = ln.strip()
            if "|" in ln:
                return True
            if re.match(r"^[\s\-_=]+$", s) and len(s) >= 2:
                return True
            return False

        def is_list_line(ln: str) -> bool:
            s = ln.strip()
            if not s:
                return False
            if s[0] in "-*•◦▪":
                return True
            if len(s) > 1 and s[0].isdigit() and s[1] in ".) ":
                return True
            return False

        while i < len(lines):
            line = lines[i]
            stripped = line.strip()
            # Bloc tableau : lignes avec | ou séparateur ---/===
            if is_table_line(line):
                block = [line]
                i += 1
                while i < len(lines) and is_table_line(lines[i]):
                    block.append(lines[i])
                    i += 1
                if out:
                    out.append("")
                out.extend(block)
                out.append("")
                continue
            # Bloc liste à puces : isoler pour ne pas couper au milieu
            if stripped and is_list_line(line):
                block = [line]
                i += 1
                while i < len(lines):
                    next_ = lines[i]
                    if not next_.strip():
                        block.append(next_)
                        i += 1
                        continue
                    if is_list_line(next_):
                        block.append(next_)
                        i += 1
                    else:
                        break
                if out:
                    out.append("")
                out.extend(block)
                out.append("")
                continue
            out.append(line)
            i += 1
        return "\n".join(out)

    def resolve_document_path(self, filepath: str) -> str:
        """Resolve document path. Si le chemin absolu n'existe pas, tente raw_dir/donnees_dir + nom fichier."""
        if not filepath:
            return ""
        normalized = os.path.normpath(filepath)
        if os.path.exists(normalized):
            return normalized
        if not os.path.isabs(normalized):
            candidate = os.path.normpath(os.path.join(self.project_root, normalized))
            if os.path.exists(candidate):
                return candidate
            return normalized
        fname = os.path.basename(normalized)
        for folder in (self.raw_dir, self.donnees_dir):
            if folder and os.path.isdir(folder):
                candidate = os.path.normpath(os.path.join(folder, fname))
                if os.path.exists(candidate):
                    return candidate
        return normalized

    @staticmethod
    def _remove_repetitive_lines(lines: List[str], min_repeats: int = 3) -> List[str]:
        """Supprime les en-têtes et pieds de page répétitifs (lignes qui reviennent souvent)."""
        from collections import Counter
        if len(lines) < 10:
            return lines
        # Normaliser pour comparer (minuscules, espaces collapsés)
        def norm(ln):
            return re.sub(r"\s+", " ", ln.strip()).lower() if ln.strip() else ""
        normalized = [norm(ln) for ln in lines]
        counts = Counter(normalized)
        # Garder les lignes qui ne sont pas trop répétées (ou qui sont vides)
        return [
            ln for ln, n in zip(lines, normalized)
            if not n or counts.get(n, 0) < min_repeats
        ]

    @staticmethod
    def _is_noise_line(line: str) -> bool:
        """Indique si une ligne est du bruit (copyright, nav, pub, numéro de page)."""
        ln = line.strip()
        if not ln or len(ln) < 3:
            return True
        ln_lower = ln.lower()
        # Numéros de page
        if re.match(r"^[\-\s]*\d{1,4}\s*/\s*\d{1,4}[\-\s]*$", ln):
            return True
        if re.match(r"^page\s+\d{1,4}\s*(/\s*\d{1,4})?[\s\.\-]*$", ln_lower):
            return True
        if re.match(r"^\d{1,4}\s*$", ln) and len(ln) <= 4:
            return True
        if re.match(r"^[\-\•\*]\s*\d+\s*[\-\•\*]?$", ln):
            return True
        # Copyright et mentions légales
        if any(x in ln_lower for x in [
            "©", "(c)", "copyright", "tous droits réservés", "all rights reserved",
            "tous droits reserves", "reproduction interdite", "droits d'auteur",
            "mentions légales", "mentions legales", "legal notice", "cookies"
        ]):
            return True
        # Liens de navigation courants
        if any(x in ln_lower for x in [
            "accueil", "retour", "menu", "suivant", "précédent", "precedent",
            "haut de page", "retour en haut", "sitemap", "plan du site",
            "> accueil", "> retour", "imprimer", "partager", "flux rss"
        ]) and len(ln) < 80:
            return True
        # Publicités et bandeaux
        if any(x in ln_lower for x in [
            "publicité", "publicite", "sponsorisé", "sponsorise", "annonce",
            "advertisement", "sponsored", "pub", "bandeau", "bannière", "banniere"
        ]):
            return True
        # URLs seules (liens de navigation)
        if re.match(r"^https?://\S+$", ln) and len(ln.split()) <= 2:
            return True
        return False

    # Corrections orthographiques courantes (français) : (mauvaise forme -> bonne forme)
    _ORTHO_REPLACEMENTS = [
        ("diplome", "diplôme"), ("diplomes", "diplômes"),
        ("delai", "délai"), ("delais", "délais"),
        ("prealable", "préalable"), ("prealables", "préalables"),
        ("prerequis", "prérequis"), ("prerequisite", "prérequis"),
        ("scolarite", "scolarité"), ("necessaire", "nécessaire"),
        ("credits", "crédits"), ("credit", "crédit"),
        ("etablissement", "établissement"), ("etablissements", "établissements"),
        ("information", "information"), ("informations", "informations"),
        ("admission", "admission"), ("formation", "formation"),
    ]

    @staticmethod
    def _fix_encoding(text: str) -> str:
        """Corrige les problèmes d'encodage et caractères spéciaux (mojibake)."""
        if not text:
            return text
        # Mojibake courants UTF-8 mal interprété en Latin-1
        fixes = [
            ("Ã©", "é"), ("Ã¨", "è"), ("Ã ", "à"), ("Ã¢", "â"), ("Ã®", "î"), ("Ã´", "ô"), ("Ã»", "û"),
            ("Ã‰", "É"), ("Ãˆ", "È"), ("Ã€", "À"), ("Ã‚", "Â"), ("ÃŽ", "Î"), ("Ã\u201c", "Ô"), ("Ã›", "Û"),
            ("Ã§", "ç"), ("Ã‡", "Ç"), ("Ã¼", "ü"), ("Ã¯", "ï"), ("Ã¤", "ä"), ("Ã¶", "ö"),
            ("â€™", "'"), ("â€œ", '"'), ("â€", '"'), ("â‚¬", "€"), ("â€¦", "…"), ("Â ", " "),
        ]
        for bad, good in fixes:
            text = text.replace(bad, good)
        return unicodedata.normalize("NFC", text)

    @staticmethod
    def _fix_excessive_newlines(text: str, max_consecutive: int = 2) -> str:
        """Réduit les sauts de ligne excessifs."""
        return re.sub(r"\n{" + str(max_consecutive + 1) + r",}", "\n" * max_consecutive, text)

    @staticmethod
    def _normalize_table_lines(lines: List[str]) -> List[str]:
        """Normalise les tableaux mal formatés (espaces multiples entre colonnes)."""
        result = []
        for ln in lines:
            # Si la ligne contient 2+ espaces consécutifs (séparateurs de colonnes)
            if re.search(r"  +", ln):
                # Remplacer les séries d'espaces par un seul espace (colonne -> colonne lisible)
                normalized = re.sub(r"  +", " ", ln.strip())
                result.append(normalized)
            else:
                result.append(ln)
        return result

    @staticmethod
    def _apply_common_spelling_fixes(text: str) -> str:
        """Applique des corrections orthographiques courantes (sans dépendance externe)."""
        for bad, good in KnowledgeBaseTrainer._ORTHO_REPLACEMENTS:
            text = re.sub(rf"\b{re.escape(bad)}\b", good, text, flags=re.I)
        return text

    # Abréviations harmonisées : (pattern regex -> forme standard)
    _ABBREV_STANDARD = [
        (r"\bE\.?\s*N\.?\s*I\.?\b", "ENI"),
        (r"\beni\b", "ENI"),  # acronyme en majuscules
        (r"\bEcole\b", "École"), (r"\bEcoles\b", "Écoles"), (r"\bécole\b", "école"), (r"\bécoles\b", "écoles"),
        (r"\bEtablissement\b", "Établissement"), (r"\bEtablissements\b", "Établissements"),
        (r"\bM\.?\s*me\b", "Mme"), (r"\bM\.\b", "M."), (r"\bMr\b", "M."),
        (r"\bc\.-à-d\.\b", "c.-à-d."), (r"\bcf\.\b", "cf."), (r"\bDr\b", "Dr"),
    ]

    @staticmethod
    def _standardize_punctuation(text: str) -> str:
        """Standardise la ponctuation (guillemets, tirets)."""
        # Guillemets typographiques -> guillemets français
        text = re.sub(r'[\u201c\u201d]', '"', text)
        text = re.sub(r'[\u2018\u2019]', "'", text)
        # Tirets cadratin / demi-cadratin -> trait d'union
        text = re.sub(r"[\u2013\u2014]", "-", text)
        # Points de suspension
        text = re.sub(r"\.\s*\.\s*\.", "...", text)
        # Espace insécable avant : ; ! ?
        text = re.sub(r"\s+([:;!?])", r" \1", text)
        return text

    @staticmethod
    def _harmonize_abbreviations(text: str) -> str:
        """Harmonise les abréviations (ENI, École, Mme, etc.)."""
        for pattern, replacement in KnowledgeBaseTrainer._ABBREV_STANDARD:
            text = re.sub(pattern, replacement, text, flags=re.I)
        return text

    @staticmethod
    def _normalize_dates(text: str) -> str:
        """Normalise les dates au format JJ/MM/AAAA."""
        mois_noms = {
            "janvier": "01", "février": "02", "fevrier": "02", "mars": "03", "avril": "04",
            "mai": "05", "juin": "06", "juillet": "07", "août": "08", "aout": "08",
            "septembre": "09", "octobre": "10", "novembre": "11", "décembre": "12", "decembre": "12",
            "jan": "01", "janv": "01", "fév": "02", "fev": "02", "févr": "02", "fevr": "02",
            "mar": "03", "avr": "04", "juil": "07", "aoû": "08", "sep": "09", "sept": "09",
            "oct": "10", "nov": "11", "déc": "12", "dec": "12",
        }

        def repl_dmy(j: str, m_val: str, a: str) -> str:
            if len(a) == 2:
                a = "20" + a if int(a) < 50 else "19" + a
            return f"{j.zfill(2)}/{m_val.zfill(2)}/{a}"

        def repl_iso(m):
            a, m_val, j = m.group(1), m.group(2), m.group(3)
            return repl_dmy(j, m_val, a)

        def repl_dmy_num(m):
            return repl_dmy(m.group(1), m.group(2), m.group(3))

        def repl_dmy_nom(m):
            j, m_str, a = m.group(1), m.group(2).lower().rstrip("."), m.group(3)
            m_val = mois_noms.get(m_str, mois_noms.get(m_str[:3], "01"))
            return repl_dmy(j, m_val, a)

        # AAAA-MM-JJ ou AAAA/MM/JJ (ISO)
        text = re.sub(r"\b(20\d{2}|19\d{2})[\-/](\d{1,2})[\-/](\d{1,2})\b", repl_iso, text)
        # JJ-MM-AAAA ou JJ/MM/AAAA
        text = re.sub(r"\b(\d{1,2})[\-/](\d{1,2})[\-/](20\d{2}|19\d{2}|\d{2})\b", repl_dmy_num, text)
        # JJ mois AAAA (15 janvier 2025, 15 janv. 2025)
        text = re.sub(
            r"\b(\d{1,2})\s+(janvier|février|fevrier|mars|avril|mai|juin|juillet|août|aout|"
            r"septembre|octobre|novembre|décembre|decembre|janv?\.?|févr?\.?|fevr?\.?|"
            r"avr\.?|juil\.?|sept?\.?|oct\.?|nov\.?|déc\.?|dec\.?)\s+(20\d{2}|19\d{2}|\d{2})\b",
            repl_dmy_nom, text, flags=re.I
        )
        return text

    @staticmethod
    def _maybe_lowercase(text: str) -> str:
        """Convertit en minuscules si CLEAN_LOWERCASE=1."""
        if os.getenv("CLEAN_LOWERCASE", "").strip().lower() in ("1", "true", "yes", "oui"):
            return text.lower()
        return text

    @staticmethod
    def clean_text(text: str) -> str:
        """Nettoyer le texte : encodage, erreurs courantes, éléments inutiles, normalisation."""
        if not text:
            return ""
        cleaned = str(text)

        # 1. Problèmes d'encodage et caractères spéciaux
        cleaned = KnowledgeBaseTrainer._fix_encoding(cleaned)
        cleaned = cleaned.replace("\r\n", "\n").replace("\r", "\n")
        cleaned = re.sub(r"[\u200B-\u200D\uFEFF]", "", cleaned)

        # 2. Sauts de ligne excessifs
        cleaned = KnowledgeBaseTrainer._fix_excessive_newlines(cleaned, max_consecutive=2)

        # 3. Supprimer les éléments inutiles par bloc (lignes)
        lines = cleaned.split("\n")
        lines = [ln.strip() for ln in lines]
        lines = [ln for ln in lines if not KnowledgeBaseTrainer._is_noise_line(ln)]
        lines = KnowledgeBaseTrainer._remove_repetitive_lines(lines, min_repeats=3)

        # 4. Tableaux mal formatés (espaces multiples entre colonnes)
        lines = KnowledgeBaseTrainer._normalize_table_lines(lines)

        cleaned = "\n".join(lines)

        # 5. Supprimer patterns inline (numéros de page, copyright courts)
        cleaned = re.sub(r"\bpage\s+\d{1,4}\s*(?:/\s*\d{1,4})?\b", " ", cleaned, flags=re.I)
        cleaned = re.sub(r"\b\d{1,4}\s*/\s*\d{1,4}\b", " ", cleaned)
        cleaned = re.sub(r"©\s*[\d\-]+\s*[^\n]{0,80}?(?=\n|$)", " ", cleaned)
        cleaned = re.sub(r"\(c\)\s*[\d\-]+\s*[^\n]{0,60}?(?=\n|$)", " ", cleaned)

        # 6. Espaces multiples (par caractère et par ligne)
        cleaned = re.sub(r"[ \t\f\v]+", " ", cleaned)
        cleaned = re.sub(r" *\n *", "\n", cleaned)

        # 7. Fautes d'orthographe courantes
        cleaned = KnowledgeBaseTrainer._apply_common_spelling_fixes(cleaned)

        # 8. Standardiser la ponctuation
        cleaned = KnowledgeBaseTrainer._standardize_punctuation(cleaned)
        cleaned = re.sub(r"\.{4,}", "...", cleaned)
        cleaned = re.sub(r"([!?;,])\1{1,}", r"\1", cleaned)
        cleaned = re.sub(r"\s+([,.;:!?])", r"\1", cleaned)
        cleaned = re.sub(r"([,.;:!?])([A-Za-z0-9\u00C0-\u017F])", r"\1 \2", cleaned)

        # 9. Harmoniser les abréviations (ENI, école, Mme, etc.)
        cleaned = KnowledgeBaseTrainer._harmonize_abbreviations(cleaned)

        # 10. Normaliser les dates (JJ/MM/AAAA)
        cleaned = KnowledgeBaseTrainer._normalize_dates(cleaned)

        # 11. Minuscules (optionnel, si CLEAN_LOWERCASE=1)
        cleaned = KnowledgeBaseTrainer._maybe_lowercase(cleaned)

        lines = [ln.strip() for ln in cleaned.split("\n")]
        non_empty = [ln for ln in lines if ln]
        return "\n".join(non_empty).strip()
    
    def extract_text_from_file(self, filepath: str) -> str:
        """Extraire le texte d'un fichier selon son type"""
        ext = os.path.splitext(filepath)[1].lower()
        
        try:
            if ext == '.txt':
                with open(filepath, 'r', encoding='utf-8') as f:
                    return f.read()
            
            elif ext == '.pdf':
                if PdfReader is None:
                    logger.warning("PyPDF2 manquant, tentative via venv...")
                    return self._extract_pdf_with_aux_python(filepath)
                text = ""
                reader = PdfReader(filepath)
                for page in reader.pages:
                    text += page.extract_text() or ""
                # OCR si le texte extrait est vide ou très court (PDF scanné)
                if not text or len(text.strip()) < 100:
                    if TESSERACT_AVAILABLE and PDF2IMAGE_AVAILABLE:
                        logger.info(f"PDF texte insuffisant, tentative OCR Tesseract: {filepath}")
                        text_ocr = self._extract_pdf_ocr(filepath)
                        if text_ocr:
                            text = text_ocr
                    else:
                        logger.warning(
                            "PDF scanné détecté mais OCR indisponible. "
                            "Installez: Tesseract-OCR (https://github.com/UB-Mannheim/tesseract/wiki), "
                            "Poppler (pour pdf2image), puis: pip install pytesseract pdf2image Pillow"
                        )
                return text or ""
            
            elif ext in ['.docx', '.doc']:
                if docx2txt is None:
                    logger.error("docx2txt n'est pas installe, impossible de lire les fichiers Word")
                    return ""
                return docx2txt.process(filepath) or ""
            
            elif ext == '.md':
                if markdown is None or BeautifulSoup is None:
                    logger.error("markdown/beautifulsoup4 manquant, impossible de lire les .md")
                    return ""
                with open(filepath, 'r', encoding='utf-8') as f:
                    html = markdown.markdown(f.read())
                    soup = BeautifulSoup(html, 'html.parser')
                    return soup.get_text()
            
            elif ext in ['.html', '.htm']:
                if BeautifulSoup is None:
                    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                        return self._html_to_text_fallback(f.read())
                with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                    return self._extract_html_content(f.read())
            
            elif ext == '.csv':
                return self._extract_csv(filepath)
            
            elif ext == '.json':
                with open(filepath, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    return json.dumps(data, indent=2)

            elif ext in ['.png', '.jpg', '.jpeg']:
                return self._extract_image_ocr(filepath)

            elif ext == '.xlsx':
                return self._extract_excel(filepath)
            
            else:
                logger.warning(f"Type de fichier non supporte: {ext}")
                return ""
                
        except Exception as e:
            logger.error(f"Erreur extraction {filepath}: {e}")
            return ""

    def _extract_pdf_with_aux_python(self, filepath: str) -> str:
        """Fallback PDF extraction using project's venv interpreter."""
        if not os.path.exists(self.aux_python):
            logger.error("Interpreteur venv introuvable pour fallback PDF.")
            return ""
        script = (
            "import sys\n"
            "from PyPDF2 import PdfReader\n"
            "p=sys.argv[1]\n"
            "o=sys.argv[2]\n"
            "reader=PdfReader(p)\n"
            "txt=[]\n"
            "for page in reader.pages:\n"
            "    txt.append(page.extract_text() or '')\n"
            "open(o,'w',encoding='utf-8').write(''.join(txt))\n"
        )
        tmp = None
        try:
            fd, out_path = tempfile.mkstemp(prefix="eni_pdf_", suffix=".txt")
            os.close(fd)
            tmp = out_path
            result = subprocess.run(
                [self.aux_python, "-c", script, filepath, out_path],
                capture_output=True,
                text=True,
                timeout=60
            )
            if result.returncode != 0:
                logger.error(f"Fallback PDF extraction echouee: {result.stderr.strip()}")
                return ""
            with open(out_path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        except Exception as e:
            logger.error(f"Erreur fallback PDF {filepath}: {e}")
            return ""
        finally:
            if tmp and os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except Exception:
                    pass

    def _extract_pdf_ocr(self, filepath: str) -> str:
        """Extraction OCR du PDF via pdf2image + Tesseract (PDF scannés)."""
        if not (TESSERACT_AVAILABLE and PDF2IMAGE_AVAILABLE):
            return ""
        tesseract_cmd = os.getenv("TESSERACT_CMD", "").strip() or r"C:\Program Files\Tesseract-OCR\tesseract.exe"
        if tesseract_cmd and os.path.isfile(tesseract_cmd):
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        poppler_path = os.getenv("POPPLER_PATH", "").strip() or None
        try:
            kwargs = {"dpi": 200, "fmt": "png"}
            if poppler_path and os.path.isdir(poppler_path):
                kwargs["poppler_path"] = poppler_path
            images = convert_from_path(filepath, **kwargs)
            texts = []
            lang = os.getenv("TESSERACT_LANG", "fra+eng")
            for img in images:
                text = pytesseract.image_to_string(img, lang=lang)
                if text:
                    texts.append(text)
            return "\n\n".join(texts) if texts else ""
        except Exception as e:
            err = str(e).lower()
            if "tesseract" in err or "tesseract" in repr(e).lower():
                logger.warning(
                    f"OCR échoué ({filepath}): Tesseract-OCR non trouvé. "
                    "Téléchargez et installez depuis https://github.com/UB-Mannheim/tesseract/wiki "
                    "et ajoutez le dossier d'installation au PATH."
                )
            elif "poppler" in err or "convert" in err or "pdf2image" in err:
                logger.warning(
                    f"OCR échoué ({filepath}): Poppler requis par pdf2image. "
                    "Sous Windows: installez poppler via conda ou https://github.com/oschwartz10612/poppler-windows/releases"
                )
            else:
                logger.warning(f"OCR PDF echoue {filepath}: {e}")
            return ""

    def _extract_image_ocr(self, filepath: str) -> str:
        """Extraction OCR des images (PNG, JPG) via Tesseract."""
        if not TESSERACT_AVAILABLE:
            logger.warning("pytesseract/PIL manquant pour OCR images")
            return ""
        tesseract_cmd = os.getenv("TESSERACT_CMD", "").strip() or r"C:\Program Files\Tesseract-OCR\tesseract.exe"
        if tesseract_cmd and os.path.isfile(tesseract_cmd):
            pytesseract.pytesseract.tesseract_cmd = tesseract_cmd
        try:
            img = Image.open(filepath)
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            lang = os.getenv("TESSERACT_LANG", "fra+eng")
            return pytesseract.image_to_string(img, lang=lang) or ""
        except Exception as e:
            logger.warning(f"OCR image echoue {filepath}: {e}")
            return ""

    def _extract_csv(self, filepath: str) -> str:
        """Extrait et nettoie le CSV : détection délimiteur, uniformisation colonnes."""
        try:
            with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
                sample = f.read(8192)
                f.seek(0)
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=',;\t|')
            except csv.Error:
                dialect = csv.excel
            with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
                reader = csv.reader(f, dialect)
                rows = []
                for row in reader:
                    cleaned = [str(c).strip().replace('\n', ' ') for c in row if c is not None and str(c).strip()]
                    if cleaned:
                        rows.append(" | ".join(cleaned))
            return "\n".join(rows)
        except Exception as e:
            logger.error(f"Erreur extraction CSV {filepath}: {e}")
            return ""

    def _extract_excel(self, filepath: str) -> str:
        """Extrait le texte des fichiers Excel (.xlsx)."""
        if not OPENPYXL_AVAILABLE:
            logger.warning("openpyxl manquant pour lire les fichiers Excel")
            return ""
        try:
            wb = openpyxl.load_workbook(filepath, read_only=True, data_only=True)
            rows = []
            for sheet in wb.worksheets:
                for row in sheet.iter_rows(values_only=True):
                    cleaned = [str(c).strip().replace('\n', ' ') for c in row if c is not None and str(c).strip()]
                    if cleaned:
                        rows.append(" | ".join(cleaned))
            wb.close()
            return "\n".join(rows)
        except Exception as e:
            logger.error(f"Erreur extraction Excel {filepath}: {e}")
            return ""

    def _html_to_text_fallback(self, raw_html: str) -> str:
        """Lightweight HTML -> text fallback without BeautifulSoup."""
        if not raw_html:
            return ""
        cleaned = re.sub(r"(?is)<(script|style).*?>.*?</\\1>", " ", raw_html)
        cleaned = re.sub(r"(?s)<[^>]+>", " ", cleaned)
        cleaned = html.unescape(cleaned)
        cleaned = re.sub(r"[ \t\r\f\v]+", " ", cleaned)
        cleaned = re.sub(r"\n\s*\n+", "\n", cleaned)
        return cleaned.strip()

    def _extract_html_content(self, raw_html: str) -> str:
        """Extrait le contenu HTML : supprime balises inutiles, préfère main/content."""
        if not raw_html or not BeautifulSoup:
            return self._html_to_text_fallback(raw_html or "")
        soup = BeautifulSoup(raw_html, "html.parser")
        for tag in soup(["script", "style", "noscript", "iframe", "nav", "header", "footer", "aside", "form"]):
            tag.decompose()
        main = soup.find("main") or soup.find("article") or soup.find(id=re.compile(r"content|main|article", re.I))
        root = main if main else soup
        text = root.get_text(separator="\n")
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        return "\n".join(lines)

    def extract_text_from_url(self, url: str) -> str:
        """Extraire le texte principal d'une page web HTTP/HTTPS."""
        if not url:
            return ""
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            logger.warning(f"URL non supportee: {url}")
            return ""
        try:
            response = requests.get(
                url,
                headers={
                    "User-Agent": "ENI-KB-Trainer/1.0 (+https://eni.example)"
                },
                timeout=20
            )
            response.raise_for_status()
            content_type = (response.headers.get("Content-Type") or "").lower()
            if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
                # Si ce n'est pas du HTML, on retourne le brut texte.
                return response.text or ""
            if BeautifulSoup is None:
                return self._html_to_text_fallback(response.text or "")
            return self._extract_html_content(response.text or "")
        except Exception as e:
            logger.error(f"Erreur extraction URL {url}: {e}")
            return ""
    
    def process_documents(self, documents: List[Dict], cancel_event=None, doc_progress_callback=None, failed_docs_out=None):
        """Traiter les documents et creer les chunks. failed_docs_out: liste optionnelle pour recevoir les titres en echec."""
        all_chunks = []
        failed = [] if failed_docs_out is not None else None
        total = len(documents)
        
        for idx, doc in enumerate(documents):
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Entrainement annule par l'utilisateur")
            doc_id = doc.get('id', 'doc')
            title = doc.get('title', 'Sans titre')
            logger.info(f"Traitement: {title}")
            if doc_progress_callback:
                doc_progress_callback(doc_id, idx, total, 'start')
            
            # Extraire le texte selon le type
            doc_type = doc.get('type', 'text')
            filepath = self.resolve_document_path(doc.get('filepath', ''))
            source = (doc.get('source') or '').strip()
            if doc_type == 'file' and filepath:
                if not os.path.exists(filepath):
                    reason = f"fichier introuvable: {filepath[:80]}..."
                    logger.warning(f"{title}: {reason}")
                    if failed is not None:
                        failed.append(f"{title} ({reason})")
                    if doc_progress_callback:
                        doc_progress_callback(doc_id, idx, total, 'failed')
                    continue
                text = self.extract_text_from_file(filepath)
            elif doc_type == 'url' and source:
                text = self.extract_text_from_url(source)
            elif not doc.get('content') and source.startswith(('http://', 'https://')):
                # Compatibilite documents existants sans type='url'.
                text = self.extract_text_from_url(source)
            else:
                text = doc.get('content', '')
            text = self.clean_text(text)
            
            if not text.strip():
                logger.warning(f"Document vide: {title}")
                if failed is not None:
                    hint = ""
                    if doc_type == 'file' and (filepath or "").lower().endswith('.pdf'):
                        hint = " - PDF scanné ? Installez Tesseract + Poppler pour l'OCR"
                    failed.append(f"{title} (extraction vide{hint})")
                if doc_progress_callback:
                    doc_progress_callback(doc_id, idx, total, 'failed')
                continue

            # Préparer le texte : garder tableaux et listes cohérents
            text = self._prepare_text_for_segmentation(text)

            # Créer les segments (300-500 mots, chevauchement 10-15%, pas de coupure en milieu de phrase)
            chunks = self.text_splitter.split_text(text)
            
            doc_cat = doc.get('category', 'autre')
            if doc_cat not in KnowledgeBaseTrainer.CATEGORIES:
                doc_cat = 'autre'
            for i, chunk in enumerate(chunks):
                category = KnowledgeBaseTrainer._annotate_chunk_category(chunk, doc_cat)
                tags = KnowledgeBaseTrainer._extract_chunk_tags(chunk, doc)
                all_chunks.append({
                    'id': f"{doc.get('id', 'doc')}_{i}",
                    'doc_id': doc.get('id', 'doc'),
                    'title': title,
                    'category': category,
                    'tags': tags,
                    'source': doc.get('source', ''),
                    'text': chunk,
                    'chunk_index': i,
                    'created_at': datetime.now().isoformat()
                })
            if doc_progress_callback:
                doc_progress_callback(doc_id, idx, total, 'done')
        
        if failed_docs_out is not None and failed:
            failed_docs_out.extend(failed)
        logger.info(f"Total chunks créés: {len(all_chunks)}")
        return all_chunks
    

    def create_embeddings(self, texts: List[str], cancel_event=None) -> np.ndarray:
        """Créer les embeddings pour une liste de textes"""
        embeddings = []

        if self.embedding_provider == 'local':
            if SentenceTransformer is None:
                logger.error("sentence-transformers manquant pour EMBEDDING_PROVIDER=local")
                return np.zeros((len(texts), self.embedding_fallback_dim), dtype='float32')
            try:
                if self.local_embedder is None:
                    self.local_embedder = SentenceTransformer(self.embedding_model)
            except Exception as e:
                logger.error(f"Chargement modele local embeddings impossible: {e}")
                return np.zeros((len(texts), self.embedding_fallback_dim), dtype='float32')
            batch_size = 100
            for i in range(0, len(texts), batch_size):
                if cancel_event is not None and cancel_event.is_set():
                    raise InterruptedError("Entrainement annule par l'utilisateur")
                batch = texts[i:i+batch_size]
                try:
                    batch_embeddings = self.local_embedder.encode(
                        batch,
                        convert_to_numpy=True,
                        show_progress_bar=False
                    )
                    if batch_embeddings is None or len(batch_embeddings) == 0:
                        embeddings.extend([[0] * self.embedding_fallback_dim for _ in range(len(batch))])
                    else:
                        batch_embeddings = np.asarray(batch_embeddings, dtype='float32')
                        embeddings.extend(batch_embeddings.tolist())
                    logger.info(f"Embeddings locaux créés: {i + len(batch)}/{len(texts)}")
                except Exception as e:
                    logger.error(f"Erreur création embeddings locaux: {e}")
                    embeddings.extend([[0] * self.embedding_fallback_dim for _ in range(len(batch))])
            return np.array(embeddings, dtype='float32')
        
        if not self.openai_api_key:
            logger.error("OPENAI_API_KEY manquant pour les embeddings")
            return np.zeros((len(texts), self.embedding_fallback_dim), dtype='float32')
        
        # Traiter par lots de 100 pour éviter les limites API
        batch_size = 100
        for i in range(0, len(texts), batch_size):
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Entrainement annule par l'utilisateur")
            batch = texts[i:i+batch_size]
            try:
                response = None
                for attempt in range(self.embedding_max_retries + 1):
                    response = requests.post(
                        self.embedding_endpoint,
                        headers={
                            'Authorization': f"Bearer {self.openai_api_key}",
                            'Content-Type': 'application/json'
                        },
                        json={
                            'model': self.embedding_model,
                            'input': batch
                        },
                        timeout=30
                    )
                    if response.status_code == 429 and attempt < self.embedding_max_retries:
                        retry_after_raw = response.headers.get('Retry-After', '').strip()
                        try:
                            retry_after = float(retry_after_raw) if retry_after_raw else 0.0
                        except ValueError:
                            retry_after = 0.0
                        wait_s = retry_after if retry_after > 0 else (self.embedding_retry_base_sec * (2 ** attempt))
                        logger.warning(
                            f"Embeddings rate-limited (429), retry {attempt + 1}/{self.embedding_max_retries} in {wait_s:.1f}s"
                        )
                        time.sleep(wait_s)
                        continue
                    break
                response.raise_for_status()
                data = response.json()
                batch_embeddings = [item['embedding'] for item in data.get('data', [])]
                embedding_dim = len(batch_embeddings[0]) if batch_embeddings else self.embedding_fallback_dim
                # Ensure one embedding per input text for index consistency.
                if len(batch_embeddings) < len(batch):
                    logger.warning(
                        f"Embeddings incomplets: {len(batch_embeddings)}/{len(batch)}. Completion avec zeros."
                    )
                    batch_embeddings.extend([[0] * embedding_dim for _ in range(len(batch) - len(batch_embeddings))])
                elif len(batch_embeddings) > len(batch):
                    batch_embeddings = batch_embeddings[:len(batch)]
                embeddings.extend(batch_embeddings)
                logger.info(f"Embeddings créés: {i + len(batch)}/{len(texts)}")
            except requests.HTTPError as e:
                err_code = ''
                try:
                    err_code = (response.json().get('error') or {}).get('code') or ''
                except Exception:
                    pass
                if err_code == 'insufficient_quota':
                    logger.error("Erreur création embeddings: quota OpenAI insuffisant (insufficient_quota).")
                else:
                    logger.error(f"Erreur création embeddings HTTP: {e}")
                # Remplir avec des zeros pour les erreurs
                embeddings.extend([[0] * self.embedding_fallback_dim for _ in range(len(batch))])
            except Exception as e:
                logger.error(f"Erreur création embeddings: {e}")
                # Remplir avec des zéros pour les erreurs
                embeddings.extend([[0] * self.embedding_fallback_dim for _ in range(len(batch))])
        
        return np.array(embeddings, dtype='float32')
    
    def _load_existing_index(self):
        """Charge l'index existant (chunks + embeddings) pour fusion, ou (None, None)."""
        metadata_path = os.path.join(self.index_dir, "chunks_metadata.pkl")
        embeddings_path = os.path.join(self.index_dir, "embeddings.npy")
        if not os.path.exists(metadata_path) or not os.path.exists(embeddings_path):
            return None, None
        try:
            with open(metadata_path, 'rb') as f:
                existing_chunks = pickle.load(f)
            if not isinstance(existing_chunks, list) or not existing_chunks:
                return None, None
            existing_embeddings = np.load(embeddings_path).astype(np.float32)
            if len(existing_chunks) != len(existing_embeddings):
                logger.warning(
                    "Index existant incohérent (chunks=%s, embeddings=%s), pas de fusion.",
                    len(existing_chunks), len(existing_embeddings)
                )
                return None, None
            return existing_chunks, existing_embeddings
        except Exception as e:
            logger.warning("Impossible de charger l'index existant pour fusion: %s", e)
            return None, None

    def build_vector_store(self, embeddings: np.ndarray, chunks: List[Dict]):
        """Construire le store vectoriel (FAISS si dispo, sinon fallback NumPy).
        Sauvegarde toujours embeddings.npy pour permettre les fusions futures."""
        metadata_path = os.path.join(self.index_dir, "chunks_metadata.pkl")
        embeddings_path = os.path.join(self.index_dir, "embeddings.npy")
        with open(metadata_path, 'wb') as f:
            pickle.dump(chunks, f)

        # Toujours sauvegarder les embeddings (pour fusion lors du prochain entraînement)
        np.save(embeddings_path, embeddings)

        if FAISS_AVAILABLE:
            dimension = embeddings.shape[1]
            index = faiss.IndexFlatL2(dimension)
            index.add(embeddings)
            index_path = os.path.join(self.index_dir, "faiss_index.bin")
            faiss.write_index(index, index_path)
            logger.info(f"Index FAISS sauvegardé: {index_path}")
            logger.info(f"Métadonnées sauvegardées: {metadata_path}")
            logger.info(f"Embeddings sauvegardés (fusion): {embeddings_path}")
            return {
                'backend': 'faiss',
                'index_path': index_path,
                'metadata_path': metadata_path
            }

        logger.warning("FAISS indisponible: fallback vers index NumPy.")
        logger.info(f"Embeddings sauvegardés: {embeddings_path}")
        logger.info(f"Métadonnées sauvegardées: {metadata_path}")
        return {
            'backend': 'numpy',
            'index_path': embeddings_path,
            'metadata_path': metadata_path
        }
    
    def train(self, documents: List[Dict], progress_callback=None, cancel_event=None):
        """Pipeline complet d'entraînement"""
        try:
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Entrainement annule par l'utilisateur")
            # Étape 1: Traitement des documents
            def doc_progress_cb(doc_id, doc_index, doc_total, phase):
                if not progress_callback or doc_total == 0:
                    return
                pct = 10 + int(20 * (doc_index + (1 if phase in ('done', 'failed') else 0)) / doc_total)
                msg = f"Document {doc_index + 1}/{doc_total}"
                if phase == 'done':
                    msg += " OK"
                elif phase == 'failed':
                    msg += " (vide)"
                progress_callback(pct, msg, doc_id=doc_id, doc_index=doc_index, doc_total=doc_total, doc_phase=phase)

            if progress_callback:
                progress_callback(10, "Traitement des documents...")
            
            failed_docs = []
            chunks = self.process_documents(
                documents, cancel_event=cancel_event,
                doc_progress_callback=doc_progress_cb, failed_docs_out=failed_docs
            )
            
            if not chunks:
                detail = ""
                if failed_docs:
                    detail = " Documents en echec: " + "; ".join(failed_docs[:5])
                    if len(failed_docs) > 5:
                        detail += f" (+{len(failed_docs)-5} autres)"
                raise Exception(
                    f"Aucun chunk valide créé.{detail} "
                    "Vérifiez que les fichiers existent dans knowledge_base/raw/ et que le contenu est extractible."
                )
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Entrainement annule par l'utilisateur")
            
            # Étape 2: Création des embeddings
            if progress_callback:
                progress_callback(30, "Création des embeddings...")
            
            texts = [chunk['text'] for chunk in chunks]
            embeddings = self.create_embeddings(texts, cancel_event=cancel_event)
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Entrainement annule par l'utilisateur")
            
            # Étape 3: Fusion avec l'index existant (pour ne pas perdre les anciens segments)
            existing_chunks, existing_embeddings = self._load_existing_index()
            if existing_chunks is not None and existing_embeddings is not None:
                if existing_embeddings.shape[1] != embeddings.shape[1]:
                    logger.warning(
                        "Dimension des embeddings différente (existant=%s, nouveau=%s), pas de fusion.",
                        existing_embeddings.shape[1], embeddings.shape[1]
                    )
                else:
                    chunks = existing_chunks + chunks
                    embeddings = np.vstack((existing_embeddings, embeddings)).astype(np.float32)
                    logger.info("Fusion avec l'index existant: %s anciens + %s nouveaux segments.",
                                len(existing_chunks), len(chunks) - len(existing_chunks))

            # Étape 4: Construction de l'index
            if progress_callback:
                progress_callback(70, "Construction de l'index vectoriel...")
            
            store_info = self.build_vector_store(embeddings, chunks)
            if cancel_event is not None and cancel_event.is_set():
                raise InterruptedError("Entrainement annule par l'utilisateur")
            
            # Étape 5: Sauvegarde des métadonnées des documents (fusion des listes si fusion index)
            docs_metadata_path = os.path.join(self.processed_dir, "documents_metadata.json")
            merged_documents = list(documents)
            if existing_chunks is not None and os.path.exists(docs_metadata_path):
                try:
                    with open(docs_metadata_path, 'r', encoding='utf-8') as f:
                        old_meta = json.load(f)
                    old_docs = old_meta.get('documents') or []
                    seen_ids = {d.get('id') for d in merged_documents}
                    for d in old_docs:
                        if d.get('id') not in seen_ids:
                            merged_documents.append(d)
                            seen_ids.add(d.get('id'))
                except Exception as e:
                    logger.warning("Impossible de fusionner documents_metadata: %s", e)
            with open(docs_metadata_path, 'w', encoding='utf-8') as f:
                json.dump({
                    'documents': merged_documents,
                    'total_chunks': len(chunks),
                    'index_backend': store_info.get('backend'),
                    'embedding_provider': self.embedding_provider,
                    'embedding_model': self.embedding_model,
                    'faiss_available': FAISS_AVAILABLE,
                    'runtime_python': sys.executable,
                    'pdf_extractor': self.pdf_extractor,
                    'last_update': datetime.now().isoformat(),
                    'version': '1.0'
                }, f, indent=2, ensure_ascii=False)
            
            if progress_callback:
                progress_callback(100, "Entraînement terminé avec succès!")
            
            return {
                'success': True,
                'documents_count': len(documents),
                'chunks_count': len(chunks),
                'index_backend': store_info.get('backend'),
                'embedding_provider': self.embedding_provider,
                'embedding_model': self.embedding_model,
                'faiss_available': FAISS_AVAILABLE,
                'runtime_python': sys.executable,
                'pdf_extractor': self.pdf_extractor,
                'index_path': store_info.get('index_path'),
                'metadata_path': store_info.get('metadata_path')
            }
        except InterruptedError as e:
            logger.warning(str(e))
            if progress_callback:
                progress_callback(0, str(e))
            return {
                'success': False,
                'cancelled': True,
                'error': str(e)
            }
            
        except Exception as e:
            logger.error(f"Erreur pendant l'entraînement: {e}")
            if progress_callback:
                progress_callback(0, f"Erreur: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }
    
    def load_documents_from_db(self, db_path: str = None) -> List[Dict]:
        """Charger les documents depuis la base (metadata.json)"""
        docs_metadata_path = os.path.join(self.processed_dir, "documents_metadata.json")
        
        if os.path.exists(docs_metadata_path):
            with open(docs_metadata_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get('documents', [])
        return []

    def get_doc_ids_in_index(self) -> set:
        """Retourne l'ensemble des doc_id présents dans l'index (chunks)."""
        metadata_path = os.path.join(self.index_dir, "chunks_metadata.pkl")
        if not os.path.exists(metadata_path):
            return set()
        try:
            with open(metadata_path, 'rb') as f:
                chunks = pickle.load(f)
            return {c.get('doc_id') for c in (chunks if isinstance(chunks, list) else []) if c.get('doc_id')}
        except Exception:
            return set()

    _DONNEES_EXTENSIONS = {'.txt', '.md', '.pdf', '.docx', '.doc', '.html', '.htm', '.csv', '.json', '.xlsx', '.png', '.jpg', '.jpeg'}

    # Catégories principales (id -> label) et mots-clés pour annotation automatique
    CATEGORIES = {
        'formation': ('Formations et programmes', ['formation', 'programme', 'licence', 'master', 'ingénieur', 'diplôme', 'cursus', 'parcours', 'option', 'spécialité']),
        'admission': ('Admissions et inscriptions', ['admission', 'inscription', 'concours', 'candidature', 'prérequis', 'dossier', 'reçus', 'liste']),
        'calendrier': ('Calendriers et délais', ['calendrier', 'date', 'échéance', 'délai', 'semestre', 'rentrée', 'session', 'planning']),
        'finance': ('Frais et bourses', ['frais', 'bourse', 'aide', 'tarif', 'paiement', 'droits', 'scolarité', 'allocat']),
        'vie_etudiante': ('Vie étudiante', ['vie étudiante', 'association', 'sport', 'culture', 'logement', 'restauration', 'campus']),
        'corps_professoral': ('Corps professoral', ['professeur', 'enseignant', 'équipe pédagogique', 'intervenant', 'directeur', 'chef de département']),
        'contacts': ('Contacts administratifs', ['contact', 'téléphone', 'email', 'adresse', 'accueil', 'secrétariat', 'standard']),
        'administration': ('Administration', ['administration', 'règlement', 'procédure', 'service']),
        'scolarite': ('Scolarité', ['scolarité', 'emploi du temps', 'rattrapage', 'absences']),
        'faq': ('FAQ', ['faq', 'question', 'réponse', 'comment']),
        'autre': ('Autre', []),
    }

    # Système de tags : thématiques, temporels, géographiques
    # (tag -> liste de mots-clés pour détection dans le contenu)
    TAG_THEMATIC = {
        'concours': ['concours', 'épreuve', 'examen', 'sélection', 'admissibles', 'admis'],
        'logement': ['logement', 'résidence', 'cité universitaire', 'hébergement', 'chambre', 'dortoir'],
        'bourse': ['bourse', 'aide financière', 'allocation', 'subvention', 'boursier'],
        'inscription': ['inscription', 'pré-inscription', 'réinscription', 'dossier'],
        'formation': ['formation', 'cursus', 'diplôme', 'parcours', 'option'],
        'stage': ['stage', 'alternance', 'entreprise', 'immersion'],
        'international': ['échange', 'erasmus', 'mobilité', 'international'],
    }
    TAG_TEMPORAL_PATTERN = re.compile(r'\b(20\d{2})\b')  # années 2000-2099
    TAG_GEOGRAPHIC = {
        'campus_a': ['campus a', 'campus 1', 'bâtiment principal', 'siège'],
        'campus_b': ['campus b', 'campus 2', 'annexe'],
        'campus': ['campus', 'site', 'implantation'],
    }

    @staticmethod
    def _extract_chunk_tags(chunk_text: str, doc: Dict) -> Dict[str, List[str]]:
        """Extrait les tags thématiques, temporels et géographiques du chunk."""
        text_lower = (chunk_text or '').lower()
        tags = {'thematic': [], 'temporal': [], 'geographic': []}
        for tag, keywords in KnowledgeBaseTrainer.TAG_THEMATIC.items():
            if any(kw in text_lower for kw in keywords):
                tags['thematic'].append(tag)
        kw_doc = doc.get('keywords') or []
        if isinstance(kw_doc, str):
            kw_doc = [k.strip() for k in kw_doc.split(',') if k.strip()]
        for k in kw_doc:
            k_lo = k.lower().strip()
            if k_lo and len(k_lo) >= 2:
                if re.match(r'^20\d{2}$', k_lo):
                    if k_lo not in tags['temporal']:
                        tags['temporal'].append(k_lo)
                elif k_lo not in tags['thematic']:
                    tags['thematic'].append(k_lo)
        years = set(KnowledgeBaseTrainer.TAG_TEMPORAL_PATTERN.findall(text_lower))
        for y in sorted(years, reverse=True)[:3]:
            tags['temporal'].append(y)
        created = doc.get('created_at') or doc.get('updated_at') or ''
        if created:
            try:
                yr = int(created[:4])
                if yr < datetime.now().year - 2 and 'archive' not in tags['temporal']:
                    tags['temporal'].append('archive')
            except (ValueError, TypeError):
                pass
        for tag, keywords in KnowledgeBaseTrainer.TAG_GEOGRAPHIC.items():
            if any(kw in text_lower for kw in keywords):
                tags['geographic'].append(tag)
        return tags

    @staticmethod
    def _annotate_chunk_category(chunk_text: str, doc_category: str) -> str:
        """Annote la catégorie du chunk à partir du contenu (mots-clés)."""
        text_lower = (chunk_text or '').lower()
        if not text_lower:
            return doc_category
        best = doc_category
        best_score = 0
        for cat_id, (_, keywords) in KnowledgeBaseTrainer.CATEGORIES.items():
            if not keywords:
                continue
            score = sum(1 for kw in keywords if kw in text_lower)
            if score > best_score:
                best_score = score
                best = cat_id
        return best if best_score > 0 else doc_category

    def _path_to_category(self, rel_path: str) -> str:
        """Déduit la catégorie depuis le chemin donnees_eni."""
        p = rel_path.replace('\\', '/').lower()
        if '01_formations' in p or 'formations' in p:
            return 'formation'
        if '02_admission' in p or 'admission' in p:
            return 'admission'
        if '03_scolarite' in p or 'scolarite' in p:
            return 'scolarite'
        if '04_faq' in p:
            return 'faq'
        if '05_actualites' in p or 'vie_etudiante' in p:
            return 'vie_etudiante'
        if 'calendrier' in p or 'delais' in p:
            return 'calendrier'
        if 'finance' in p or 'frais' in p or 'bourses' in p:
            return 'finance'
        if 'contacts' in p or 'administratif' in p:
            return 'contacts'
        return 'autre'

    @classmethod
    def get_category_label(cls, cat_id: str) -> str:
        """Retourne le libellé d'une catégorie."""
        entry = cls.CATEGORIES.get(cat_id)
        return entry[0] if entry else cat_id

    def load_documents_from_donnees_eni(self) -> List[Dict]:
        """Charger les documents depuis knowledge_base/donnees_eni/ (scan récursif)."""
        docs = []
        if not os.path.isdir(self.donnees_dir):
            return docs
        for root, _, files in os.walk(self.donnees_dir):
            for f in files:
                ext = os.path.splitext(f)[1].lower()
                if ext not in self._DONNEES_EXTENSIONS:
                    continue
                filepath = os.path.join(root, f)
                try:
                    rel = os.path.relpath(filepath, self.donnees_dir)
                except ValueError:
                    rel = f
                category = self._path_to_category(rel)
                doc_id = 'donnees_' + re.sub(r'[^\w\-]', '_', rel)[:80]
                docs.append({
                    'id': doc_id,
                    'title': f,
                    'category': category,
                    'source': filepath,
                    'filepath': filepath,
                    'type': 'file',
                    'created_at': datetime.now().isoformat(),
                    'updated_at': datetime.now().isoformat(),
                })
        return docs

    def get_documents_for_training(self) -> List[Dict]:
        """Documents pour l'entraînement : metadata + donnees_eni."""
        from_db = self.load_documents_from_db()
        from_donnees = self.load_documents_from_donnees_eni()
        seen = {d.get('id') for d in from_db}
        for d in from_donnees:
            if d.get('id') not in seen:
                from_db.append(d)
                seen.add(d.get('id'))
        return from_db

    @staticmethod
    def _derive_format(doc: Dict) -> str:
        """Déduit le format depuis le type ou l'extension du fichier."""
        t = (doc.get('type') or '').lower()
        if t == 'url':
            return 'HTML'
        src = (doc.get('source') or doc.get('filepath') or '').lower()
        ext_map = {'.pdf': 'PDF', '.html': 'HTML', '.htm': 'HTML', '.txt': 'TXT', '.md': 'TXT',
                   '.docx': 'DOCX', '.doc': 'DOC', '.csv': 'CSV', '.json': 'JSON'}
        for ext, fmt in ext_map.items():
            if ext in src or src.endswith(ext):
                return fmt
        return 'TXT' if t == 'text' else 'HTML' if t == 'url' else '-'

    def get_sources_with_metadata(self) -> List[Dict]:
        """Liste toutes les sources avec métadonnées normalisées pour affichage."""
        docs = self.get_documents_for_training()
        sources = []
        for d in docs:
            src = (d.get('source') or d.get('filepath') or '-').strip()
            # Afficher URL ou chemin relatif lisible
            if src.startswith(('http://', 'https://')):
                source_display = src
            else:
                try:
                    source_display = os.path.relpath(src, self.project_root) if os.path.isabs(src) else src
                except (ValueError, TypeError):
                    source_display = src
            kw = d.get('keywords', [])
            if isinstance(kw, str):
                kw = [k.strip() for k in kw.split(',') if k.strip()]
            sources.append({
                'id': d.get('id', ''),
                'titre': d.get('title', 'Sans titre'),
                'source': source_display,
                'date_publication': d.get('created_at') or d.get('date_publication', '-'),
                'date_mise_a_jour': d.get('updated_at') or d.get('date_maj', '-'),
                'auteur_service': d.get('author') or d.get('auteur') or d.get('service', '-'),
                'format': d.get('format') or self._derive_format(d),
                'categorie': self.get_category_label(d.get('category', 'autre')),
                'mots_cles': kw if isinstance(kw, list) else [],
            })
        return sources

    def get_stats(self) -> Dict:
        """Obtenir les statistiques de la base"""
        stats = {
            'documents': 0,
            'chunks': 0,
            'last_update': None
        }
        
        # Compter les documents
        docs_metadata_path = os.path.join(self.processed_dir, "documents_metadata.json")
        if os.path.exists(docs_metadata_path):
            with open(docs_metadata_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                stats['documents'] = len(data.get('documents', []))
                stats['chunks'] = data.get('total_chunks', 0)
                stats['last_update'] = data.get('last_update', None)
                stats['index_backend'] = data.get('index_backend')
                stats['embedding_provider'] = data.get('embedding_provider')
                stats['embedding_model'] = data.get('embedding_model')
                stats['faiss_available'] = data.get('faiss_available', FAISS_AVAILABLE)
                stats['runtime_python'] = data.get('runtime_python', sys.executable)
                stats['pdf_extractor'] = data.get('pdf_extractor', self.pdf_extractor)

        # Fallback fiable: si total_chunks absent/stale, lire les chunks reels indexes.
        if not stats['chunks']:
            chunks_meta_path = os.path.join(self.index_dir, "chunks_metadata.pkl")
            if os.path.exists(chunks_meta_path):
                try:
                    with open(chunks_meta_path, 'rb') as f:
                        chunks = pickle.load(f)
                    stats['chunks'] = len(chunks) if isinstance(chunks, list) else 0
                except Exception:
                    pass
        if not stats.get('index_backend'):
            if os.path.exists(os.path.join(self.index_dir, "faiss_index.bin")):
                stats['index_backend'] = 'faiss'
            elif os.path.exists(os.path.join(self.index_dir, "embeddings.npy")):
                stats['index_backend'] = 'numpy'
            else:
                stats['index_backend'] = 'unknown'
        if 'faiss_available' not in stats:
            stats['faiss_available'] = FAISS_AVAILABLE
        if 'runtime_python' not in stats:
            stats['runtime_python'] = sys.executable
        if 'pdf_extractor' not in stats:
            stats['pdf_extractor'] = self.pdf_extractor
        
        return stats

# Fonction utilitaire pour lancer l'entraînement depuis la ligne de commande
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Entraîner la base de connaissances ENI")
    parser.add_argument('--documents', type=str, help='Fichier JSON contenant les documents')
    parser.add_argument('--stats', action='store_true', help='Afficher les statistiques')
    
    args = parser.parse_args()
    
    trainer = KnowledgeBaseTrainer()
    
    if args.stats:
        stats = trainer.get_stats()
        print(json.dumps(stats, indent=2))
    
    elif args.documents:
        with open(args.documents, 'r', encoding='utf-8') as f:
            documents = json.load(f)
        
        print(f"Lancement de l'entraînement avec {len(documents)} documents...")
        result = trainer.train(documents)
        
        if result['success']:
            print(f"✅ Succès! {result['chunks_count']} chunks créés")
        else:
            print(f"❌ Erreur: {result['error']}")
