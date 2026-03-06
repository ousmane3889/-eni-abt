const messagesEl = document.getElementById('messages');
const form = document.getElementById('chat-form');
const input = document.getElementById('message-input');
const resetBtn = document.getElementById('reset-btn');
const stopBtn = document.getElementById('stop-btn');
const statusEl = document.getElementById('status');
const convoList = document.getElementById('conversation-list');
const newConvoBtn = document.getElementById('new-convo-btn');
const appEl = document.getElementById('app');
const sidebarToggleBtn = document.getElementById('sidebar-toggle-btn');

const STORAGE_KEY = 'eni_chat_conversations';
const STORAGE_ACTIVE = 'eni_chat_active';
const STORAGE_SIDEBAR = 'eni_chat_sidebar_hidden';

let isWaiting = false;
let abortController = null;
let openMenuId = null;

const state = {
    conversations: [],
    activeId: null,
    serverTimeOffsetMs: 0
};

document.addEventListener('DOMContentLoaded', async () => {
    await syncServerTime();
    loadSidebarState();
    loadConversations();
    checkConfig();
    setupEventListeners();
    renderConversations();
    renderMessages();
});

async function syncServerTime() {
    try {
        const start = Date.now();
        const res = await fetch('/api/time', { cache: 'no-store' });
        if (!res.ok) return;
        const data = await res.json();
        const end = Date.now();
        const serverMs = Number(data.server_epoch_ms);
        if (!Number.isFinite(serverMs)) return;
        const clientMidpoint = Math.round((start + end) / 2);
        state.serverTimeOffsetMs = serverMs - clientMidpoint;
    } catch (_e) {
        state.serverTimeOffsetMs = 0;
    }
}

function nowMs() {
    return Date.now() + (state.serverTimeOffsetMs || 0);
}

function setupEventListeners() {
    form.addEventListener('submit', handleSubmit);
    resetBtn.addEventListener('click', handleReset);
    stopBtn.addEventListener('click', handleStop);
    newConvoBtn.addEventListener('click', createConversation);
    if (sidebarToggleBtn) sidebarToggleBtn.addEventListener('click', toggleSidebar);

    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            form.dispatchEvent(new Event('submit'));
        }
    });

    document.addEventListener('click', (e) => {
        if (!e.target.closest('.convo-actions')) {
            openMenuId = null;
            renderConversations();
        }
    });
}

function loadSidebarState() {
    const hidden = localStorage.getItem(STORAGE_SIDEBAR) === '1';
    setSidebarHidden(hidden);
}

function setSidebarHidden(hidden) {
    if (!appEl || !sidebarToggleBtn) return;
    appEl.classList.toggle('sidebar-hidden', hidden);
    sidebarToggleBtn.textContent = hidden ? '\u25B6' : '\u25C0';
    const label = hidden ? 'Afficher les conversations' : 'Masquer les conversations';
    sidebarToggleBtn.title = label;
    sidebarToggleBtn.setAttribute('aria-label', label);
}

function toggleSidebar() {
    if (!appEl) return;
    const hidden = !appEl.classList.contains('sidebar-hidden');
    setSidebarHidden(hidden);
    localStorage.setItem(STORAGE_SIDEBAR, hidden ? '1' : '0');
}

function loadConversations() {
    const raw = localStorage.getItem(STORAGE_KEY);
    const active = localStorage.getItem(STORAGE_ACTIVE);

    if (raw) {
        try {
            const data = JSON.parse(raw);
            if (Array.isArray(data)) {
                data.forEach((c) => {
                    const fallbackTs = nowMs();
                    c.createdAt = coerceTimestamp(c.createdAt, fallbackTs);
                    c.updatedAt = coerceTimestamp(c.updatedAt, getConversationSortTs(c));
                    c.pinnedAt = c.pinned ? coerceTimestamp(c.pinnedAt, c.updatedAt) : null;
                    if (!Array.isArray(c.messages)) c.messages = [];
                    c.messages = c.messages
                        .filter((m) => {
                            const role = (m && m.role ? String(m.role) : '').trim();
                            const content = (m && m.content ? String(m.content) : '').trim();
                            if (!['user', 'assistant', 'system'].includes(role)) return false;
                            if (!content) return false;
                            m.role = role;
                            m.content = content;
                            m.ts = coerceTimestamp(m.ts, c.updatedAt || c.createdAt);
                            return true;
                        });
                });
                state.conversations = data;
            }
        } catch (_e) {
            state.conversations = [];
        }
    }

    if (!state.conversations.length) {
        state.conversations.push(newConversationObject());
    }

    if (active && state.conversations.find((c) => c.id === active)) {
        state.activeId = active;
    } else {
        const ordered = [...state.conversations].sort(compareConversations);
        state.activeId = ordered[0].id;
    }
}

function saveConversations() {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state.conversations));
    if (state.activeId) localStorage.setItem(STORAGE_ACTIVE, state.activeId);
}

function newConversationObject() {
    const ts = nowMs();
    return {
        id: 'c-' + ts,
        title: 'Nouvelle conversation',
        messages: [],
        createdAt: ts,
        updatedAt: ts
    };
}

function createConversation() {
    const convo = newConversationObject();
    state.conversations.unshift(convo);
    state.activeId = convo.id;
    openMenuId = null;
    saveConversations();
    renderConversations();
    renderMessages();
}

function setActiveConversation(id) {
    if (!state.conversations.find((c) => c.id === id)) return;
    state.activeId = id;
    openMenuId = null;
    saveConversations();
    renderConversations();
    renderMessages();
}

function getActiveConversation() {
    return state.conversations.find((c) => c.id === state.activeId);
}

function renderConversations() {
    convoList.innerHTML = '';
    const ordered = [...state.conversations].sort(compareConversations);

    ordered.forEach((c) => {
        const li = document.createElement('li');
        li.className = 'conversation-item' + (c.id === state.activeId ? ' active' : '');
        li.dataset.id = c.id;

        const title = document.createElement('span');
        title.className = 'title';
        title.textContent = c.title;

        const date = document.createElement('span');
        date.className = 'date';
        date.textContent = formatDateTime(getConversationSortTs(c));

        const meta = document.createElement('div');
        meta.className = 'convo-meta';

        const actions = document.createElement('div');
        actions.className = 'convo-actions';

        const menuBtn = document.createElement('button');
        menuBtn.className = 'convo-menu-btn';
        menuBtn.type = 'button';
        menuBtn.textContent = '...';
        menuBtn.title = 'Actions conversation';
        menuBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            openMenuId = openMenuId === c.id ? null : c.id;
            renderConversations();
        });

        const menu = document.createElement('div');
        menu.className = 'convo-menu' + (openMenuId === c.id ? ' open' : '');
        menu.addEventListener('click', (e) => e.stopPropagation());
        menu.appendChild(buildConvoMenuItem('Renommer', () => renameConversation(c.id)));
        menu.appendChild(buildConvoMenuItem(c.pinned ? 'Desepingler' : 'Epingler', () => togglePinConversation(c.id)));
        menu.appendChild(buildConvoMenuItem('Partager', () => shareConversation(c.id)));
        menu.appendChild(buildConvoMenuItem('Supprimer', () => deleteConversation(c.id), true));

        actions.appendChild(menuBtn);
        actions.appendChild(menu);

        meta.appendChild(actions);
        meta.appendChild(date);

        li.appendChild(title);
        li.appendChild(meta);
        li.addEventListener('click', () => setActiveConversation(c.id));
        convoList.appendChild(li);
    });
}

function compareConversations(a, b) {
    const ap = a.pinned ? 1 : 0;
    const bp = b.pinned ? 1 : 0;
    if (ap !== bp) return bp - ap;
    const apin = coerceTimestamp(a.pinnedAt, 0);
    const bpin = coerceTimestamp(b.pinnedAt, 0);
    if (apin !== bpin) return bpin - apin;
    return getConversationSortTs(b) - getConversationSortTs(a);
}

function getConversationSortTs(convo) {
    if (!convo) return 0;
    const createdAt = coerceTimestamp(convo.createdAt, 0);
    const updatedAt = coerceTimestamp(convo.updatedAt, 0);
    const messageTs = Array.isArray(convo.messages)
        ? convo.messages.reduce((max, m) => Math.max(max, coerceTimestamp(m.ts, 0)), 0)
        : 0;
    return Math.max(createdAt, updatedAt, messageTs, 0);
}

function coerceTimestamp(value, fallback = 0) {
    if (typeof value === 'number' && Number.isFinite(value)) {
        return value > 1e12 ? value : Math.round(value * 1000);
    }
    if (typeof value === 'string' && value.trim()) {
        const asNum = Number(value);
        if (Number.isFinite(asNum)) return asNum > 1e12 ? asNum : Math.round(asNum * 1000);
        const parsed = Date.parse(value);
        if (!Number.isNaN(parsed)) return parsed;
    }
    return fallback;
}

function buildConvoMenuItem(label, onClick, danger = false) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'convo-menu-item' + (danger ? ' danger' : '');
    btn.textContent = label;
    btn.addEventListener('click', (e) => {
        e.stopPropagation();
        onClick();
    });
    return btn;
}

function renameConversation(id) {
    const convo = state.conversations.find((c) => c.id === id);
    if (!convo) return;
    const title = window.prompt('Nouveau nom de la conversation :', convo.title || '');
    if (!title || !title.trim()) return;
    convo.title = title.trim();
    convo.updatedAt = nowMs();
    openMenuId = null;
    saveConversations();
    renderConversations();
}

function togglePinConversation(id) {
    const convo = state.conversations.find((c) => c.id === id);
    if (!convo) return;
    convo.pinned = !convo.pinned;
    convo.pinnedAt = convo.pinned ? nowMs() : null;
    convo.updatedAt = nowMs();
    openMenuId = null;
    saveConversations();
    renderConversations();
}

async function shareConversation(id) {
    const convo = state.conversations.find((c) => c.id === id);
    if (!convo) return;

    const text = [
        `Conversation: ${convo.title || 'Sans titre'}`,
        '',
        ...convo.messages.map((m) => `${m.role.toUpperCase()}: ${m.content}`)
    ].join('\n');

    if (navigator.share) {
        try {
            await navigator.share({ text, title: convo.title || 'Conversation' });
            showStatus('Partage', 'success');
        } catch (_e) {
            showStatus('Partage annule', 'error');
        }
    } else {
        await copyText(text);
    }

    openMenuId = null;
    renderConversations();
}

function deleteConversation(id) {
    const convo = state.conversations.find((c) => c.id === id);
    if (!convo) return;
    if (!window.confirm(`Supprimer "${convo.title}" ?`)) return;

    state.conversations = state.conversations.filter((c) => c.id !== id);
    if (!state.conversations.length) {
        const fresh = newConversationObject();
        state.conversations.push(fresh);
        state.activeId = fresh.id;
    } else if (state.activeId === id) {
        const next = [...state.conversations].sort(compareConversations)[0];
        state.activeId = next.id;
    }

    openMenuId = null;
    saveConversations();
    renderConversations();
    renderMessages();
}

function getLastUserQuery(convo, beforeIndex) {
    if (!convo || !convo.messages || beforeIndex <= 0) return null;
    for (let i = beforeIndex - 1; i >= 0; i--) {
        if (convo.messages[i].role === 'user') return (convo.messages[i].content || '').trim();
    }
    return null;
}

function renderMessages() {
    const convo = getActiveConversation();
    messagesEl.innerHTML = '';

    if (!convo || !convo.messages.length) {
        messagesEl.innerHTML = `
            <div class="welcome">
                \u{1F44B} Bonjour ! Posez-moi vos questions.<br>
                <small>Je reponds en francais et c'est gratuit.</small>
            </div>
        `;
        return;
    }

    convo.messages.forEach((msg, index) => {
        const lastUserQuery = msg.role === 'assistant' ? getLastUserQuery(convo, index) : null;
        createMessageElement(msg.role, msg.content, msg.id, msg.ts, lastUserQuery);
    });
    messagesEl.scrollTop = messagesEl.scrollHeight;
}

async function checkConfig() {
    try {
        const res = await fetch('/api/config');
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const data = await res.json();

        if (!data.api_configured) {
            showStatus('\u26A0 API non configuree. Verifiez votre cle dans .env', 'error');
        } else {
            showStatus('\u2705 Connecte ! Pret a discuter', 'success');
        }
    } catch (_err) {
        showStatus('\u274C Serveur inaccessible', 'error');
    }
}

async function handleSubmit(e) {
    e.preventDefault();
    const text = input.value.trim();
    if (!text || isWaiting) return;

    const convo = getActiveConversation();
    if (!convo) return;

    addMessageToConversation(convo, 'user', text);
    input.value = '';
    input.disabled = true;
    isWaiting = true;
    stopBtn.disabled = false;

    if (convo.title === 'Nouvelle conversation') {
        convo.title = text.slice(0, 30) || 'Conversation';
    }
    convo.updatedAt = nowMs();

    saveConversations();
    renderConversations();

    const messages = buildMessagesForApi(convo);
    await streamAssistantResponse(convo, messages);

    input.disabled = false;
    input.focus();
    isWaiting = false;
    stopBtn.disabled = true;
}

function addMessageToConversation(convo, role, text) {
    const ts = nowMs();
    const msg = {
        id: 'm-' + ts + '-' + Math.random().toString(16).slice(2),
        role,
        content: text,
        ts
    };
    convo.messages.push(msg);
    convo.updatedAt = ts;
    const lastUserQuery = role === 'assistant' ? getLastUserQuery(convo, convo.messages.length - 1) : null;
    createMessageElement(role, text, msg.id, msg.ts, lastUserQuery);
    messagesEl.scrollTop = messagesEl.scrollHeight;
    saveConversations();
}

function buildMessagesForApi(convo) {
    return (convo.messages || [])
        .filter((m) => {
            const role = (m && m.role ? String(m.role) : '').trim();
            const content = (m && m.content ? String(m.content) : '').trim();
            return ['user', 'assistant', 'system'].includes(role) && !!content;
        })
        .map((m) => ({ role: m.role, content: m.content.trim() }));
}

async function streamAssistantResponse(convo, messages) {
    const ts = nowMs();
    const assistantMsg = {
        id: 'm-' + ts + '-' + Math.random().toString(16).slice(2),
        role: 'assistant',
        content: '',
        ts
    };

    convo.messages.push(assistantMsg);
    convo.updatedAt = ts;
    const lastUserQuery = getLastUserQuery(convo, convo.messages.length - 1);
    const { bubbleEl } = createMessageElement('assistant', '', assistantMsg.id, assistantMsg.ts, lastUserQuery);
    bubbleEl.classList.add('markdown');

    abortController = new AbortController();

    try {
        const res = await fetch('/api/chat/stream', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ messages }),
            signal: abortController.signal
        });

        if (!res.ok || !res.body) {
            await fallbackNonStream(convo, assistantMsg, bubbleEl, messages, res.status);
            return;
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder('utf-8');
        let buffer = '';

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            const parts = buffer.split('\n\n');
            buffer = parts.pop() || '';

            for (const part of parts) {
                const line = part.trim();
                if (!line.startsWith('data:')) continue;

                const dataStr = line.slice(5).trim();
                if (!dataStr) continue;

                let payload = null;
                try {
                    payload = JSON.parse(dataStr);
                } catch (_e) {
                    continue;
                }

                if (payload.error) {
                    assistantMsg.content = `\u274C ${payload.error}`;
                    bubbleEl.textContent = assistantMsg.content;
                    showStatus(payload.error, 'error');
                    convo.updatedAt = nowMs();
                    saveConversations();
                    renderConversations();
                    return;
                }

                if (payload.delta) {
                    assistantMsg.content += payload.delta;
                    const displayText = maybeFixEncoding(assistantMsg.content);
                    bubbleEl.innerHTML = renderMarkdownSafe(displayText);
                }

                if (payload.done) {
                    convo.updatedAt = nowMs();
                    saveConversations();
                    renderConversations();
                    showStatus('\u2705 Reponse recue', 'success');
                    return;
                }
            }
        }

        convo.updatedAt = nowMs();
        saveConversations();
        renderConversations();
    } catch (err) {
        if (err.name === 'AbortError') {
            convo.messages = convo.messages.filter((m) => m.id !== assistantMsg.id);
            convo.updatedAt = nowMs();
            saveConversations();
            renderMessages();
            renderConversations();
            showStatus('\u23F9 Generation arretee', 'error');
            return;
        }

        assistantMsg.content = `\u274C ${err.message}`;
        bubbleEl.textContent = assistantMsg.content;
        convo.updatedAt = nowMs();
        saveConversations();
        renderConversations();
    } finally {
        abortController = null;
    }
}

async function fallbackNonStream(convo, assistantMsg, bubbleEl, messages, status) {
    try {
        const res = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
            body: JSON.stringify({ messages })
        });

        const data = await res.json();

        if (res.ok && data.reply) {
            assistantMsg.content = data.reply;
            const displayText = maybeFixEncoding(assistantMsg.content);
            bubbleEl.innerHTML = renderMarkdownSafe(displayText);
            showStatus(`\u2705 Reponse en ${data.response_time || '?'}s`, 'success');
        } else {
            const msg = data.error || `Erreur API: ${status || res.status}`;
            assistantMsg.content = `\u274C ${msg}`;
            bubbleEl.textContent = assistantMsg.content;
            showStatus(msg, 'error');
        }

        convo.updatedAt = nowMs();
        saveConversations();
        renderConversations();
    } catch (err) {
        assistantMsg.content = `\u274C ${err.message}`;
        bubbleEl.textContent = assistantMsg.content;
        showStatus(err.message, 'error');
        convo.updatedAt = nowMs();
        saveConversations();
        renderConversations();
    }
}

function handleStop() {
    if (abortController) abortController.abort();
}

async function sendFeedback(query, feedback) {
    if (!feedback) return;
    try {
        const res = await fetch('/api/chat/feedback', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query: (query || '').toString().slice(0, 2000), feedback })
        });
        const data = res.ok ? await res.json().catch(() => ({})) : null;
        showStatus(data?.ok ? '\u2705 Merci pour votre avis' : '\u26A0 Enregistrement impossible', data?.ok ? 'success' : 'error');
    } catch (_) {
        showStatus('\u26A0 Enregistrement impossible', 'error');
    }
}

function createMessageElement(role, text, id, ts, lastUserQuery) {
    const wrapper = document.createElement('div');
    wrapper.className = `message ${role}`;
    wrapper.dataset.id = id;

    const avatar = document.createElement('div');
    avatar.className = 'avatar';
    avatar.textContent = role === 'user' ? '\u{1F464}' : '\u{1F916}';

    const content = document.createElement('div');
    content.className = 'message-content';

    const bubble = document.createElement('div');
    bubble.className = 'bubble';

    if (role === 'assistant') {
        bubble.classList.add('markdown');
        bubble.innerHTML = renderMarkdownSafe(maybeFixEncoding(text));
    } else {
        bubble.textContent = text;
    }

    const actions = document.createElement('div');
    actions.className = 'actions';

    if (role === 'user') {
        const editBtn = document.createElement('button');
        editBtn.className = 'action-btn';
        editBtn.textContent = '\u270E';
        editBtn.title = 'Modifier et regenerer';
        editBtn.addEventListener('click', () => editMessage(id));
        actions.appendChild(editBtn);
    } else {
        const copyBtn = makeActionBtn('\u{1F4CB}', 'Copier', () => copyText(bubble.textContent));
        const regenBtn = makeActionBtn('\u21BB', 'Regenerer', () => regenerateFromAssistant(id));
        const likeBtn = makeActionBtn('\u{1F44D}', 'Like', (e) => {
            e?.preventDefault?.();
            e?.stopPropagation?.();
            toggleLikeDislike(likeBtn, dislikeBtn);
            sendFeedback(lastUserQuery, 'like');
        });
        const dislikeBtn = makeActionBtn('\u{1F44E}', 'Dislike', (e) => {
            e?.preventDefault?.();
            e?.stopPropagation?.();
            toggleLikeDislike(dislikeBtn, likeBtn);
            sendFeedback(lastUserQuery, 'dislike');
        });
        const shareBtn = makeActionBtn('\u2934', 'Partager', () => shareText(bubble.textContent));

        actions.appendChild(copyBtn);
        actions.appendChild(regenBtn);
        actions.appendChild(likeBtn);
        actions.appendChild(dislikeBtn);
        actions.appendChild(shareBtn);
    }

    const time = document.createElement('span');
    time.className = 'message-time';
    time.textContent = formatTime(ts);

    content.appendChild(bubble);
    if (actions.childNodes.length) content.appendChild(actions);
    content.appendChild(time);

    wrapper.appendChild(avatar);
    wrapper.appendChild(content);

    messagesEl.appendChild(wrapper);
    return { wrapper, bubbleEl: bubble };
}

function makeActionBtn(icon, title, onClick) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'action-btn';
    btn.textContent = icon;
    btn.title = title;
    btn.addEventListener('click', onClick);
    return btn;
}

function toggleLikeDislike(activeBtn, otherBtn) {
    const isActive = activeBtn.classList.toggle('active');
    if (isActive && otherBtn) otherBtn.classList.remove('active');
}

async function copyText(text) {
    try {
        await navigator.clipboard.writeText(text);
        showStatus('Copie', 'success');
    } catch (_e) {
        showStatus('Copie impossible', 'error');
    }
}

async function shareText(text) {
    if (navigator.share) {
        try {
            await navigator.share({ text });
            showStatus('Partage', 'success');
        } catch (_e) {
            showStatus('Partage annule', 'error');
        }
    } else {
        await copyText(text);
    }
}

function regenerateFromAssistant(assistantId) {
    if (isWaiting) return;
    const convo = getActiveConversation();
    if (!convo) return;

    const index = convo.messages.findIndex((m) => m.id === assistantId);
    if (index === -1) return;

    const previousUser = [...convo.messages.slice(0, index)].reverse().find((m) => m.role === 'user');
    if (!previousUser) return;

    convo.messages = convo.messages.slice(0, index);
    convo.updatedAt = nowMs();
    saveConversations();
    renderMessages();

    const messages = buildMessagesForApi(convo);
    isWaiting = true;
    stopBtn.disabled = false;

    streamAssistantResponse(convo, messages).finally(() => {
        isWaiting = false;
        stopBtn.disabled = true;
    });
}

function editMessage(messageId) {
    if (isWaiting) return;
    const convo = getActiveConversation();
    if (!convo) return;

    const index = convo.messages.findIndex((m) => m.id === messageId);
    if (index === -1) return;

    const msg = convo.messages[index];
    const newText = window.prompt('Modifier votre message :', msg.content);
    if (!newText || !newText.trim()) return;

    msg.content = newText.trim();
    convo.messages = convo.messages.slice(0, index + 1);
    convo.updatedAt = nowMs();
    saveConversations();
    renderMessages();

    const messages = buildMessagesForApi(convo);
    isWaiting = true;
    stopBtn.disabled = false;

    streamAssistantResponse(convo, messages).finally(() => {
        isWaiting = false;
        stopBtn.disabled = true;
    });
}

function handleReset() {
    const convo = getActiveConversation();
    if (!convo) return;

    convo.messages = [];
    convo.title = 'Nouvelle conversation';
    if (!convo.createdAt) convo.createdAt = nowMs();
    convo.updatedAt = nowMs();

    saveConversations();
    renderConversations();
    renderMessages();
    showStatus('Conversation reinitialisee', 'success');
}

function showStatus(message, type) {
    statusEl.textContent = message;
    statusEl.className = type === 'error' ? 'status-error' : 'status-success';

    setTimeout(() => {
        statusEl.textContent = '';
        statusEl.className = '';
    }, 3000);
}

function renderMarkdownSafe(text) {
    const escaped = escapeHtml(text);
    let html = escaped;

    html = html.replace(/```([\s\S]*?)```/g, (_m, code) => `<pre><code>${code}</code></pre>`);
    html = html.replace(/`([^`]+)`/g, '<code>$1</code>');
    html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    html = html.replace(/\*([^*]+)\*/g, '<em>$1</em>');
    html = html.replace(/\n/g, '<br>');
    html = html.replace(/\[([^\]]+)\]\((https?:\/\/[^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
    html = html.replace(/(https?:\/\/[^\s<]+)/g, '<a href="$1" target="_blank" rel="noopener noreferrer">$1</a>');

    return html;
}

function maybeFixEncoding(text) {
    if (!text) return text;
    if (!/[\u00C3\u00C2\u00E2\u20AC\u2122\uFFFD]/.test(text)) return text;
    try {
        const bytes = Uint8Array.from(text, (c) => c.charCodeAt(0));
        return new TextDecoder('utf-8').decode(bytes);
    } catch (_e) {
        return text;
    }
}

function escapeHtml(str) {
    return str
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function formatTime(ts) {
    if (!ts) return '';
    return new Date(ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function formatDateTime(ts) {
    if (!ts) return '';
    const d = new Date(ts);
    const datePart = d.toLocaleDateString([], { day: '2-digit', month: '2-digit', year: 'numeric' });
    const timePart = d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    return `${datePart} ${timePart}`;
}
