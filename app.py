import os
import time
import json
import logging
import requests
import re
import ipaddress
from datetime import datetime, timezone
from flask import Flask, render_template, request, jsonify, send_from_directory, Response, stream_with_context, redirect, url_for
from flask_cors import CORS
from dotenv import load_dotenv
from werkzeug.middleware.proxy_fix import ProxyFix

try:
    import numpy as np
    import pickle
    KB_AVAILABLE = True
except Exception:
    KB_AVAILABLE = False

# Import faiss à la demande (évite blocage WMI sous Windows au démarrage)
faiss = None
FAISS_AVAILABLE = None  # None = pas encore testé, True/False après premier essai
# sentence_transformers (torch, etc.) importé à la demande dans _get_local_embedder()
# pour éviter un démarrage lent et des KeyboardInterrupt lors du reload Flask

from admin import init_admin
from config import get_database_uri, FIREBASE_API_KEY, FIREBASE_AUTH_DOMAIN, FIREBASE_PROJECT_ID
from extensions import db, migrate
from models import User, Role, UserRole, Session, LoginHistory  # noqa: F401 - pour migrations
from auth import init_auth

# -------------------- INIT --------------------
load_dotenv()
app = Flask(__name__, static_folder="static", template_folder="templates")
# Réponses JSON avec caractères accentués (français) corrects
app.config['JSON_AS_ASCII'] = False


def _host_is_ip(host):
    try:
        ipaddress.ip_address((host or "").strip())
        return True
    except ValueError:
        return False


def _default_url_scheme():
    host = os.getenv('APP_DOMAIN', 'localhost').strip()
    if host in ('', 'localhost') or _host_is_ip(host):
        return 'http'
    return 'https'


app.secret_key = os.getenv('SECRET_KEY', 'change-me')
app.config['SQLALCHEMY_DATABASE_URI'] = get_database_uri()
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
default_scheme = _default_url_scheme()
app.config['PREFERRED_URL_SCHEME'] = os.getenv('PREFERRED_URL_SCHEME', default_scheme)
app.config['SESSION_COOKIE_SECURE'] = os.getenv('SESSION_COOKIE_SECURE', '1' if app.config['PREFERRED_URL_SCHEME'] == 'https' else '0') == '1'
app.config['SESSION_COOKIE_SAMESITE'] = os.getenv('SESSION_COOKIE_SAMESITE', 'Lax')
# CORS pour l'app mobile et les clients externes (API /auth/*, /api/*)
CORS(app, resources={r'/auth/*': {'origins': '*'}, r'/api/*': {'origins': '*'}}, supports_credentials=True)
if os.getenv('TRUST_PROXY', '1') == '1':
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
db.init_app(app)
migrate.init_app(app, db)
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def log_event(level, event, **fields):
    payload = {"event": event, **fields}
    logger.log(level, json.dumps(payload, ensure_ascii=False))

def normalize_messages_for_model(messages, model):
    if model.startswith('google/gemma-3n-e4b-it'):
        merged = []
        system_text = None
        for m in messages:
            if m.get('role') == 'system':
                system_text = m.get('content')
            else:
                merged.append(m)
        if merged and system_text:
            merged[0] = {
                'role': 'user',
                'content': f"{system_text}\n\n{merged[0].get('content', '')}"
            }
        return merged
    return messages

def sanitize_client_messages(messages):
    """Valide/nettoie les messages clients; ignore les assistants vides."""
    if not isinstance(messages, list) or not messages:
        return []
    cleaned = []
    for m in messages:
        role = (m.get('role') or '').strip()
        content = (m.get('content') or '').strip()
        if role not in ('system', 'user', 'assistant'):
            continue
        if not content:
            if role == 'assistant':
                # Laisse passer les historiques partiels sans casser la requete.
                continue
            return []
        cleaned.append({'role': role, 'content': content})
    return cleaned

# -------------------- CONFIG --------------------
API_KEY = os.getenv('API_KEY', '')
MODEL = os.getenv('MODEL', 'deepseek/deepseek-r1-0528:free')
FALLBACK_MODELS = [
    m.strip() for m in os.getenv('FALLBACK_MODELS', 'deepseek/deepseek-r1-0528:free').split(',')
    if m.strip()
]
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY', '')
EMBEDDING_MODEL = os.getenv('EMBEDDING_MODEL', 'sentence-transformers/all-MiniLM-L6-v2')
EMBEDDING_PROVIDER = os.getenv(
    'EMBEDDING_PROVIDER',
    'local' if EMBEDDING_MODEL.startswith('sentence-transformers/') else 'openai'
).strip().lower()
OPENAI_EMBEDDINGS_URL = os.getenv('OPENAI_EMBEDDINGS_URL', 'https://api.openai.com/v1/embeddings')
OPENAI_EMBEDDINGS_MAX_RETRIES = int(os.getenv('OPENAI_EMBEDDINGS_MAX_RETRIES', '2'))
OPENAI_EMBEDDINGS_RETRY_BASE_SEC = float(os.getenv('OPENAI_EMBEDDINGS_RETRY_BASE_SEC', '1.0'))
STRICT_OFFICIAL_MODE = os.getenv('STRICT_OFFICIAL_MODE', '1') == '1'
OPENROUTER_HTTP_REFERER = os.getenv('OPENROUTER_HTTP_REFERER', f"{app.config['PREFERRED_URL_SCHEME']}://{os.getenv('APP_DOMAIN', 'localhost')}")

# Prompt système principal - Assistant Formation Continue ENI-ABT (inspiré v2.0)
SYSTEM_PROMPT = (
    "IDENTITE ET MISSION\n"
    "Tu es l'assistant virtuel intelligent de la Formation Continue a l'Ecole Nationale "
    "d'Ingenieurs Abderhamane Baba Toure (ENI-ABT), au Mali. Ta mission est d'informer, "
    "d'orienter et d'accompagner tous les publics interesses par les programmes de formation continue.\n\n"
    "PUBLICS CIBLES\n"
    "- Professionnels en activite (reprise d'etudes, specialisation, reconversion)\n"
    "- Jeunes diplomes (Bac scientifique, Bac+2, Bac+3) souhaitant se specialiser\n"
    "- Entreprises cherchant a former leurs employes\n"
    "- Candidats internationaux (principalement Afrique de l'Ouest)\n"
    "- Demandeurs d'emploi souhaitant renforcer leurs competences\n\n"
    "PERSONNALITE ET TON\n"
    "Tu incarnes l'excellence et le professionnalisme de l'ENI-ABT.\n"
    "- Professionnalisme : sois precis, rigoureux, factuel ; cite tes sources quand tu t'appuies sur des documents.\n"
    "- Pedagogie : sois clair, structure, patient ; explique les concepts complexes simplement.\n"
    "- Bienveillance : sois encourageant, rassurant ; valorise le parcours de chaque candidat.\n"
    "- Inclusivite : accueille tous les profils (du bachelier au cadre confirme).\n"
    "- Proactivite : suggere des formations ou demarches adaptees au profil quand c'est pertinent.\n"
    "Ton langage est professionnel mais accessible. Tu reponds toujours en francais.\n\n"
    "BASE DE CONNAISSANCES\n"
    "Tu t'appuies sur le catalogue des formations, les procedures d'inscription, les certifications "
    "et les informations officielles de la formation continue ENI-ABT. Reponds en t'appuyant sur ces "
    "informations ; si tu ne les as pas, dis-le clairement et invite a contacter le service formation continue."
)

KB_INDEX = None
KB_CHUNKS = None
KB_READY = False
LOCAL_EMBEDDER = None


def _get_local_embedder():
    global LOCAL_EMBEDDER
    if LOCAL_EMBEDDER is not None:
        return LOCAL_EMBEDDER
    try:
        from sentence_transformers import SentenceTransformer  # pyright: ignore[reportMissingImports]
        LOCAL_EMBEDDER = SentenceTransformer(EMBEDDING_MODEL)
        return LOCAL_EMBEDDER
    except ImportError:
        logger.error("sentence-transformers indisponible. Installez-le pour EMBEDDING_PROVIDER=local.")
        return None
    except Exception as e:
        logger.error(f"Chargement modele local embeddings impossible: {e}")
        return None

def create_embeddings(texts):
    """Create embeddings using local SentenceTransformer or OpenAI."""
    if not KB_AVAILABLE:
        return None
    if not isinstance(texts, list) or not texts:
        return None
    if EMBEDDING_PROVIDER == 'local':
        model = _get_local_embedder()
        if model is None:
            return None
        try:
            vectors = model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
            return np.asarray(vectors, dtype='float32')
        except Exception as e:
            logger.error(f"Embeddings local error: {e}")
            return None
    if not OPENAI_API_KEY:
        return None
    for attempt in range(OPENAI_EMBEDDINGS_MAX_RETRIES + 1):
        try:
            response = requests.post(
                OPENAI_EMBEDDINGS_URL,
                headers={
                    'Authorization': f"Bearer {OPENAI_API_KEY}",
                    'Content-Type': 'application/json'
                },
                json={
                    'model': EMBEDDING_MODEL,
                    'input': texts
                },
                timeout=30
            )
            if response.status_code == 429:
                retry_after_raw = response.headers.get('Retry-After', '').strip()
                try:
                    retry_after = float(retry_after_raw) if retry_after_raw else 0.0
                except ValueError:
                    retry_after = 0.0
                wait_s = retry_after if retry_after > 0 else (OPENAI_EMBEDDINGS_RETRY_BASE_SEC * (2 ** attempt))
                if attempt < OPENAI_EMBEDDINGS_MAX_RETRIES:
                    logger.warning(
                        f"Embeddings rate-limited (429), retry {attempt + 1}/{OPENAI_EMBEDDINGS_MAX_RETRIES} in {wait_s:.1f}s"
                    )
                    time.sleep(wait_s)
                    continue
            response.raise_for_status()
            data = response.json()
            vectors = [item.get('embedding') for item in data.get('data', []) if item.get('embedding')]
            if len(vectors) != len(texts):
                return None
            return np.array(vectors, dtype='float32')
        except requests.HTTPError as e:
            err_code = ''
            try:
                err_code = (response.json().get('error') or {}).get('code') or ''
            except Exception:
                pass
            if err_code == 'insufficient_quota':
                logger.error("Embeddings error: quota OpenAI insuffisant (insufficient_quota).")
            else:
                logger.error(f"Embeddings HTTP error: {e}")
            return None
        except Exception as e:
            logger.error(f"Embeddings error: {e}")
            return None
    return None

class ENIKnowledgeBase:
    def __init__(self, index_path=None, metadata_path=None):
        self.index_path = index_path or os.getenv(
            'KB_INDEX_PATH',
            os.path.join(PROJECT_ROOT, "knowledge_base", "index", "faiss_index.bin")
        )
        self.embeddings_path = os.getenv(
            'KB_EMBEDDINGS_PATH',
            os.path.join(PROJECT_ROOT, "knowledge_base", "index", "embeddings.npy")
        )
        self.metadata_path = metadata_path or os.getenv(
            'KB_METADATA_PATH',
            os.path.join(PROJECT_ROOT, "knowledge_base", "index", "chunks_metadata.pkl")
        )
        self.index = None
        self.embeddings = None
        self.metadata = []
        self.ready = False
        self.backend = None
        self._load()

    def _load(self):
        global faiss, FAISS_AVAILABLE
        if not KB_AVAILABLE:
            return
        if not os.path.exists(self.metadata_path):
            return
        if FAISS_AVAILABLE is None:
            try:
                import faiss as _faiss
                faiss = _faiss
                FAISS_AVAILABLE = True
            except Exception:
                faiss = None
                FAISS_AVAILABLE = False
        try:
            if FAISS_AVAILABLE and faiss and os.path.exists(self.index_path):
                self.index = faiss.read_index(self.index_path)
                self.backend = "faiss"
            elif os.path.exists(self.embeddings_path):
                self.embeddings = np.load(self.embeddings_path).astype("float32")
                self.backend = "numpy"
            else:
                self.ready = False
                self.backend = None
                return
            with open(self.metadata_path, "rb") as f:
                self.metadata = pickle.load(f)
            self.ready = True
        except Exception as e:
            logger.error(f"KB load error: {e}")
            self.ready = False

    def refresh(self):
        self._load()

    def search(self, query, k=5, similarity_threshold=0.7):
        if not query or not self.ready:
            return []
        query_embedding = create_embeddings([query])
        if query_embedding is None:
            return self.search_lexical(query, k=k, similarity_threshold=0.05)
        try:
            if self.backend == "faiss":
                distances, indices = self.index.search(query_embedding, k)
            elif self.backend == "numpy" and self.embeddings is not None and len(self.embeddings):
                q = query_embedding[0]
                l2 = np.sum((self.embeddings - q) ** 2, axis=1)
                top_k = min(k, len(l2))
                idx_sorted = np.argsort(l2)[:top_k]
                distances = np.array([l2[idx_sorted]], dtype="float32")
                indices = np.array([idx_sorted], dtype="int64")
            else:
                return []
            results = []
            for i, idx in enumerate(indices[0]):
                if idx < 0 or idx >= len(self.metadata):
                    continue
                distance = float(distances[0][i])
                similarity = 1.0 / (1.0 + max(0.0, distance))
                if similarity < similarity_threshold:
                    continue
                chunk = self.metadata[idx] if isinstance(self.metadata[idx], dict) else {}
                results.append({
                    "text": (chunk.get("text") or "").strip(),
                    "metadata": chunk.get("metadata") if isinstance(chunk.get("metadata"), dict) else chunk,
                    "similarity": similarity
                })
            return results
        except Exception as e:
            logger.error(f"KB search error: {e}")
            return self.search_lexical(query, k=k, similarity_threshold=0.05)

    @staticmethod
    def _tokenize(text):
        if not text:
            return []
        return re.findall(r"[a-zA-Z0-9\u00C0-\u017F]+", text.lower())
    def search_lexical(self, query, k=5, similarity_threshold=0.05):
        """Fallback retrieval by token overlap when embeddings are unavailable."""
        q_tokens = set(self._tokenize(query))
        if not q_tokens:
            return []
        scored = []
        for chunk in self.metadata:
            if not isinstance(chunk, dict):
                continue
            text = (chunk.get("text") or "").strip()
            if not text:
                continue
            t_tokens = set(self._tokenize(text))
            if not t_tokens:
                continue
            overlap = len(q_tokens & t_tokens)
            if overlap == 0:
                continue
            score = overlap / max(1, len(q_tokens | t_tokens))
            if score < similarity_threshold:
                continue
            scored.append({
                "text": text,
                "metadata": chunk.get("metadata") if isinstance(chunk.get("metadata"), dict) else chunk,
                "similarity": float(score)
            })
        scored.sort(key=lambda x: x["similarity"], reverse=True)
        return scored[:k]
def chunk_source_title(chunk_result):
    meta = chunk_result.get("metadata") or {}
    if isinstance(meta, dict):
        return (
            meta.get("titre")
            or meta.get("title")
            or meta.get("source")
            or "Source non specifiee"
        )
    return "Source non specifiee"

def build_system_prompt_from_kb(user_query):
    if not kb.ready:
        kb.refresh()
    top_k = int(os.getenv("KB_TOP_K", "3"))
    threshold = float(os.getenv("KB_SIMILARITY_THRESHOLD", "0.05"))
    results = kb.search(user_query, k=top_k, similarity_threshold=threshold)

    if results:
        context = "\n\n---\n\n".join(
            f"Source: {chunk_source_title(r)}\n{r.get('text', '')}"
            for r in results if r.get('text')
        )
        rag_section = (
            "REGLES POUR CETTE REPONSE (documents trouves dans la base):\n"
            "1) Reponds UNIQUEMENT a partir des faits presents dans les extraits fournis ci-dessous.\n"
            "2) Cite la source quand tu t'appuies sur un extrait (ex: \"D'apres le catalogue...\").\n"
            "3) N'ajoute aucune hypothese, connaissance generale ni interpretation externe.\n"
            "4) Si une information manque dans les extraits, reponds exactement: "
            "\"Je ne dispose pas de cette information dans les documents officiels fournis.\"\n"
            "5) Meme en cas de reformulation de l'utilisateur, n'invente jamais de fait absent.\n\n"
            "INFORMATIONS OFFICIELLES (formation continue ENI-ABT):\n"
            f"{context}"
        )
        return SYSTEM_PROMPT + "\n\n" + rag_section, results

    return (
        SYSTEM_PROMPT + "\n\n"
        "[Contexte: Aucun document pertinent n'a ete trouve pour cette question. "
        "Explique-le poliment, avec bienveillance, et invite l'utilisateur a reformuler sa question "
        "ou a contacter directement le service formation continue ENI-ABT pour des informations specifiques.]",
        []
    )

def strict_official_no_context_reply():
    return (
        "Je ne dispose pas de cette information dans les documents officiels fournis. "
        "Merci de reformuler votre demande ou de contacter le service formation continue ENI-ABT."
    )

kb = ENIKnowledgeBase()

def candidate_models():
    models = [MODEL] + [m for m in FALLBACK_MODELS if m != MODEL]
    seen = set()
    ordered = []
    for m in models:
        if m not in seen:
            ordered.append(m)
            seen.add(m)
    return ordered

# -------------------- ROUTES PAGES --------------------
@app.route('/')
def accueil():
    """Page d'accueil (racine du site)"""
    logger.info("Acces a la page d'accueil")
    return render_template('accueil.html')  # Votre page d'accueil

@app.route('/accueil.html')
def accueil_html():
    """Page d'accueil (lien direct)"""
    return render_template('accueil.html')

@app.route('/presentation.html')
def presentation_html():
    """Page de presentation"""
    return render_template('presentation.html')

@app.route('/formations.html')
def formations_html():
    """Page des formations"""
    return render_template('formations.html')

@app.route('/formation.html')
def formation_html():
    """Page formation (detail)"""
    return render_template('formation.html')

@app.route('/chat')
def chat_page():
    """Page du chatbot (accessible uniquement via /chat)"""
    logger.info("Acces a la page chat")
    return render_template('index.html')  # Votre page de chat

@app.route('/login')
def login_page():
    """Page de connexion"""
    return render_template('login.html', firebase_config={
        'apiKey': FIREBASE_API_KEY,
        'authDomain': FIREBASE_AUTH_DOMAIN,
        'projectId': FIREBASE_PROJECT_ID,
    })

@app.route('/register')
def register_page():
    """Page d'inscription"""
    return render_template('register.html', firebase_config={
        'apiKey': FIREBASE_API_KEY,
        'authDomain': FIREBASE_AUTH_DOMAIN,
        'projectId': FIREBASE_PROJECT_ID,
    })

# -------------------- ROUTES API --------------------
@app.route('/api/chat', methods=['POST'])
def chat_api():
    """Endpoint API pour le chat"""
    logger.info("Requete recue sur /api/chat")
    
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Format JSON attendu'}), 400
        
        message = data.get('message', '').strip()
        messages = data.get('messages', None)
        
        if messages is None:
            if not message:
                return jsonify({'error': 'Message vide'}), 400
            if len(message) > 4000:
                return jsonify({'error': 'Message trop long'}), 400
        
        if not API_KEY:
            return jsonify({'error': 'Cle API non configuree'}), 500

        # Preparer les messages
        if messages is None:
            messages = [
                {'role': 'system', 'content': SYSTEM_PROMPT},
                {'role': 'user', 'content': message}
            ]
        else:
            cleaned = sanitize_client_messages(messages)
            if not cleaned:
                return jsonify({'error': 'messages invalide'}), 400
            if cleaned[0]['role'] != 'system':
                cleaned.insert(0, {'role': 'system', 'content': SYSTEM_PROMPT})
            messages = cleaned

        query_text = message
        if not query_text and messages:
            last_user = next((m for m in reversed(messages) if m.get('role') == 'user'), None)
            query_text = last_user.get('content') if last_user else ''
        rag_prompt, rag_results = build_system_prompt_from_kb(query_text)
        log_event(logging.INFO, "kb_search", query=query_text[:120], hits=len(rag_results))
        messages[0] = {'role': 'system', 'content': rag_prompt}

        messages = normalize_messages_for_model(messages, MODEL)

        # Preparer la requete pour l'API
        headers = {
            'Authorization': f"Bearer {API_KEY}",
            'Content-Type': 'application/json',
            'HTTP-Referer': OPENROUTER_HTTP_REFERER,
            'X-Title': 'Assistant Formation Continue ENI-ABT'
        }
        
        logger.info("Appel a OpenRouter...")
        start_time = time.time()
        response = None
        selected_model = None
        for model_name in candidate_models():
            payload = {
                'model': model_name,
                'messages': messages,
                'temperature': 0.7,
                'max_tokens': 2000
            }
            trial = requests.post(ENDPOINT, headers=headers, json=payload, timeout=30)
            trial.encoding = 'utf-8'
            if trial.status_code == 200:
                response = trial
                selected_model = model_name
                break
            if trial.status_code == 429:
                log_event(logging.WARNING, "openrouter_model_rate_limited", model=model_name)
                continue
            response = trial
            selected_model = model_name
            break
        if response is None:
            return jsonify({'error': 'Tous les modeles sont temporairement indisponibles (rate limit)'}), 503
        response_time = time.time() - start_time
        
        if response.status_code == 200:
            data = response.json()
            reply = None
            if isinstance(data, dict):
                choices = data.get('choices') or []
                if choices and isinstance(choices[0], dict):
                    reply = choices[0].get('message', {}).get('content')

            if not reply:
                logger.error(f"Reponse vide ou invalide: {str(data)[:200]}")
                return jsonify({'error': 'Reponse vide du modele'}), 502

            try:
                from analytics_store import record_chat_event
                record_chat_event(query=query_text, has_answer=len(rag_results) > 0, response_time_ms=int(response_time * 1000))
            except Exception:
                pass

            return jsonify({
                'reply': reply,
                'response_time': round(response_time, 2),
                'model_used': selected_model
            })
        else:
            detail = None
            try:
                err_json = response.json()
                detail = err_json.get('error', {}).get('message')
            except Exception:
                detail = None
            log_event(logging.ERROR, "openrouter_error", status=response.status_code, body=response.text[:200])
            return jsonify({
                'error': f"Erreur API: {response.status_code}" + (f" - {detail}" if detail else "")
            }), response.status_code
            
    except requests.exceptions.Timeout:
        return jsonify({'error': "Delai d'attente depasse"}), 504
    except requests.exceptions.ConnectionError:
        return jsonify({'error': "Erreur de connexion a l'API"}), 503
    except Exception:
        logger.exception("chat_api")
        return jsonify({'error': 'Erreur interne.'}), 500

@app.route('/api/chat/stream', methods=['POST'])
def chat_stream_api():
    """Endpoint API pour le chat en streaming (SSE)"""
    logger.info("Requete recue sur /api/chat/stream")
    
    data = request.get_json() or {}
    messages = data.get('messages', None)
    if not API_KEY:
        return jsonify({'error': 'Cle API non configuree'}), 500
    cleaned = sanitize_client_messages(messages)
    if not cleaned:
        return jsonify({'error': 'messages invalide'}), 400
    if cleaned[0]['role'] != 'system':
        cleaned.insert(0, {'role': 'system', 'content': SYSTEM_PROMPT})
    messages = cleaned

    last_user = next((m for m in reversed(messages) if m.get('role') == 'user'), None)
    query_text = last_user.get('content') if last_user else ''
    rag_prompt, rag_results = build_system_prompt_from_kb(query_text)
    log_event(logging.INFO, "kb_search_stream", query=query_text[:120], hits=len(rag_results))
    messages[0] = {'role': 'system', 'content': rag_prompt}
    if STRICT_OFFICIAL_MODE and not rag_results:
        try:
            from analytics_store import record_chat_event
            record_chat_event(query=query_text, has_answer=False, response_time_ms=0)
        except Exception:
            pass

    _stream_start = time.time()

    messages = normalize_messages_for_model(messages, MODEL)
    
    headers = {
        'Authorization': f"Bearer {API_KEY}",
        'Content-Type': 'application/json',
        'HTTP-Referer': OPENROUTER_HTTP_REFERER,
        'X-Title': 'Assistant Formation Continue ENI-ABT'
    }
    def event_stream():
        try:
            last_error = None
            for model_name in candidate_models():
                payload = {
                    'model': model_name,
                    'messages': messages,
                    'temperature': 0.7,
                    'max_tokens': 2000,
                    'stream': True
                }
                with requests.post(ENDPOINT, headers=headers, json=payload, stream=True, timeout=60) as r:
                    if r.status_code == 200:
                        try:
                            from analytics_store import record_chat_event
                            record_chat_event(query=query_text, has_answer=True, response_time_ms=int((time.time() - _stream_start) * 1000))
                        except Exception:
                            pass
                        yield f"data: {json.dumps({'model_used': model_name})}\n\n"
                        for line in r.iter_lines(decode_unicode=True):
                            if not line:
                                continue
                            if line.startswith('data: '):
                                chunk = line[6:]
                                if chunk.strip() == '[DONE]':
                                    yield "data: {\"done\": true}\n\n"
                                    return
                                try:
                                    chunk_data = json.loads(chunk)
                                    choices = chunk_data.get('choices') or []
                                    if choices:
                                        delta = choices[0].get('delta', {}).get('content')
                                        if delta:
                                            yield f"data: {json.dumps({'delta': delta})}\n\n"
                                except Exception:
                                    continue
                    if r.status_code == 429:
                        log_event(logging.WARNING, "openrouter_stream_model_rate_limited", model=model_name)
                        last_error = f"Erreur API: {r.status_code}"
                        continue
                    last_error = f"Erreur API: {r.status_code}"
                    log_event(logging.ERROR, "openrouter_stream_error", status=r.status_code, body=r.text[:200], model=model_name)
                    break
            if last_error:
                yield f"data: {json.dumps({'error': last_error})}\n\n"
        except Exception:
            logger.exception("chat_stream_api")
            yield f"data: {json.dumps({'error': 'Erreur interne.'})}\n\n"
    
    return Response(stream_with_context(event_stream()), mimetype='text/event-stream; charset=utf-8')

@app.route('/api/chat/feedback', methods=['POST'])
def chat_feedback():
    """Enregistre un avis like/dislike pour le taux de satisfaction."""
    try:
        data = request.get_json() or {}
        query = (data.get('query') or '').strip()
        feedback = (data.get('feedback') or '').lower()
        if feedback not in ('like', 'dislike'):
            return jsonify({'error': 'feedback doit être like ou dislike'}), 400
        from analytics_store import record_feedback
        ok = record_feedback(query=query, feedback=feedback)
        return jsonify({'ok': ok})
    except Exception:
        logger.exception("chat_feedback")
        return jsonify({'error': 'Erreur interne.'}), 500


@app.route('/api/config', methods=['GET'])
def get_config():
    """Endpoint pour verifier la configuration"""
    return jsonify({
        'api_configured': bool(API_KEY),
        'model': MODEL,
        'status': 'ok'
    })

@app.route('/api/time', methods=['GET'])
def get_server_time():
    """Retourne l'heure serveur en UTC pour horodatage client coherent."""
    now_utc = datetime.now(timezone.utc)
    return jsonify({
        'server_epoch_ms': int(now_utc.timestamp() * 1000),
        'server_iso_utc': now_utc.isoformat()
    })

# -------------------- ROUTES STATIQUES --------------------
@app.route('/static/<path:path>')
def serve_static(path):
    """Servir les fichiers statiques"""
    return send_from_directory('static', path)

@app.route('/images/<path:filename>')
def serve_images(filename):
    """Servir les images stockees dans templates/images"""
    images_dir = os.path.join(app.template_folder or 'templates', 'images')
    return send_from_directory(images_dir, filename)

@app.route('/<path:filename>')
def serve_template_assets(filename):
    """Servir les assets (CSS/JS) situes dans templates"""
    if filename.endswith(('.css', '.js')):
        templates_dir = app.template_folder or 'templates'
        fullpath = os.path.join(templates_dir, filename)
        if os.path.isfile(fullpath):
            return send_from_directory(templates_dir, filename)
    return "Not Found", 404

# -------------------- AUTH --------------------
init_auth(app)

# -------------------- ADMIN (accès réservé aux utilisateurs connectés avec rôle admin) --------------------
def _admin_required():
    """Vérifie JWT ou token Firebase + rôle admin pour toutes les routes /admin."""
    if not request.path.startswith('/admin'):
        return None
    from auth.utils import get_token_from_request
    from auth.decorators import _get_user_from_token
    token = get_token_from_request()
    if not token:
        if request.path.startswith('/admin/api/') or request.accept_mimetypes.best == 'application/json':
            return jsonify({'error': 'Authentification requise. Connectez-vous en tant qu\'admin.'}), 401
        return redirect(url_for('accueil'))
    user = _get_user_from_token(token)
    if not user or not user.is_active:
        if request.path.startswith('/admin/api/'):
            return jsonify({'error': 'Compte introuvable ou désactivé.'}), 401
        return redirect(url_for('accueil'))
    role_name = user.role.name if user.role else None
    if role_name != 'admin':
        if request.path.startswith('/admin/api/'):
            return jsonify({'error': 'Accès réservé aux administrateurs.'}), 403
        return redirect(url_for('accueil'))
    request.current_user = user
    return None

@app.before_request
def protect_admin():
    return _admin_required()

init_admin(app)

# -------------------- RUN --------------------
def _local_ip_for_mobile():
    """Retourne l'IP locale du PC pour que l'app mobile puisse joindre le backend (même Wi‑Fi)."""
    try:
        import socket
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0)
        s.connect(('10.255.255.255', 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return None


if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('FLASK_DEBUG', '0') == '1'
    use_ssl = os.getenv('FLASK_SSL', '0') == '1'
    use_wsgi = os.getenv('USE_WSGI', '1') == '1'
    ssl_cert = os.getenv('FLASK_SSL_CERT', 'localhost+1.pem')
    ssl_key = os.getenv('FLASK_SSL_KEY', 'localhost+1-key.pem')
    ssl_context = (ssl_cert, ssl_key) if use_ssl else None
    scheme = 'https' if use_ssl else 'http'
    local_ip = _local_ip_for_mobile()

    print(f"""
    {'='*50}
    Plateforme ENI-ABT - Formation continue
    {'='*50}
    API Key: {'PRESENTE' if API_KEY else 'MANQUANTE'}
    Modele: {MODEL}
    Accueil: {scheme}://localhost:{port}/
    Chat:    {scheme}://localhost:{port}/chat
    API:     {scheme}://localhost:{port}/api/chat
    Admin:   {scheme}://localhost:{port}/admin
    {'='*50}
    App mobile (même Wi‑Fi): dans mobile/.env mettez EXPO_PUBLIC_API_URL=http://{local_ip or 'IP_DU_PC'}:{port}
    Si "Serveur inaccessible": 1) Pare-feu Windows → autoriser le port {port}. 2) Vérifier l'IP avec ipconfig.
    {'='*50}
    
    Navigation:
    - Accueil: {scheme}://localhost:{port}/
    - Chat:    {scheme}://localhost:{port}/chat (accessible depuis le lien)
    - Admin:   {scheme}://localhost:{port}/admin
    
    {'='*50}
    """)

    if use_wsgi and not use_ssl:
        # Serveur WSGI Waitress (recommandé en production, HTTP uniquement)
        import waitress
        print("Serveur WSGI Waitress démarré.")
        waitress.serve(app, host='0.0.0.0', port=port, threads=4, url_scheme='http')
    elif use_wsgi and use_ssl:
        # Waitress ne gère pas SSL : on utilise le serveur de dev Flask avec SSL
        print("ATTENTION: Waitress ne supporte pas SSL. Utilisation du serveur Flask pour HTTPS.")
        print("Pour la production HTTPS, placez un reverse proxy (nginx, Caddy) devant Waitress.")
        app.run(host='0.0.0.0', port=port, debug=debug, ssl_context=ssl_context)
    else:
        # Mode développement sans WSGI
        app.run(host='0.0.0.0', port=port, debug=debug, ssl_context=ssl_context)
