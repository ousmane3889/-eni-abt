# analytics_store.py - Stockage des événements chat pour tableau de bord performances
import os
import json
import re
from datetime import datetime, timedelta, timezone
from collections import defaultdict

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
ANALYTICS_DIR = os.path.join(PROJECT_ROOT, "knowledge_base", "analytics")
USAGE_FILE = os.path.join(ANALYTICS_DIR, "usage.json")
RESOLVED_FILE = os.path.join(ANALYTICS_DIR, "resolved_feedback.json")
MAX_EVENTS = 10000
KEEP_DAYS = 90


def _utcnow():
    return datetime.now(timezone.utc)


def _iso_utc(dt=None):
    dt = dt or _utcnow()
    return dt.isoformat().replace("+00:00", "Z")


def _normalize_query(q):
    """Normalise une question pour regroupement et résolution."""
    if not q or not isinstance(q, str):
        return ""
    return " ".join((q.strip().lower())[:300].split())


def _load_resolved():
    _ensure_dir()
    if not os.path.exists(RESOLVED_FILE):
        return []
    try:
        with open(RESOLVED_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("resolved", []) if isinstance(data, dict) else []
    except Exception:
        return []


def _save_resolved(entries):
    _ensure_dir()
    with open(RESOLVED_FILE, "w", encoding="utf-8") as f:
        json.dump({"resolved": entries, "updated": _iso_utc()}, f, indent=2, ensure_ascii=False)


def get_resolved_set():
    """Ensemble des questions déjà traitées (normalisées)."""
    return {e.get("query_norm") or _normalize_query(e.get("query") or "") for e in _load_resolved() if e}


def mark_feedback_resolved(query):
    """Marque une question comme traitée (correction / info ajoutée)."""
    norm = _normalize_query(query)
    if not norm:
        return False
    try:
        entries = _load_resolved()
        entries.append({"query": (query or "")[:500], "query_norm": norm, "resolved_at": _iso_utc()})
        _save_resolved(entries[-500:])
        return True
    except Exception:
        return False


def _ensure_dir():
    os.makedirs(ANALYTICS_DIR, exist_ok=True)


def _load():
    _ensure_dir()
    if not os.path.exists(USAGE_FILE):
        return {"events": [], "version": 1}
    try:
        with open(USAGE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"events": [], "version": 1}


def _save(data):
    _ensure_dir()
    events = data.get("events", [])
    cutoff = _iso_utc(_utcnow() - timedelta(days=KEEP_DAYS))
    events = [e for e in events if (e.get("date") or "") >= cutoff][-MAX_EVENTS:]
    data["events"] = events
    with open(USAGE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def record_chat_event(query=None, has_answer=True, response_time_ms=0, feedback=None):
    """Enregistre un événement chat (appelé depuis l'API chat)."""
    try:
        data = _load()
        events = data.get("events", [])
        events.append({
            "date": _iso_utc(),
            "query": (query or "")[:500],
            "has_answer": bool(has_answer),
            "response_time_ms": int(response_time_ms),
            "feedback": feedback,
        })
        data["events"] = events
        _save(data)
    except Exception:
        pass


def record_feedback(query=None, feedback="like"):
    """Enregistre un avis (like/dislike) sur la dernière question correspondante.
    Met à jour un événement existant (10 min) ou crée un nouvel événement si aucun ne correspond."""
    if feedback not in ("like", "dislike"):
        return False
    try:
        data = _load()
        events = data.get("events", [])
        now = _utcnow()
        cutoff = _iso_utc(now - timedelta(minutes=10))
        q = (query or "").strip()[:200]
        if q:
            for i in range(len(events) - 1, -1, -1):
                e = events[i]
                if (e.get("date") or "") < cutoff:
                    break
                if (e.get("query") or "").strip()[:200] == q:
                    e["feedback"] = feedback
                    _save(data)
                    return True
        events.append({
            "date": _iso_utc(now),
            "query": (query or "")[:500],
            "has_answer": True,
            "response_time_ms": 0,
            "feedback": feedback,
        })
        _save(data)
        return True
    except Exception:
        return False


def _month_key(iso_date):
    if not iso_date:
        return None
    try:
        return iso_date[:7]
    except Exception:
        return None


def _extract_topic(query):
    """Extrait un thème simplifié depuis la question (mots-clés courts)."""
    if not query or len(query) < 3:
        return "autre"
    q = query.lower().strip()
    themes = [
        ("inscription", "Inscription"),
        ("concours", "Concours"),
        ("bourse", "Bourse"),
        ("logement", "Logement"),
        ("calendrier", "Calendrier"),
        ("formation", "Formation"),
        ("examen", "Examen"),
        ("scolarité", "Scolarité"),
        ("contact", "Contact"),
        ("admission", "Admission"),
        ("frais", "Frais"),
        ("stage", "Stage"),
    ]
    for kw, label in themes:
        if kw in q:
            return label
    words = re.findall(r"[a-zA-Z\u00C0-\u017F]{4,}", q)
    return words[0][:20] if words else "autre"


def get_analytics(month=None):
    """Retourne les stats mensuelles et tendances pour l'API admin."""
    data = _load()
    events = data.get("events", [])
    now = _utcnow()
    month = month or now.strftime("%Y-%m")

    monthly = {
        "questions_total": 0,
        "satisfaction_rate": None,
        "unanswered": 0,
        "avg_response_time_sec": None,
    }
    month_events = [e for e in events if _month_key(e.get("date")) == month]
    response_times = []
    satisfaction_likes = 0
    satisfaction_total = 0

    for e in month_events:
        monthly["questions_total"] += 1
        if not e.get("has_answer", True):
            monthly["unanswered"] += 1
        rt = e.get("response_time_ms")
        if rt is not None:
            response_times.append(rt / 1000.0)
        fb = e.get("feedback")
        if fb is not None:
            satisfaction_total += 1
            if fb in ("like", "1", 1, True):
                satisfaction_likes += 1

    if satisfaction_total > 0:
        monthly["satisfaction_rate"] = satisfaction_likes / satisfaction_total
    if response_times:
        monthly["avg_response_time_sec"] = sum(response_times) / len(response_times)

    topic_counts = defaultdict(int)
    for e in month_events:
        topic = _extract_topic(e.get("query"))
        topic_counts[topic] += 1
    popular_topics = [{"label": k, "topic": k, "count": v} for k, v in sorted(topic_counts.items(), key=lambda x: -x[1]) if k != "autre"][:15]

    all_topics_ever = set()
    new_types = []
    for e in events[-500:]:
        t = _extract_topic(e.get("query"))
        if t != "autre" and t not in all_topics_ever:
            all_topics_ever.add(t)
            new_types.append({"label": t, "type": t})
    new_types = new_types[-10:]

    hour_counts = defaultdict(int)
    for e in month_events:
        d = e.get("date") or ""
        if len(d) >= 13:
            try:
                h = int(d[11:13])
                hour_counts[h] += 1
            except ValueError:
                pass
    peak_periods = []
    for h in range(24):
        c = hour_counts.get(h, 0)
        if c > 0:
            peak_periods.append({"period": f"{h}h-{h+1}h", "label": f"{h}h-{h+1}h", "count": c})
    peak_periods.sort(key=lambda x: -x["count"])

    _mois_fr = ["", "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
    try:
        y, m = month.split("-")[0], int(month.split("-")[1])
        month_label = f"{_mois_fr[m]} {y}"
    except Exception:
        month_label = month

    return {
        "monthly": monthly,
        "trends": {
            "popular_topics": popular_topics,
            "new_question_types": new_types,
            "peak_periods": peak_periods[:12],
        },
        "month_label": month_label,
        "month": month,
    }


def get_negative_feedback(limit=80, month=None):
    """Liste les retours négatifs (dislike) non encore traités, les plus récents en premier."""
    data = _load()
    events = data.get("events", [])
    resolved = get_resolved_set()
    out = []
    seen_norm = set()
    for e in reversed(events):
        if month and _month_key(e.get("date")) != month:
            continue
        fb = e.get("feedback")
        if fb not in ("dislike", "0", 0, False):
            continue
        q = (e.get("query") or "").strip()
        norm = _normalize_query(q)
        if norm in resolved or norm in seen_norm:
            continue
        seen_norm.add(norm)
        out.append({
            "query": q[:500],
            "query_norm": norm,
            "date": e.get("date"),
            "has_answer": e.get("has_answer", True),
            "response_time_ms": e.get("response_time_ms"),
        })
        if len(out) >= limit:
            break
    return out


def get_unanswered_questions(limit=80, month=None):
    """Liste les questions sans réponse (has_answer=False) non traitées."""
    data = _load()
    events = data.get("events", [])
    resolved = get_resolved_set()
    out = []
    seen_norm = set()
    for e in reversed(events):
        if month and _month_key(e.get("date")) != month:
            continue
        if e.get("has_answer", True):
            continue
        q = (e.get("query") or "").strip()
        norm = _normalize_query(q)
        if norm in resolved or norm in seen_norm:
            continue
        seen_norm.add(norm)
        out.append({
            "query": q[:500],
            "query_norm": norm,
            "date": e.get("date"),
        })
        if len(out) >= limit:
            break
    return out


def get_improvements_overview():
    """Vue d’ensemble pour la page Améliorations continues (comptages)."""
    neg = get_negative_feedback(limit=500)
    unans = get_unanswered_questions(limit=500)
    return {
        "negative_count": len(neg),
        "unanswered_count": len(unans),
        "negative_sample": neg[:15],
        "unanswered_sample": unans[:15],
    }
