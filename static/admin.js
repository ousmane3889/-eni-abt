// static/admin.js

// Ã‰tat global
let selectedFiles = [];
let documents = [];
let selectedDocIds = new Set();
let docFailedIds = new Set();
let docProgress = {};
let currentTrainingDocIds = [];
let currentTrainingLog = [];
let currentTrainingId = null;
let trainingInProgress = false;

// Rafraîchissement automatique (site dynamique)
const AUTO_REFRESH_INTERVAL_MS = 15000; // 15 secondes
let autoRefreshTimerId = null;

function startAutoRefresh() {
    if (autoRefreshTimerId) return;
    autoRefreshTimerId = setInterval(() => {
        refreshStats();
        const sectionUsers = document.getElementById('section-users');
        if (sectionUsers && sectionUsers.classList.contains('active')) {
            if (typeof loadUsers === 'function') loadUsers();
            if (typeof loadLoginHistory === 'function') loadLoginHistory();
        } else {
            const panel = document.querySelector('.tab-panel.active');
            const tabId = panel?.id?.replace('tab-', '') || '';
            if (tabId === 'sources' && typeof loadSources === 'function') loadSources();
            else if (['text', 'files', 'manage'].includes(tabId) && typeof loadDocuments === 'function') loadDocuments();
            else if (tabId === 'train' && typeof refreshStats === 'function') refreshStats();
        }
    }, AUTO_REFRESH_INTERVAL_MS);
}
// authFetch fourni par auth.js (Bearer token). Sinon fallback sans token.
function adminFetch(url, options = {}) {
    const opts = { ...options };
    opts.headers = { ...(options.headers || {}) };
    if (!opts.cache) opts.cache = 'no-store';
    if (typeof authFetch !== 'undefined') return authFetch(url, opts);
    return fetch(url, opts);
}

// Initialisation (compatible kb.html et users.html)
document.addEventListener('DOMContentLoaded', () => {
    if (typeof loadAdminUserProfile === 'function') loadAdminUserProfile();
    if (document.getElementById('stat-documents') || document.getElementById('stat-users-total')) refreshStats();
    if (document.getElementById('documents-list')) { loadDocuments(); setupDragAndDrop(); }
    if (document.getElementById('users-tbody')) onUsersTabShow();
    if (document.getElementById('documents-list') || document.getElementById('users-tbody')) startAutoRefresh();
    // Prefill "Ajouter texte" depuis Améliorations continues (?prefill=...)
    const docContent = document.getElementById('doc-content');
    if (docContent && window.location.search) {
        const params = new URLSearchParams(window.location.search);
        const prefill = params.get('prefill');
        if (prefill) {
            try {
                docContent.value = decodeURIComponent(prefill.replace(/\+/g, ' '));
            } catch (e) { /* ignore */ }
            const textBtn = document.querySelector('.tab-button[onclick*="showTab(\'text\'"]') || document.querySelector('.tab-button');
            if (textBtn && typeof showTab === 'function') showTab('text', textBtn);
        }
    }
});

// Profil admin (nom + avatar) dans la navbar
async function loadAdminUserProfile() {
    const avatarEl = document.getElementById('adminUserAvatar');
    const nameEl = document.getElementById('adminUserName');
    if (!avatarEl || !nameEl) return;
    try {
        const r = await adminFetch('/auth/profile');
        if (!r.ok) {
            nameEl.textContent = 'Admin';
            avatarEl.textContent = 'A';
            return;
        }
        const data = await r.json();
        const user = data.user || {};
        const firstName = (user.first_name || '').trim();
        const lastName = (user.last_name || '').trim();
        const username = (user.username || '').trim();
        const displayName = (firstName && lastName) ? firstName + ' ' + lastName : (firstName || username || 'Admin');
        let initials = 'A';
        if (firstName && lastName) initials = (firstName[0] + lastName[0]).toUpperCase();
        else if (firstName) initials = firstName.substring(0, 2).toUpperCase();
        else if (username) initials = username.substring(0, 2).toUpperCase();
        avatarEl.textContent = initials.substring(0, 2);
        nameEl.textContent = displayName;
    } catch (e) {
        nameEl.textContent = 'Admin';
        avatarEl.textContent = 'A';
    }
}

function toggleAdminUserDropdown(event) {
    event.stopPropagation();
    const menu = document.getElementById('adminUserDropdown');
    if (!menu) return;
    menu.classList.toggle('show');
    if (menu.classList.contains('show')) {
        setTimeout(() => document.addEventListener('click', closeAdminUserDropdown), 0);
    } else {
        document.removeEventListener('click', closeAdminUserDropdown);
    }
}

function closeAdminUserDropdown() {
    const menu = document.getElementById('adminUserDropdown');
    if (menu) menu.classList.remove('show');
    document.removeEventListener('click', closeAdminUserDropdown);
}

function doAdminLogout() {
    if (typeof logout === 'function') {
        logout();
    } else {
        if (typeof clearAuth === 'function') clearAuth();
        else {
            localStorage.removeItem('eni_auth_token');
            localStorage.removeItem('eni_auth_expires');
        }
        window.location.href = '/login';
    }
}

// Gestion des sections (Base de connaissances vs Utilisateurs)
function showSection(sectionId, clickedBtn = null) {
    document.querySelectorAll('.section-btn').forEach(btn => btn.classList.remove('active'));
    document.querySelectorAll('.admin-section').forEach(sec => sec.classList.remove('active'));
    if (clickedBtn) clickedBtn.classList.add('active');
    const sec = document.getElementById('section-' + sectionId);
    if (sec) sec.classList.add('active');
    if (sectionId === 'users') onUsersTabShow();
}

// Gestion des tabs (uniquement dans la section Base de connaissances)
function showTab(tabName, clickedBtn = null) {
    // Mettre à jour les boutons
    document.querySelectorAll('.tab-button').forEach(btn => {
        btn.classList.remove('active');
    });
    if (clickedBtn) clickedBtn.classList.add('active');
    
    // Mettre à jour les panels
    document.querySelectorAll('.tab-panel').forEach(panel => {
        panel.classList.remove('active');
    });
    document.getElementById(`tab-${tabName}`).classList.add('active');
    if (tabName === 'sources') onSourcesTabShow();
    if (tabName === 'train') updateSelectedDocsInTrainPanel();
}

/** Rafraîchissement complet : stats + contenu selon la section active */
async function refreshAll() {
    try {
        await refreshStats();
    } catch (e) {
        console.warn('refreshStats:', e);
    }
    const sectionUsers = document.getElementById('section-users');
    const sectionKb = document.getElementById('section-kb');
    if (sectionUsers && sectionUsers.classList.contains('active')) {
        if (typeof loadUsers === 'function') loadUsers();
        if (typeof loadLoginHistory === 'function') loadLoginHistory();
    } else if (sectionKb && sectionKb.classList.contains('active')) {
        const panel = document.querySelector('.tab-panel.active');
        const tabId = panel?.id?.replace('tab-', '') || '';
        if (tabId === 'sources' && typeof loadSources === 'function') loadSources();
        else if (['text', 'files', 'manage'].includes(tabId) && typeof loadDocuments === 'function') loadDocuments();
    }
    if (typeof showToast === 'function') showToast('Données rafraîchies', 'success');
}

// Rafraîchir les statistiques
async function refreshStats() {
    try {
        const response = await adminFetch('/admin/api/stats');
        if (!response.ok) {
            const err = await response.json().catch(() => ({}));
            throw new Error(err.error || `HTTP ${response.status}`);
        }
        const data = await response.json();
        const g = (id) => document.getElementById(id);
        if (g('stat-documents')) g('stat-documents').textContent = data.documents || 0;
        if (g('stat-chunks')) g('stat-chunks').textContent = data.chunks || 0;
        if (g('last-update')) g('last-update').textContent = formatLastUpdate(data.last_update);
        if (g('stat-backend')) g('stat-backend').textContent = data.index_backend || '-';
        loadUserStats();
        const runtimeDebugEl = document.getElementById('runtime-debug');
        if (runtimeDebugEl) {
            const py = data.runtime_python || '-';
            const faiss = data.faiss_available ? 'oui' : 'non';
            const pdf = data.pdf_extractor || '-';
            runtimeDebugEl.textContent = `Python: ${py} | FAISS: ${faiss} | PDF: ${pdf}`;
        }
    } catch (error) {
        showToast(`Erreur stats: ${error.message}`, 'error');
    }
}

async function loadUserStats() {
    try {
        const r = await adminFetch('/auth/user-stats', { skipAuthRedirect: true });
        if (r.status !== 200) return;
        const d = await r.json();
        const el = (id) => document.getElementById(id);
        if (el('stat-users-total')) el('stat-users-total').textContent = d.total ?? 0;
        if (el('stat-users-active')) el('stat-users-active').textContent = d.active ?? 0;
        if (el('stat-users-new')) el('stat-users-new').textContent = d.new_this_month ?? 0;
        if (el('stat-logins-today')) el('stat-logins-today').textContent = d.logins_today ?? 0;
    } catch (e) {}
}

function formatLastUpdate(value) {
    if (!value) return '-';
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) return String(value);
    return d.toLocaleString('fr-FR', {
        year: 'numeric',
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit'
    });
}

// Ajouter un document texte
async function addTextDocument() {
    const title = document.getElementById('doc-title').value.trim();
    const category = document.getElementById('doc-category').value;
    const source = document.getElementById('doc-source').value.trim();
    const author = document.getElementById('doc-author')?.value.trim() || '';
    const keywords = document.getElementById('doc-keywords')?.value.trim() || '';
    const content = document.getElementById('doc-content').value.trim();

    const isUrlSource = /^https?:\/\//i.test(source);
    if (!title || (!content && !isUrlSource)) {
        showToast('Renseignez le titre et soit le contenu, soit un lien URL valide', 'error');
        return;
    }
    
    try {
        const response = await adminFetch('/admin/api/documents', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                title,
                category,
                source,
                content,
                author: author || undefined,
                keywords: keywords ? keywords.split(',').map(k => k.trim()).filter(k => k) : [],
                type: isUrlSource && !content ? 'url' : 'text'
            })
        });
        
        if (response.ok) {
            showToast('Document ajouté avec succès', 'success');
            clearTextForm();
            refreshStats();
            loadDocuments();
        } else {
            showToast('Erreur lors de l\'ajout', 'error');
        }
    } catch (error) {
        showToast('Erreur réseau', 'error');
    }
}

// Effacer le formulaire texte
function clearTextForm() {
    const id = (x) => document.getElementById(x);
    if (id('doc-title')) id('doc-title').value = '';
    if (id('doc-source')) id('doc-source').value = '';
    if (id('doc-author')) id('doc-author').value = '';
    if (id('doc-keywords')) id('doc-keywords').value = '';
    if (id('doc-content')) id('doc-content').value = '';
    if (id('doc-category')) id('doc-category').value = 'admission';
}

// Drag & drop pour les fichiers
function setupDragAndDrop() {
    const dropArea = document.getElementById('drop-area');
    
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        dropArea.addEventListener(eventName, preventDefaults, false);
    });
    
    function preventDefaults(e) {
        e.preventDefault();
        e.stopPropagation();
    }
    
    ['dragenter', 'dragover'].forEach(eventName => {
        dropArea.addEventListener(eventName, () => {
            dropArea.classList.add('dragover');
        });
    });
    
    ['dragleave', 'drop'].forEach(eventName => {
        dropArea.addEventListener(eventName, () => {
            dropArea.classList.remove('dragover');
        });
    });
    
    dropArea.addEventListener('drop', (e) => {
        const files = e.dataTransfer.files;
        handleFiles(files);
    });
    
    document.getElementById('file-input').addEventListener('change', (e) => {
        handleFiles(e.target.files);
    });
}

// Gérer les fichiers sélectionnés
function handleFiles(files) {
    for (let file of files) {
        // Vérifier la taille (max 10MB)
        if (file.size > 10 * 1024 * 1024) {
            showToast(`Fichier trop volumineux: ${file.name} (max 10MB)`, 'error');
            continue;
        }
        
        selectedFiles.push({
            file: file,
            name: file.name,
            size: file.size,
            type: file.type
        });
    }
    updateFileList();
}

// Mettre à jour la liste des fichiers
function updateFileList() {
    const listEl = document.getElementById('file-list');
    
    if (selectedFiles.length === 0) {
        listEl.innerHTML = '';
        return;
    }
    
    listEl.innerHTML = selectedFiles.map((file, index) => `
        <div class="file-item">
            <div class="file-info">
                <span class="file-icon">${getFileIcon(file.name)}</span>
                <span class="file-name">${file.name}</span>
                <span class="file-size">${formatFileSize(file.size)}</span>
            </div>
            <span class="file-remove" onclick="removeFile(${index})">&times;</span>
        </div>
    `).join('');
}

// Icône selon le type de fichier
function getFileIcon(filename) {
    const ext = filename.split('.').pop().toLowerCase();
    const icons = {
        'pdf': '\u{1F4D5}',
        'txt': '\u{1F4C4}',
        'docx': '\u{1F4D8}',
        'doc': '\u{1F4D8}',
        'md': '\u{1F4DD}',
        'csv': '\u{1F4CA}',
        'json': '\u{1F4CB}',
        'html': '\u{1F310}'
    };
    return icons[ext] || '\u{1F4C1}';
}

// Formater la taille
function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

// Supprimer un fichier de la liste
function removeFile(index) {
    selectedFiles.splice(index, 1);
    updateFileList();
}

// Vider la liste des fichiers
function clearFileList() {
    selectedFiles = [];
    updateFileList();
    document.getElementById('file-input').value = '';
}

// Uploader les fichiers
async function uploadFiles() {
    if (selectedFiles.length === 0) {
        showToast('Aucun fichier sélectionné', 'error');
        return;
    }
    
    const category = document.getElementById('file-category').value;
    const formData = new FormData();
    
    selectedFiles.forEach((fileObj, index) => {
        formData.append('files', fileObj.file);
    });
    formData.append('category', category);
    
    try {
        showToast('Upload en cours...', 'info');
        
        const response = await adminFetch('/admin/api/upload', {
            method: 'POST',
            body: formData
        });
        
        if (response.ok) {
            const data = await response.json();
            const rejected = Array.isArray(data.rejected) ? data.rejected.length : 0;
            const msg = rejected
                ? `${data.count} fichiers uploades, ${rejected} rejetes`
                : `${data.count} fichiers uploades avec succes`;
            showToast(msg, rejected ? 'info' : 'success');
            clearFileList();
            refreshStats();
            loadDocuments();
        } else {
            showToast('Erreur lors de l\'upload', 'error');
        }
    } catch (error) {
        showToast('Erreur rseau', 'error');
    }
}

// Charger la liste des documents
async function loadDocuments() {
    try {
        const response = await adminFetch('/admin/api/documents');
        if (!response.ok) {
            const err = await response.json().catch(() => ({}));
            throw new Error(err.error || `HTTP ${response.status}`);
        }
        documents = await response.json();
        displayDocuments();
    } catch (error) {
        console.error('Erreur chargement documents:', error);
        showToast(`Erreur documents: ${error.message}`, 'error');
    }
}

// Afficher les documents avec filtres
function displayDocuments() {
    const searchTerm = document.getElementById('search-docs')?.value.toLowerCase() || '';
    const categoryFilter = document.getElementById('filter-category')?.value || '';
    
    const filtered = documents.filter(doc => {
        const title = (doc.title || '').toLowerCase();
        const content = (doc.content || '').toLowerCase();
        const source = (doc.source || '').toLowerCase();
        const matchesSearch = title.includes(searchTerm) ||
                             content.includes(searchTerm) ||
                             source.includes(searchTerm);
        const matchesCategory = !categoryFilter || doc.category === categoryFilter;
        return matchesSearch && matchesCategory;
    });
    
    const listEl = document.getElementById('documents-list');
    
    if (filtered.length === 0) {
        listEl.innerHTML = '<p style="text-align: center; color: #6b7280;">Aucun document trouve</p>';
        return;
    }
    
    listEl.innerHTML = filtered.map(doc => {
        const checked = selectedDocIds.has(doc.id) ? ' checked' : '';
        const stateClass = getDocCardStateClass(doc);
        const pct = docProgress[doc.id] ?? 0;
        return `
        <div class="document-card ${stateClass}" data-id="${doc.id}">
            <div class="doc-progress-wrap" title="Avancement">
                <div class="doc-progress-bar"><div class="doc-progress-fill" style="width:${pct}%"></div></div>
            </div>
            <div class="header">
                <span class="title">${escapeHtml(doc.title || 'Sans titre')}</span>
                <span class="header-right">
                    <label class="doc-select-label" title="S\u00e9lectionner pour l'entra\u00eenement">
                        <input type="checkbox" class="doc-select-cb" data-doc-id="${doc.id}" ${checked} onchange="toggleDocSelection('${doc.id}')">
                        <span>Entra\u00eener</span>
                    </label>
                    <span class="category">${escapeHtml(doc.category || 'autre')}</span>
                </span>
            </div>
            <div class="content-preview">${escapeHtml((doc.content || doc.source || '').substring(0, 300))}</div>
            <div class="actions">
                <button class="button button-secondary" onclick="editDocument('${doc.id}')">Modifier</button>
                <button class="button button-danger" onclick="deleteDocument('${doc.id}')">Supprimer</button>
                <button class="button button-success" onclick="trainDocument('${doc.id}')" title="Entraîner uniquement sur ce document">Entraîner</button>
                ${docFailedIds.has(doc.id) ? `<button class="button button-secondary btn-retry" onclick="trainDocument('${doc.id}')" title="Relancer l'entra\u00eenement">🔄 Relancer l'entraînement</button>` : ''}
            </div>
        </div>
    `}).join('');
}

function getDocCardStateClass(doc) {
    if (selectedDocIds.has(doc.id)) return 'doc-card-selected';
    if (docFailedIds.has(doc.id)) return 'doc-card-failed';
    if (!doc.in_index) return 'doc-card-never-trained';
    return '';
}

function updateTrainingDocCard(docId, percent, phase) {
    const gridEl = document.getElementById('training-docs-grid');
    if (!gridEl) return;
    let card = gridEl.querySelector(`.document-card[data-id="${docId}"]`);
    if (!card) {
        const doc = documents.find(d => d.id === docId);
        if (!doc) return;
        const failedClass = phase === 'failed' ? ' doc-card-failed' : '';
        card = document.createElement('div');
        card.className = `document-card${failedClass}`;
        card.dataset.id = docId;
        card.innerHTML = `
            <div class="doc-progress-wrap" title="Avancement">
                <div class="progress-bar"><div class="doc-progress-fill progress-bar-fill" style="width:0%"></div></div>
            </div>
            <div class="header">
                <span class="title">${escapeHtml(doc.title || 'Sans titre')}</span>
                <span class="header-right">
                    <span class="category">${escapeHtml(doc.category || 'autre')}</span>
                </span>
            </div>
            <div class="actions doc-retry-actions"></div>
        `;
        gridEl.appendChild(card);
    }
    const fill = card.querySelector('.doc-progress-fill');
    if (fill) fill.style.width = Math.min(100, Math.max(0, percent)) + '%';
    if (phase === 'failed') {
        card.classList.add('doc-card-failed');
        const actionsEl = card.querySelector('.doc-retry-actions');
        if (actionsEl && !actionsEl.querySelector('.btn-retry')) {
            actionsEl.innerHTML = `<button class="button button-secondary btn-retry" onclick="trainDocument('${docId}')" title="Relancer l'entraînement">🔄 Relancer l'entraînement</button>`;
        }
    }
}

function updateDocCardProgress(docId, percent) {
    const card = document.querySelector(`.document-card[data-id="${docId}"]`);
    if (!card) return;
    const fill = card.querySelector('.doc-progress-fill');
    if (fill) fill.style.width = Math.min(100, Math.max(0, percent)) + '%';
    const stateClass = getDocCardStateClass(documents.find(d => d.id === docId) || { id: docId, in_index: false });
    card.classList.remove('doc-card-selected', 'doc-card-failed', 'doc-card-never-trained');
    if (stateClass) card.classList.add(stateClass);
}
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function toggleDocSelection(id) {
    if (selectedDocIds.has(id)) {
        selectedDocIds.delete(id);
    } else {
        selectedDocIds.add(id);
    }
    updateSelectedDocsInTrainPanel();
}

function removeFromSelection(id) {
    selectedDocIds.delete(id);
    displayDocuments();
    updateSelectedDocsInTrainPanel();
}

function updateSelectedDocsInTrainPanel() {
    const container = document.getElementById('selected-docs-train');
    if (!container) return;
    const ids = Array.from(selectedDocIds);
    if (ids.length === 0) {
        container.innerHTML = '<p class="selected-docs-empty">Aucun document s\u00e9lectionn\u00e9. Cochez des documents dans <strong>G\u00e9rer documents</strong>.</p>';
        container.style.display = 'block';
        const btnWrap = document.getElementById('train-selected-btn-wrap');
        if (btnWrap) btnWrap.style.display = 'none';
        return;
    }
    const selectedDocs = ids.map(id => documents.find(d => d.id === id)).filter(Boolean);
    container.innerHTML = `
        <p class="selected-docs-title"><strong>Documents s\u00e9lectionn\u00e9s (${selectedDocs.length})</strong></p>
        <div class="documents-list" id="selected-docs-list">
            ${selectedDocs.map(doc => `
                <div class="document-card doc-card-selected" data-id="${doc.id}">
                    <div class="header">
                        <span class="title">${escapeHtml(doc.title || 'Sans titre')}</span>
                        <span class="header-right">
                            <span class="category">${escapeHtml(doc.category || 'autre')}</span>
                            <button type="button" class="button button-secondary selected-doc-remove" onclick="removeFromSelection('${doc.id}')" title="Retirer de la s\u00e9lection">✕</button>
                        </span>
                    </div>
                    <div class="content-preview">${escapeHtml((doc.content || doc.source || '').substring(0, 300))}</div>
                </div>
            `).join('')}
        </div>
    `;
    container.style.display = 'block';
    const btnWrap = document.getElementById('train-selected-btn-wrap');
    if (btnWrap) {
        btnWrap.style.display = 'block';
        const btn = document.getElementById('train-selected-btn');
        if (btn) btn.textContent = `\uD83D\uDE80 Lancer sur les ${selectedDocs.length} document(s) s\u00e9lectionn\u00e9(s)`;
    }
}

// Supprimer un document
async function deleteDocument(id) {
    if (!confirm('ÃŠtes-vous sûr de vouloir supprimer ce document ?')) {
        return;
    }
    
    try {
        const response = await adminFetch(`/admin/api/documents/${id}`, {
            method: 'DELETE'
        });
        
        if (response.ok) {
            showToast('Document supprimé', 'success');
            loadDocuments();
            refreshStats();
        } else {
            showToast('Erreur lors de la suppression', 'error');
        }
    } catch (error) {
        showToast('Erreur réseau', 'error');
    }
}

function showDocEditModal(id) {
    const doc = documents.find(d => d.id === id);
    if (!doc) {
        showToast('Document introuvable', 'error');
        return;
    }
    const modal = document.getElementById('doc-edit-modal');
    if (!modal) return;
    document.getElementById('doc-edit-title').value = doc.title || '';
    const catSelect = document.getElementById('doc-edit-category');
    const catVal = doc.category || 'autre';
    if (!Array.from(catSelect.options).some(o => o.value === catVal)) {
        const opt = document.createElement('option');
        opt.value = catVal;
        opt.textContent = catVal;
        catSelect.appendChild(opt);
    }
    catSelect.value = catVal;
    document.getElementById('doc-edit-source').value = doc.source || '';
    document.getElementById('doc-edit-author').value = doc.author || doc.auteur || '';
    document.getElementById('doc-edit-keywords').value = Array.isArray(doc.keywords) ? doc.keywords.join(', ') : (doc.mots_cles || '');
    const contentWrap = document.getElementById('doc-edit-content-wrap');
    const contentInput = document.getElementById('doc-edit-content');
    if (doc.type === 'text') {
        contentWrap.style.display = '';
        contentInput.value = doc.content || '';
    } else {
        contentWrap.style.display = 'none';
        contentInput.value = doc.content || '';
    }
    modal.dataset.editDocId = id;
    modal.classList.add('show');
}

function closeDocEditModal() {
    const modal = document.getElementById('doc-edit-modal');
    if (modal) {
        modal.classList.remove('show');
        delete modal.dataset.editDocId;
    }
}

async function saveDocEdit() {
    const modal = document.getElementById('doc-edit-modal');
    const id = modal?.dataset?.editDocId;
    if (!id) return;
    const doc = documents.find(d => d.id === id);
    if (!doc) return;

    const title = document.getElementById('doc-edit-title').value.trim();
    const category = document.getElementById('doc-edit-category').value;
    const source = document.getElementById('doc-edit-source').value.trim();
    const author = document.getElementById('doc-edit-author').value.trim();
    const keywords = document.getElementById('doc-edit-keywords').value.trim();

    if (!title) {
        showToast('Le titre est requis', 'error');
        return;
    }

    let content = doc.content || '';
    if (doc.type === 'text') {
        content = document.getElementById('doc-edit-content').value;
    }

    const payload = { title, category, source, content };
    if (author) payload.author = author;
    if (keywords) payload.keywords = keywords.split(',').map(k => k.trim()).filter(k => k);

    try {
        const response = await adminFetch(`/admin/api/documents/${id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            const err = await response.json().catch(() => ({}));
            showToast(err.error || 'Erreur lors de la modification', 'error');
            return;
        }

        showToast('Document modifi\u00e9', 'success');
        closeDocEditModal();
        loadDocuments();
        refreshStats();
    } catch (error) {
        showToast('Erreur r\u00e9seau', 'error');
    }
}

async function editDocument(id) {
    showDocEditModal(id);
}

// Entraîner uniquement sur un document
async function trainDocument(docId) {
    if (trainingInProgress) {
        showToast('Un entrainement est deja en cours', 'info');
        return;
    }
    if (!confirm("Lancer l'entrainement uniquement sur ce document ?\n\nL'index sera mis a jour en fusionnant avec les segments existants.")) {
        return;
    }
    await startTraining(docId);
}

function startTrainingOnSelection() {
    const ids = Array.from(selectedDocIds);
    if (ids.length === 0) {
        showToast('Aucun document s\u00e9lectionn\u00e9', 'error');
        return;
    }
    startTraining(ids);
}

// Lancer l'entraînement (docIdOrIds = null pour tous, string pour un doc, array pour plusieurs)
async function startTraining(docIdOrIds = null) {
    if (trainingInProgress) {
        showToast('Un entrainement est deja en cours', 'info');
        return;
    }
    const progressEl = document.getElementById('training-progress');
    const gridEl = document.getElementById('training-docs-grid');
    const fillEl = document.getElementById('progress-fill');
    const statusEl = document.getElementById('progress-status');
    const runtimeDebugEl = document.getElementById('runtime-debug');
    const stopBtn = document.getElementById('stop-training-btn');
    
    progressEl.classList.add('active');
    fillEl.style.width = '0%';
    if (gridEl) gridEl.innerHTML = '';
    if (runtimeDebugEl) runtimeDebugEl.textContent = '';
    currentTrainingLog = [];
    currentTrainingId = null;
    currentTrainingDocIds = Array.isArray(docIdOrIds) ? [...docIdOrIds] : (typeof docIdOrIds === 'string' && docIdOrIds ? [docIdOrIds] : []);
    docProgress = {};
    trainingInProgress = true;
    if (gridEl && currentTrainingDocIds.length > 0) {
        currentTrainingDocIds.forEach(id => updateTrainingDocCard(id, 0, 'start'));
    }
    if (stopBtn) stopBtn.disabled = false;
    
    try {
        let body;
        if (Array.isArray(docIdOrIds) && docIdOrIds.length > 0) {
            body = JSON.stringify({ document_ids: docIdOrIds });
        } else if (typeof docIdOrIds === 'string' && docIdOrIds) {
            body = JSON.stringify({ document_id: docIdOrIds });
        } else {
            body = undefined;
        }
        const response = await adminFetch('/admin/api/train', {
            method: 'POST',
            headers: body ? { 'Content-Type': 'application/json' } : undefined,
            body: body
        });

        if (!response.ok || !response.body) {
            const err = await response.json().catch(() => ({}));
            showToast(err.error || "Impossible de lancer l'entrainement", 'error');
            return;
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        
        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            
            buffer += decoder.decode(value, { stream: true });
            const events = buffer.split('\n\n');
            buffer = events.pop() || '';

            events.forEach(evt => {
                const line = evt.split('\n').find(l => l.startsWith('data: '));
                if (line && line.startsWith('data: ')) {
                    try {
                        const data = JSON.parse(line.slice(6));

                        if (data.progress !== undefined) {
                            fillEl.style.width = data.progress + '%';
                        }
                        if (data.doc_id != null && data.doc_total != null) {
                            const docId = data.doc_id;
                            const phase = data.doc_phase || 'start';
                            const idx = data.doc_index ?? 0;
                            const total = data.doc_total || 1;
                            if (phase === 'done') {
                                docProgress[docId] = 100;
                            } else if (phase === 'failed') {
                                docProgress[docId] = 0;
                                docFailedIds.add(docId);
                            } else {
                                docProgress[docId] = total > 0 ? Math.round(100 * (idx + 0.5) / total) : 50;
                            }
                            updateDocCardProgress(docId, docProgress[docId]);
                            updateTrainingDocCard(docId, docProgress[docId], phase);
                        }
                        if (data.queue_id) {
                            currentTrainingId = data.queue_id;
                        }
                        if (data.message) {
                            statusEl.textContent = data.message;
                        }

                        if (data.complete) {
                            if (data.error) {
                                currentTrainingDocIds.forEach(id => docFailedIds.add(id));
                                displayDocuments();
                                showToast(data.message || "Echec de l'entrainement", 'error');
                            } else {
                                currentTrainingDocIds.forEach(id => docFailedIds.delete(id));
                                Object.keys(docProgress).forEach(id => delete docProgress[id]);
                                loadDocuments().then(() => displayDocuments());
                                const result = data.result || {};
                                if (runtimeDebugEl) {
                                    const faiss = result.faiss_available ? 'oui' : 'non';
                                    runtimeDebugEl.textContent = `Python: ${result.runtime_python || '-'} | FAISS: ${faiss} | PDF: ${result.pdf_extractor || '-'}`;
                                }
                                showToast('Entrainement termine avec succes', 'success');
                                refreshStats();
                            }
                            trainingInProgress = false;
                            currentTrainingId = null;
                            if (stopBtn) stopBtn.disabled = true;
                        }
                    } catch (e) {
                        console.error('Erreur parsing SSE:', e);
                    }
                }
            });
        }
        // Rafraichir quoi qu'il arrive en fin de stream pour synchroniser les stats.
        refreshStats();
    } catch (error) {
        showToast('Erreur pendant l\'entraînement', 'error');
        console.error('Training error:', error);
    } finally {
        trainingInProgress = false;
        currentTrainingId = null;
        if (stopBtn) stopBtn.disabled = true;
    }
}

async function stopTraining() {
    if (!trainingInProgress || !currentTrainingId) {
        showToast('Aucun entrainement actif a stopper', 'info');
        return;
    }
    try {
        const response = await adminFetch('/admin/api/train/stop', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ queue_id: currentTrainingId })
        });
        if (!response.ok) {
            const err = await response.json().catch(() => ({}));
            showToast(err.error || "Echec de l'arret", 'error');
            return;
        }
        showToast("Arret demande", 'info');
    } catch (error) {
        showToast('Erreur reseau pendant arret', 'error');
    }
}

// Aperçu des changements
async function previewTraining() {
    try {
        const response = await adminFetch('/admin/api/train/preview');
        const data = await response.json();

        let message = `\u{1F4CA} Apercu de l'entrainement :\n\n`;
        message += `Documents a traiter : ${data.documents_count}\n`;
        message += `Segments estimes : ${data.estimated_chunks}\n`;
        message += `Nouveaux documents : ${data.new_documents}\n`;
        message += `Documents modifies : ${data.modified_documents}\n\n`;
        message += 'Confirmez-vous le lancement ?';
        
        if (confirm(message)) {
            startTraining();
        }
    } catch (error) {
        showToast('Erreur lors de l\'aperçu', 'error');
    }
}

// Afficher une notification
function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    toast.textContent = message;
    toast.className = `toast ${type}`;
    toast.style.display = 'block';
    
    setTimeout(() => {
        toast.style.display = 'none';
    }, 3000);
}

// Recherche en temps réel
document.getElementById('search-docs')?.addEventListener('input', displayDocuments);
document.getElementById('filter-category')?.addEventListener('change', displayDocuments);

// ---------- Onglet Utilisateurs (auth admin) ----------
let currentEditUserId = null;

function onUsersTabShow() {
    const warn = document.getElementById('users-auth-warn');
    const panel = document.getElementById('users-panel');
    if (typeof getAuthToken === 'undefined' || !getAuthToken()) {
        warn.style.display = 'block';
        panel.style.display = 'none';
        return;
    }
    warn.style.display = 'none';
    panel.style.display = 'block';
    loadUsers();
    loadLoginHistory();
    setupUsersSearchDebounce();
    setupLoginHistoryFilters();
}

function setupLoginHistoryFilters() {
    const searchEl = document.getElementById('login-history-search');
    const successEl = document.getElementById('login-history-success');
    if (searchEl) searchEl.removeEventListener('input', onLoginHistoryFilterChange);
    if (searchEl) searchEl.addEventListener('input', onLoginHistoryFilterChange);
    if (successEl) successEl.removeEventListener('change', loadLoginHistory);
    if (successEl) successEl.addEventListener('change', loadLoginHistory);
}

let loginHistorySearchTimer = null;
function onLoginHistoryFilterChange() {
    clearTimeout(loginHistorySearchTimer);
    loginHistorySearchTimer = setTimeout(loadLoginHistory, 400);
}

let usersSearchDebounceTimer = null;
function setupUsersSearchDebounce() {
    const searchEl = document.getElementById('users-search');
    if (!searchEl) return;
    searchEl.removeEventListener('input', onUsersSearchInput);
    searchEl.addEventListener('input', onUsersSearchInput);
}

function onUsersSearchInput() {
    clearTimeout(usersSearchDebounceTimer);
    usersSearchDebounceTimer = setTimeout(() => loadUsers(), 350);
}

async function loadUsers() {
    const search = document.getElementById('users-search')?.value || '';
    const role = document.getElementById('users-role')?.value || '';
    const status = document.getElementById('users-status')?.value || '';
    const params = new URLSearchParams({ limit: 50, offset: 0 });
    if (search) params.set('search', search);
    if (role) params.set('role', role);
    if (status) params.set('status', status);
    try {
        const r = await adminFetch('/auth/users?' + params);
        if (r.status === 401 || r.status === 403) {
            document.getElementById('users-auth-warn').style.display = 'block';
            document.getElementById('users-panel').style.display = 'none';
            return;
        }
        const data = await r.json();
        const tbody = document.getElementById('users-tbody');
        if (!tbody) return;
        tbody.innerHTML = '';
        (data.users || []).forEach(u => {
            const tr = document.createElement('tr');
            const activeClass = u.is_active ? 'btn-deactivate' : 'btn-activate';
            tr.innerHTML = `<td>${u.id}</td><td>${escapeHtml(u.username)}</td><td>${escapeHtml(u.email)}</td><td>${escapeHtml(u.role || '')}</td><td>${u.is_connected ? 'Connecté' : 'Déconnecté'}</td><td>${u.last_login ? new Date(u.last_login).toLocaleString('fr-FR') : '-'}</td><td class="user-actions-cell"><button class="button button-secondary" onclick="editUser(${u.id})">Modifier</button> <button class="button ${u.is_active ? 'button-secondary' : 'button-success'} ${activeClass}" onclick="toggleUserActive(${u.id}, ${!u.is_active})">${u.is_active ? 'Désactiver' : 'Activer'}</button> <button class="button btn-delete" onclick="deleteUser(${u.id})">Supprimer</button></td>`;
            tbody.appendChild(tr);
        });
        document.getElementById('users-meta').textContent = `Total: ${data.total || 0}`;
    } catch (e) {
        showToast('Erreur chargement utilisateurs', 'error');
    }
}

function escapeHtml(s) {
    if (s == null) return '';
    const div = document.createElement('div');
    div.textContent = s;
    return div.innerHTML;
}

// ---------- Onglet Sources ----------
function onSourcesTabShow() {
    loadSources();
}

async function loadSources() {
    try {
        const r = await adminFetch('/admin/api/sources');
        if (r.status !== 200) return;
        const sources = await r.json();
        const tbody = document.getElementById('sources-tbody');
        const metaEl = document.getElementById('sources-meta');
        if (!tbody) return;
        tbody.innerHTML = '';
        (sources || []).forEach(s => {
            const tr = document.createElement('tr');
            const pubDate = s.date_publication && s.date_publication !== '-' ? new Date(s.date_publication).toLocaleDateString('fr-FR') : '-';
            const majDate = s.date_mise_a_jour && s.date_mise_a_jour !== '-' ? new Date(s.date_mise_a_jour).toLocaleDateString('fr-FR') : '-';
            const motscles = Array.isArray(s.mots_cles) ? s.mots_cles.join(', ') : (s.mots_cles || '-');
            tr.innerHTML = `<td>${escapeHtml(s.titre || '-')}</td><td>${escapeHtml(s.source || '-')}</td><td>${pubDate}</td><td>${majDate}</td><td>${escapeHtml(s.auteur_service || '-')}</td><td>${escapeHtml(s.format || '-')}</td><td>${escapeHtml(s.categorie || '-')}</td><td>${escapeHtml(motscles)}</td>`;
            tbody.appendChild(tr);
        });
        if (metaEl) metaEl.textContent = `Total: ${(sources || []).length} source(s)`;
    } catch (e) {
        showToast('Erreur chargement sources', 'error');
    }
}

async function loadLoginHistory() {
    try {
        const search = document.getElementById('login-history-search')?.value || '';
        const successFilter = document.getElementById('login-history-success')?.value || '';
        const params = new URLSearchParams({ limit: 50, offset: 0 });
        if (search) params.set('search', search);
        if (successFilter) params.set('success', successFilter);
        const r = await adminFetch('/auth/login-history?' + params);
        if (r.status !== 200) return;
        const data = await r.json();
        const wrap = document.getElementById('login-history-wrap');
        if (!wrap) return;
        const rows = (data.history || []).map(h => {
            const resultClass = h.success ? 'login-ok' : 'login-fail';
            return `<tr><td>${escapeHtml(h.username_or_email || '-')}</td><td>${escapeHtml(h.ip_address || '-')}</td><td class="${resultClass}">${h.success ? 'OK' : 'Échec'}</td><td>${h.created_at ? new Date(h.created_at).toLocaleString('fr-FR') : ''}</td></tr>`;
        }).join('');
        const total = data.total ?? 0;
        wrap.innerHTML = '<table class="doc-table"><thead><tr><th>Identifiant</th><th>IP</th><th>Résultat</th><th>Date</th></tr></thead><tbody>' + rows + '</tbody></table><p class="login-history-meta">' + total + ' entrée(s)</p>';
    } catch (e) {}
}

function showCreateUserModal() {
    currentEditUserId = null;
    document.getElementById('user-modal-title').textContent = 'Créer un utilisateur';
    document.getElementById('um-username').value = '';
    document.getElementById('um-email').value = '';
    document.getElementById('um-password').value = '';
    document.getElementById('um-pwd-wrap').style.display = '';
    document.getElementById('um-role').value = 'user';
    document.getElementById('um-first_name').value = '';
    document.getElementById('um-last_name').value = '';
    document.getElementById('um-student_number').value = '';
    document.getElementById('um-programme').value = '';
    document.getElementById('um-is_active').checked = true;
    document.getElementById('user-modal').classList.add('show');
}

function editUser(id) {
    currentEditUserId = id;
    document.getElementById('user-modal-title').textContent = 'Modifier l\'utilisateur';
    document.getElementById('um-pwd-wrap').style.display = 'none';
    document.getElementById('user-modal').classList.add('show');
    adminFetch('/auth/users/' + id).then(r => r.json()).then(data => {
        const u = data.user;
        document.getElementById('um-username').value = u.username || '';
        document.getElementById('um-email').value = u.email || '';
        document.getElementById('um-role').value = u.role || 'user';
        document.getElementById('um-first_name').value = u.first_name || '';
        document.getElementById('um-last_name').value = u.last_name || '';
        document.getElementById('um-student_number').value = u.student_number || '';
        document.getElementById('um-programme').value = u.programme || '';
        document.getElementById('um-is_active').checked = u.is_active !== false;
    }).catch(() => showToast('Erreur chargement utilisateur', 'error'));
}

function closeUserModal() {
    document.getElementById('user-modal').classList.remove('show');
    currentEditUserId = null;
}

async function saveUserModal() {
    const username = document.getElementById('um-username').value.trim();
    const email = document.getElementById('um-email').value.trim();
    const password = document.getElementById('um-password').value;
    const role = document.getElementById('um-role').value;
    const first_name = document.getElementById('um-first_name').value.trim();
    const last_name = document.getElementById('um-last_name').value.trim();
    const student_number = document.getElementById('um-student_number')?.value?.trim() || '';
    const programme = document.getElementById('um-programme')?.value?.trim() || '';
    const is_active = document.getElementById('um-is_active').checked;
    if (!username || !email) { showToast('Nom d\'utilisateur et email requis', 'error'); return; }
    if (!currentEditUserId && !password) { showToast('Mot de passe requis', 'error'); return; }
    try {
        if (currentEditUserId) {
            const r = await adminFetch('/auth/users/' + currentEditUserId, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, email, role, first_name, last_name, student_number, programme, is_active })
            });
            const data = await r.json();
            if (!r.ok) { showToast(data.error || 'Erreur', 'error'); return; }
            showToast('Utilisateur mis à jour');
            closeUserModal();
            loadUsers();
            loadUserStats();
        } else {
            const r = await adminFetch('/auth/users', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, email, password, role, first_name, last_name, student_number, programme, is_active })
            });
            const data = await r.json();
            if (!r.ok) { showToast(data.error || 'Erreur', 'error'); return; }
            showToast('Utilisateur créé');
            closeUserModal();
            loadUsers();
            loadUserStats();
        }
    } catch (e) {
        showToast('Erreur réseau', 'error');
    }
}

async function toggleUserActive(id, active) {
    try {
        const r = await adminFetch('/auth/users/' + id, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ is_active: active })
        });
        if (r.ok) { showToast(active ? 'Utilisateur activé' : 'Utilisateur désactivé'); loadUsers(); loadUserStats(); }
        else { const d = await r.json(); showToast(d.error || 'Erreur', 'error'); }
    } catch (e) {
        showToast('Erreur', 'error');
    }
}

async function deleteUser(id) {
    if (!confirm('Êtes-vous sûr de vouloir supprimer (désactiver) cet utilisateur ?')) return;
    try {
        const r = await adminFetch('/auth/users/' + id, { method: 'DELETE' });
        if (r.ok) {
            showToast('Utilisateur désactivé avec succès');
            loadUsers();
            loadUserStats();
        } else {
            const d = await r.json();
            showToast(d.error || 'Erreur lors de la suppression', 'error');
        }
    } catch (e) {
        showToast('Erreur réseau', 'error');
    }
}
