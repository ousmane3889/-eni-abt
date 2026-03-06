# auth/admin_routes.py - Gestion des utilisateurs (admin)
import logging
from datetime import datetime, timezone
from flask import Blueprint, request, jsonify
from extensions import db
from models import User, Role, Session, LoginHistory
from .decorators import admin_required
from .utils import hash_password, validate_password, sanitize_string, validate_email, validate_username

logger = logging.getLogger(__name__)
auth_admin_bp = Blueprint('auth_admin', __name__)


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


# -------------------- GET /auth/users --------------------
@auth_admin_bp.route('/users', methods=['GET'])
@admin_required
def list_users():
    limit = min(int(request.args.get('limit', 20)), 100)
    offset = int(request.args.get('offset', 0))
    role = request.args.get('role', '').strip()
    status = request.args.get('status', '')  # connected, disconnected, active, inactive, all
    search = request.args.get('search', '').strip()
    now = _utcnow()

    q = User.query
    if role:
        r = Role.query.filter_by(name=role).first()
        if r:
            q = q.filter_by(role_id=r.id)
    if status == 'active':
        q = q.filter_by(is_active=True)
    elif status == 'inactive':
        q = q.filter_by(is_active=False)
    elif status == 'connected':
        # Utilisateurs ayant au moins une session non expirée
        q = q.join(Session).filter(Session.expires_at > now).distinct()
    elif status == 'disconnected':
        # Utilisateurs sans session non expirée (sous-requête)
        subq = db.session.query(Session.user_id).filter(Session.expires_at > now).distinct()
        q = q.filter(~User.id.in_(subq))
    if search:
        q = q.filter(
            db.or_(
                User.username.ilike(f'%{search}%'),
                User.email.ilike(f'%{search}%'),
                User.first_name.ilike(f'%{search}%'),
                User.last_name.ilike(f'%{search}%'),
            )
        )
    total = q.count()
    users = q.order_by(User.created_at.desc()).offset(offset).limit(limit).all()
    # Utilisateurs actuellement connectés (session non expirée)
    connected_ids = {r[0] for r in db.session.query(Session.user_id).filter(Session.expires_at > now).distinct().all()}
    users_data = []
    for u in users:
        d = u.to_dict()
        d['is_connected'] = u.id in connected_ids
        users_data.append(d)
    return jsonify({
        'users': users_data,
        'total': total,
        'limit': limit,
        'offset': offset,
    }), 200


# -------------------- POST /auth/users (admin create) --------------------
@auth_admin_bp.route('/users', methods=['POST'])
@admin_required
def create_user():
    data = request.get_json() or {}
    username = sanitize_string(data.get('username', ''), 80)
    email = sanitize_string(data.get('email', ''), 120).lower()
    password = data.get('password', '')
    role_name = sanitize_string(data.get('role', 'user'), 50) or 'user'
    first_name = sanitize_string(data.get('first_name', ''), 80)
    last_name = sanitize_string(data.get('last_name', ''), 80)
    student_number = sanitize_string(data.get('student_number', ''), 50)
    programme = sanitize_string(data.get('programme', ''), 120)
    is_active = data.get('is_active', True)
    if isinstance(is_active, str):
        is_active = is_active.lower() in ('1', 'true', 'yes')

    if not username:
        return jsonify({'error': 'Nom d\'utilisateur requis.'}), 400
    if not validate_username(username):
        return jsonify({'error': 'Nom d\'utilisateur invalide.'}), 400
    if not email:
        return jsonify({'error': 'Email requis.'}), 400
    if not validate_email(email):
        return jsonify({'error': 'Email invalide.'}), 400
    if not password:
        return jsonify({'error': 'Mot de passe requis.'}), 400
    ok, msg = validate_password(password)
    if not ok:
        return jsonify({'error': msg}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Ce nom d\'utilisateur existe déjà.'}), 409
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Cet email existe déjà.'}), 409

    role = Role.query.filter_by(name=role_name).first()
    if not role:
        role = Role.query.filter_by(name='user').first()
    if not role:
        return jsonify({'error': 'Rôle invalide.'}), 400

    user = User(
        username=username,
        email=email,
        password_hash=hash_password(password),
        role_id=role.id,
        first_name=first_name or None,
        last_name=last_name or None,
        student_number=student_number or None,
        programme=programme or None,
        is_active=is_active,
    )
    db.session.add(user)
    db.session.commit()
    logger.info("Utilisateur créé par admin", extra={'user_id': user.id, 'by': request.current_user.id})
    return jsonify({'message': 'Utilisateur créé.', 'user': user.to_dict()}), 201


# -------------------- GET /auth/users/<id> --------------------
@auth_admin_bp.route('/users/<int:user_id>', methods=['GET'])
@admin_required
def get_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'Utilisateur introuvable.'}), 404
    return jsonify({'user': user.to_dict()}), 200


# -------------------- PUT /auth/users/<id> --------------------
@auth_admin_bp.route('/users/<int:user_id>', methods=['PUT'])
@admin_required
def update_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'Utilisateur introuvable.'}), 404
    data = request.get_json() or {}

    if 'role' in data:
        r = Role.query.filter_by(name=sanitize_string(data['role'], 50)).first()
        if r:
            user.role_id = r.id
    if 'is_active' in data:
        user.is_active = data['is_active'] in (True, '1', 'true', 'yes')
    if 'first_name' in data:
        user.first_name = sanitize_string(data['first_name'], 80) or None
    if 'last_name' in data:
        user.last_name = sanitize_string(data['last_name'], 80) or None
    if 'student_number' in data:
        user.student_number = sanitize_string(data['student_number'], 50) or None
    if 'programme' in data:
        user.programme = sanitize_string(data['programme'], 120) or None
    if 'username' in data:
        un = sanitize_string(data['username'], 80)
        if not validate_username(un):
            return jsonify({'error': 'Nom d\'utilisateur invalide.'}), 400
        other = User.query.filter_by(username=un).first()
        if other and other.id != user.id:
            return jsonify({'error': 'Ce nom d\'utilisateur est déjà utilisé.'}), 409
        user.username = un
    if 'email' in data:
        email = sanitize_string(data['email'], 120).lower()
        if not validate_email(email):
            return jsonify({'error': 'Email invalide.'}), 400
        other = User.query.filter_by(email=email).first()
        if other and other.id != user.id:
            return jsonify({'error': 'Cet email est déjà utilisé.'}), 409
        user.email = email

    user.updated_at = _utcnow()
    db.session.commit()
    return jsonify({'message': 'Utilisateur mis à jour.', 'user': user.to_dict()}), 200


# -------------------- DELETE /auth/users/<id> --------------------
@auth_admin_bp.route('/users/<int:user_id>', methods=['DELETE'])
@admin_required
def delete_user(user_id):
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'Utilisateur introuvable.'}), 404
    if user.id == request.current_user.id:
        return jsonify({'error': 'Vous ne pouvez pas supprimer votre propre compte.'}), 400
    # Désactivation logique (on peut faire delete() pour suppression physique)
    user.is_active = False
    user.updated_at = _utcnow()
    Session.query.filter_by(user_id=user.id).delete()
    db.session.commit()
    logger.info("Utilisateur désactivé", extra={'user_id': user_id, 'by': request.current_user.id})
    return jsonify({'message': 'Utilisateur désactivé.'}), 200


# -------------------- GET /auth/user-stats --------------------
@auth_admin_bp.route('/user-stats', methods=['GET'])
@admin_required
def user_stats():
    """Statistiques utilisateurs pour le tableau de bord admin."""
    from datetime import timedelta
    from sqlalchemy import func

    total = User.query.count()
    # Actifs = utilisateurs en cours de connexion (au moins une session non expirée)
    now = _utcnow()
    active = db.session.query(Session.user_id).filter(Session.expires_at > now).distinct().count()
    inactive = User.query.filter_by(is_active=False).count()
    # Nouveaux utilisateurs (30 derniers jours)
    since = _utcnow() - timedelta(days=30)
    new_this_month = User.query.filter(User.created_at >= since).count()
    # Connexions aujourd'hui (via login_history)
    today_start = _utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    logins_today = LoginHistory.query.filter(
        LoginHistory.created_at >= today_start,
        LoginHistory.success == True
    ).count()
    # Répartition par rôle
    by_role = db.session.query(Role.name, func.count(User.id)).join(User).group_by(Role.name).all()
    roles_count = {r[0]: r[1] for r in by_role}

    return jsonify({
        'total': total,
        'active': active,
        'inactive': inactive,
        'new_this_month': new_this_month,
        'logins_today': logins_today,
        'by_role': roles_count,
    }), 200


# -------------------- GET /auth/login-history --------------------
@auth_admin_bp.route('/login-history', methods=['GET'])
@admin_required
def login_history():
    limit = min(int(request.args.get('limit', 50)), 200)
    offset = int(request.args.get('offset', 0))
    user_id = request.args.get('user_id', type=int)
    success_filter = request.args.get('success', '')  # 'true', 'false', ou vide = tous
    search = request.args.get('search', '').strip()

    q = LoginHistory.query
    if user_id:
        q = q.filter_by(user_id=user_id)
    if success_filter == 'true':
        q = q.filter_by(success=True)
    elif success_filter == 'false':
        q = q.filter_by(success=False)
    if search:
        q = q.filter(LoginHistory.username_or_email.ilike(f'%{search}%'))
    total = q.count()
    entries = q.order_by(LoginHistory.created_at.desc()).offset(offset).limit(limit).all()
    return jsonify({
        'history': [
            {
                'id': e.id,
                'user_id': e.user_id,
                'username_or_email': e.username_or_email,
                'ip_address': e.ip_address,
                'user_agent': (e.user_agent or '')[:200],
                'success': e.success,
                'created_at': e.created_at.isoformat() if e.created_at else None,
            }
            for e in entries
        ],
        'total': total,
        'limit': limit,
        'offset': offset,
    }), 200
