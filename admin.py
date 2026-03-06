# admin.py
import os
import json
import uuid
import pickle
import jwt
from datetime import datetime
from flask import Blueprint, render_template, request, jsonify, session, Response, redirect
from werkzeug.utils import secure_filename
import threading
import queue
import time

# Importer le trainer à la demande (évite chargement torch/sentence_transformers au démarrage)
def _get_trainer():
    from train import KnowledgeBaseTrainer
    return KnowledgeBaseTrainer()

from extensions import db
from models import User
from auth.utils import get_token_from_request, decode_token

# Créer le blueprint admin
admin_bp = Blueprint('admin', __name__, url_prefix='/admin')




def _get_admin_user():
    """Utilise request.current_user si déjà défini par l'app, sinon valide le token (JWT ou Firebase)."""
    user = getattr(request, 'current_user', None)
    if user and user.is_active and user.role and user.role.name == 'admin':
        return user
    token = get_token_from_request()
    if not token:
        return None
    from auth.decorators import _get_user_from_token
    user = _get_user_from_token(token)
    if user and user.is_active and user.role and user.role.name == 'admin':
        request.current_user = user
        return user
    return None


@admin_bp.before_request
def require_admin_auth():
    """Accès admin réservé aux utilisateurs authentifiés avec le rôle admin."""
    user = _get_admin_user()
    if user:
        return None
    if request.path.rstrip('/') == '/admin' and request.method == 'GET':
        return redirect('/login?next=' + request.path)
    return jsonify({'error': 'Authentification requise. Connectez-vous en tant qu\'administrateur.'}), 401

# Configuration
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(PROJECT_ROOT, 'knowledge_base', 'raw')
ALLOWED_EXTENSIONS = {'txt', 'pdf', 'docx', 'doc', 'md', 'csv', 'json', 'html', 'htm', 'xlsx', 'png', 'jpg', 'jpeg'}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Queue pour les messages de progression
training_queues = {}
training_cancel_events = {}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@admin_bp.route('/')
def admin_home():
    """Page d'accueil de l'administration"""
    return render_template('admin/index.html')


@admin_bp.route('/kb')
def admin_kb():
    """Administration de la base de connaissances"""
    return render_template('admin/kb.html')


@admin_bp.route('/users')
def admin_users():
    """Gestion des utilisateurs"""
    return render_template('admin/users.html')


@admin_bp.route('/analytics')
def admin_analytics():
    """Analyse des performances (tableau de bord mensuel, tendances)"""
    return render_template('admin/analytics.html')


@admin_bp.route('/improvements')
def admin_improvements():
    """Améliorations continues : retours négatifs, questions sans réponse, enrichissement proactif."""
    return render_template('admin/improvements.html')


@admin_bp.route('/api/feedback/negative')
def api_feedback_negative():
    """API: Liste des retours négatifs (dislike) non traités."""
    from analytics_store import get_negative_feedback
    month = request.args.get('month', '').strip() or None
    limit = min(int(request.args.get('limit', 80)), 200)
    return jsonify(get_negative_feedback(limit=limit, month=month))


@admin_bp.route('/api/feedback/unanswered')
def api_feedback_unanswered():
    """API: Liste des questions sans réponse."""
    from analytics_store import get_unanswered_questions
    month = request.args.get('month', '').strip() or None
    limit = min(int(request.args.get('limit', 80)), 200)
    return jsonify(get_unanswered_questions(limit=limit, month=month))


@admin_bp.route('/api/feedback/resolve', methods=['POST'])
def api_feedback_resolve():
    """API: Marquer une question comme traitée (correction / info ajoutée)."""
    from analytics_store import mark_feedback_resolved
    data = request.json or {}
    query = (data.get('query') or '').strip()
    if not query:
        return jsonify({'error': 'query manquante'}), 400
    if mark_feedback_resolved(query):
        return jsonify({'success': True})
    return jsonify({'success': False}), 400


@admin_bp.route('/api/improvements/overview')
def api_improvements_overview():
    """API: Vue d’ensemble (comptages + échantillons) pour la page Améliorations."""
    from analytics_store import get_improvements_overview
    return jsonify(get_improvements_overview())


@admin_bp.route('/api/improvements/seasonal-themes')
def api_seasonal_themes():
    """API: Thèmes saisonniers à anticiper (inscriptions, examens, etc.)."""
    themes = [
        {'id': 'inscriptions', 'label': 'Inscriptions et admissions', 'period': 'Janvier–septembre', 'keywords': 'inscription, admission, dossier, calendrier'},
        {'id': 'examens', 'label': 'Examens et partiels', 'period': 'Décembre–janvier, mai–juin', 'keywords': 'examen, partiel, session, rattrapage'},
        {'id': 'rentree', 'label': 'Rentrée scolaire', 'period': 'Septembre', 'keywords': 'rentrée, emploi du temps, cours'},
        {'id': 'bourses', 'label': 'Bourses et aides', 'period': 'Septembre–décembre', 'keywords': 'bourse, CROUS, aide'},
        {'id': 'stages', 'label': 'Stages et alternance', 'period': 'Toute l\'année', 'keywords': 'stage, alternance, convention'},
    ]
    return jsonify(themes)


@admin_bp.route('/api/categories')
def get_categories():
    """API: Liste des catégories (id -> libellé)."""
    from train import KnowledgeBaseTrainer
    return jsonify({
        cid: label for cid, (label, _) in KnowledgeBaseTrainer.CATEGORIES.items()
    })

@admin_bp.route('/api/analytics')
def get_analytics_api():
    """API: Tableau de bord mensuel et tendances (questions, satisfaction, temps, sujets, affluence)."""
    from analytics_store import get_analytics
    month = request.args.get('month', '').strip() or None
    return jsonify(get_analytics(month=month))


@admin_bp.route('/api/tags')
def get_tags():
    """API: Système de tags (thématiques, temporels, géographiques)."""
    from train import KnowledgeBaseTrainer
    return jsonify({
        'thematic': list(KnowledgeBaseTrainer.TAG_THEMATIC.keys()),
        'temporal': ['archive', '2025', '2026'],
        'geographic': list(KnowledgeBaseTrainer.TAG_GEOGRAPHIC.keys()),
    })

@admin_bp.route('/api/stats')
def get_stats():
    """API: Obtenir les statistiques"""
    trainer = _get_trainer()
    stats = trainer.get_stats()
    return jsonify(stats)

@admin_bp.route('/api/documents', methods=['GET'])
def get_documents():
    """API: Récupérer tous les documents (metadata + donnees_eni + in_index)"""
    trainer = _get_trainer()
    documents = trainer.get_documents_for_training()
    doc_ids_in_index = trainer.get_doc_ids_in_index()
    for d in documents:
        d['in_index'] = d.get('id') in doc_ids_in_index
    return jsonify(documents)


@admin_bp.route('/api/sources', methods=['GET'])
def get_sources():
    """API: Liste des sources avec métadonnées (titre, source, dates, auteur, format, catégorie, mots-clés)"""
    trainer = _get_trainer()
    sources = trainer.get_sources_with_metadata()
    return jsonify(sources)

@admin_bp.route('/api/documents', methods=['POST'])
def add_document():
    """API: Ajouter un document texte"""
    data = request.json or {}
    if not isinstance(data, dict):
        return jsonify({'error': 'Payload JSON invalide'}), 400
    
    # Charger les documents existants
    trainer = _get_trainer()
    documents = trainer.load_documents_from_db()
    
    source = (data.get('source') or '').strip()
    content = data.get('content', '')
    requested_type = (data.get('type') or '').strip().lower()
    if requested_type not in ('text', 'url'):
        requested_type = 'url' if source.startswith(('http://', 'https://')) and not content else 'text'

    # Créer le nouveau document
    author = (data.get('author') or data.get('auteur') or '').strip() or None
    keywords = data.get('keywords') or data.get('mots_cles')
    if isinstance(keywords, str):
        keywords = [k.strip() for k in keywords.split(',') if k.strip()]
    if not isinstance(keywords, list):
        keywords = []
    new_doc = {
        'id': str(uuid.uuid4()),
        'title': data.get('title', 'Sans titre'),
        'category': data.get('category', 'autre'),
        'source': source,
        'content': content,
        'type': requested_type,
        'author': author,
        'keywords': keywords,
        'created_at': datetime.now().isoformat(),
        'updated_at': datetime.now().isoformat()
    }
    
    documents.append(new_doc)
    
    # Sauvegarder
    docs_metadata_path = os.path.join(trainer.processed_dir, "documents_metadata.json")
    with open(docs_metadata_path, 'w', encoding='utf-8') as f:
        json.dump({
            'documents': documents,
            'last_update': datetime.now().isoformat(),
            'version': '1.0'
        }, f, indent=2, ensure_ascii=False)
    
    return jsonify({'success': True, 'document': new_doc})

@admin_bp.route('/api/documents/<doc_id>', methods=['PUT'])
def update_document(doc_id):
    """API: Modifier un document existant"""
    data = request.json or {}
    if not isinstance(data, dict):
        return jsonify({'error': 'Payload JSON invalide'}), 400

    trainer = _get_trainer()
    documents = trainer.load_documents_from_db()

    target = next((doc for doc in documents if doc.get('id') == doc_id), None)
    if not target:
        return jsonify({'error': 'Document introuvable'}), 404

    if 'title' in data:
        target['title'] = (data.get('title') or '').strip() or target.get('title', 'Sans titre')
    if 'category' in data:
        target['category'] = (data.get('category') or '').strip() or target.get('category', 'autre')
    if 'source' in data:
        target['source'] = (data.get('source') or '').strip()
    if 'author' in data or 'auteur' in data:
        target['author'] = (data.get('author') or data.get('auteur') or '').strip() or None
    if 'keywords' in data or 'mots_cles' in data:
        kw = data.get('keywords') or data.get('mots_cles')
        target['keywords'] = [k.strip() for k in (kw.split(',') if isinstance(kw, str) else (kw or [])) if k.strip()]
    if target.get('type') == 'text' and 'content' in data:
        target['content'] = data.get('content') or ''
    target['updated_at'] = datetime.now().isoformat()

    docs_metadata_path = os.path.join(trainer.processed_dir, "documents_metadata.json")
    with open(docs_metadata_path, 'w', encoding='utf-8') as f:
        json.dump({
            'documents': documents,
            'last_update': datetime.now().isoformat(),
            'version': '1.0'
        }, f, indent=2, ensure_ascii=False)

    return jsonify({'success': True, 'document': target})

@admin_bp.route('/api/documents/<doc_id>', methods=['DELETE'])
def delete_document(doc_id):
    """API: Supprimer un document"""
    trainer = _get_trainer()
    documents = trainer.load_documents_from_db()
    
    # Filtrer pour supprimer le document
    documents = [doc for doc in documents if doc.get('id') != doc_id]
    
    # Sauvegarder
    docs_metadata_path = os.path.join(trainer.processed_dir, "documents_metadata.json")
    with open(docs_metadata_path, 'w', encoding='utf-8') as f:
        json.dump({
            'documents': documents,
            'last_update': datetime.now().isoformat(),
            'version': '1.0'
        }, f, indent=2, ensure_ascii=False)
    
    return jsonify({'success': True})

@admin_bp.route('/api/upload', methods=['POST'])
def upload_files():
    """API: Uploader des fichiers"""
    if 'files' not in request.files:
        return jsonify({'error': 'Aucun fichier'}), 400
    
    files = request.files.getlist('files')
    category = request.form.get('category', 'autre')
    
    trainer = _get_trainer()
    documents = trainer.load_documents_from_db()
    uploaded_files = []
    rejected_files = []
    
    for file in files:
        if not file or not file.filename:
            continue
        if file and allowed_file(file.filename):
            file_size = file.content_length
            if file_size is None:
                pos = file.stream.tell()
                file.stream.seek(0, os.SEEK_END)
                file_size = file.stream.tell()
                file.stream.seek(pos, os.SEEK_SET)

            if file_size > MAX_FILE_SIZE:
                rejected_files.append({
                    'file': file.filename,
                    'reason': 'Fichier trop volumineux (max 10 MB)'
                })
                continue

            # Securiser le nom
            filename = secure_filename(file.filename)
            if not filename:
                continue
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            unique_filename = f"{timestamp}_{filename}"
            filepath = os.path.join(UPLOAD_FOLDER, unique_filename)
            
            # Sauvegarder le fichier
            file.save(filepath)
            
            # Créer l'entrée document
            doc = {
                'id': str(uuid.uuid4()),
                'title': filename,
                'category': category,
                'source': filepath,
                'filepath': filepath,
                'type': 'file',
                'created_at': datetime.now().isoformat(),
                'updated_at': datetime.now().isoformat()
            }
            
            documents.append(doc)
            uploaded_files.append(filename)
        else:
            rejected_files.append({
                'file': file.filename,
                'reason': 'Extension non autorisee'
            })
    
    # Sauvegarder la base de documents
    docs_metadata_path = os.path.join(trainer.processed_dir, "documents_metadata.json")
    with open(docs_metadata_path, 'w', encoding='utf-8') as f:
        json.dump({
            'documents': documents,
            'last_update': datetime.now().isoformat(),
            'version': '1.0'
        }, f, indent=2, ensure_ascii=False)
    
    return jsonify({
        'success': True,
        'count': len(uploaded_files),
        'files': uploaded_files,
        'rejected': rejected_files
    })

@admin_bp.route('/api/train', methods=['POST'])
def train():
    """API: Lancer l'entraînement (SSE). Options: document_id (un seul), document_ids (liste)."""
    document_id = None
    document_ids = None
    try:
        data = request.get_json(silent=True) or {}
        document_id = (data.get('document_id') or '').strip() or None
        ids = data.get('document_ids')
        if isinstance(ids, list) and ids:
            document_ids = [str(x).strip() for x in ids if x]
    except Exception:
        pass

    def generate():
        queue_id = str(uuid.uuid4())
        training_queues[queue_id] = queue.Queue()
        training_cancel_events[queue_id] = threading.Event()
        yield f"data: {json.dumps({'queue_id': queue_id})}\n\n"
        
        def progress_callback(progress, message, **kwargs):
            msg = {'progress': progress, 'message': message}
            msg.update(kwargs)
            training_queues[queue_id].put(msg)
        
        def train_thread():
            trainer = _get_trainer()
            documents = trainer.get_documents_for_training()
            sought_ids = None
            if document_ids:
                sought_ids = set(str(x) for x in document_ids)
                documents = [d for d in documents if str(d.get('id', '')) in sought_ids]
            elif document_id:
                sid = str(document_id)
                sought_ids = {sid}
                documents = [d for d in documents if str(d.get('id', '')) == sid]
            if sought_ids and not documents:
                training_queues[queue_id].put({
                    'progress': 0,
                    'message': f"Documents introuvables (IDs: {list(sought_ids)[:5]}{'...' if len(sought_ids) > 5 else ''}). Verifiez que les documents sont bien enregistres.",
                    'complete': True,
                    'error': True
                })
                return

            if not documents:
                training_queues[queue_id].put({
                    'progress': 0,
                    'message': "Aucun document a traiter",
                    'complete': True,
                    'error': True
                })
                return

            cancel_event = training_cancel_events.get(queue_id)
            result = trainer.train(documents, progress_callback, cancel_event=cancel_event)
            if result.get('success'):
                training_queues[queue_id].put({
                    'progress': 100,
                    'message': "Entrainement termine !",
                    'complete': True,
                    'result': result
                })
            elif result.get('cancelled'):
                training_queues[queue_id].put({
                    'progress': 0,
                    'message': "Entrainement arrete par l'utilisateur.",
                    'complete': True,
                    'cancelled': True,
                    'error': True,
                    'result': result
                })
            else:
                training_queues[queue_id].put({
                    'progress': 0,
                    'message': f"Echec de l'entrainement: {result.get('error', 'erreur inconnue')}",
                    'complete': True,
                    'error': True,
                    'result': result
                })
        
        thread = threading.Thread(target=train_thread)
        thread.start()
        
        # Envoyer les messages SSE
        while True:
            try:
                msg = training_queues[queue_id].get(timeout=1)
                yield f"data: {json.dumps(msg)}\n\n"
                
                if msg.get('complete'):
                    break
            except queue.Empty:
                # Timeout, envoyer un heartbeat
                yield f"data: {json.dumps({'heartbeat': True})}\n\n"
        
        # Nettoyer
        training_queues.pop(queue_id, None)
        training_cancel_events.pop(queue_id, None)
    
    return Response(generate(), mimetype='text/event-stream')

@admin_bp.route('/api/train/stop', methods=['POST'])
def stop_train():
    """API: Arrêter un entraînement en cours"""
    data = request.json or {}
    queue_id = (data.get('queue_id') or '').strip()
    if not queue_id:
        return jsonify({'error': 'queue_id requis'}), 400
    evt = training_cancel_events.get(queue_id)
    if evt is None:
        return jsonify({'error': 'entrainement introuvable ou deja termine'}), 404
    evt.set()
    return jsonify({'success': True, 'queue_id': queue_id})

@admin_bp.route('/api/train/preview', methods=['GET'])
def train_preview():
    """API: Aperçu de l'entraînement"""
    trainer = _get_trainer()
    documents = trainer.get_documents_for_training()

    # Estimer le nombre de chunks en tenant compte des fichiers/URLs.
    estimated_chunks = 0
    for doc in documents:
        text = ""
        doc_type = (doc.get('type') or '').strip().lower()
        source = (doc.get('source') or '').strip()
        filepath = trainer.resolve_document_path(doc.get('filepath', ''))
        if doc_type == 'file' and filepath and os.path.exists(filepath):
            text = trainer.extract_text_from_file(filepath)
        elif doc_type == 'url' and source:
            text = trainer.extract_text_from_url(source)
        elif not doc.get('content') and source.startswith(('http://', 'https://')):
            text = trainer.extract_text_from_url(source)
        else:
            text = doc.get('content', '')
        if text:
            estimated_chunks += len(trainer.text_splitter.split_text(text))
    
    return jsonify({
        'documents_count': len(documents),
        'estimated_chunks': estimated_chunks,
        'new_documents': len(documents),  # À améliorer avec versionning
        'modified_documents': 0
    })

# Fonction pour enregistrer le blueprint dans l'app principale
def init_admin(app):
    app.register_blueprint(admin_bp)


