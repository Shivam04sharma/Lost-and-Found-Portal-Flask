// main.js - Unified for User & Moderator Dashboards

let currentUser = null;

document.addEventListener('DOMContentLoaded', () => {
    initializeApp();
});

function initializeApp() {
    checkAuthStatus();
    initializeTheme();
    initializeTooltips();
    setupEventListeners();
    setupScrollAnimations();
}



// ------------------ Auth ------------------
async function checkAuthStatus() {
    try {
        const res = await fetch('/api/user-status');
        const data = await res.json();
        if (res.ok && data.is_authenticated) {
            currentUser = { username: data.username, role: data.role };
            updateAuthUI(true);
        } else {
            updateAuthUI(false);
        }
    } catch (e) { updateAuthUI(false); }
}

function updateAuthUI(isAuthenticated) {
    const loginNav = document.getElementById('loginNavItem');
    const userNav = document.getElementById('userNavItem');
    const navUsername = document.getElementById('navUsername');

    if (isAuthenticated && currentUser) {
        if (loginNav) loginNav.style.display = 'none';
        if (userNav) userNav.style.display = 'block';
        if (navUsername) navUsername.textContent = currentUser.username;
    } else {
        if (loginNav) loginNav.style.display = 'block';
        if (userNav) userNav.style.display = 'none';
        currentUser = null;
    }
}

async function handleLogout(event) {
    event.preventDefault(); // <- ye zaruri hai
    try {
        const res = await fetch('/api/logout', { 
            method: 'POST',
            credentials: 'same-origin'
        });
        const data = await res.json();
        if (data.success) {
            currentUser = null;
            updateAuthUI(false);
            showToast('Logged out successfully', 'success');
            setTimeout(() => window.location.href = '/', 1000);
        } else {
            showToast('Logout failed', 'error');
        }
    } catch (e) {
        showToast('Logout failed', 'error');
        console.error(e);
    }
}


    const logoutBtn = document.getElementById('logoutBtn');
    if (logoutBtn) logoutBtn.addEventListener('click', handleLogout);

// ------------------ Theme ------------------
function initializeTheme() {
    const theme = localStorage.getItem('theme') || 'light';
    applyTheme(theme);
}

function toggleTheme() {
    const currentTheme = document.documentElement.getAttribute('data-bs-theme');
    const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
    applyTheme(newTheme);
    localStorage.setItem('theme', newTheme);
}

function applyTheme(theme) {
    document.documentElement.setAttribute('data-bs-theme', theme);
}

    const themeToggle = document.getElementById('themeToggle');
    if (themeToggle) themeToggle.addEventListener('click', toggleTheme);

// ------------------ Toast ------------------
function showToast(message, type = 'info') {
    const toastEl = document.getElementById('liveToast');
    if (!toastEl) { alert(message); return; }

    const toastTitle = document.getElementById('toastTitle');
    const toastMessage = document.getElementById('toastMessage');
    const toastIcon = document.getElementById('toastIcon');

    let iconClass = 'bi-info-circle-fill', colorClass = 'text-primary';
    if (type === 'success') { iconClass = 'bi-check-circle-fill'; colorClass = 'text-success'; }
    else if (type === 'error') { iconClass = 'bi-x-circle-fill'; colorClass = 'text-danger'; }
    else if (type === 'warning') { iconClass = 'bi-exclamation-triangle-fill'; colorClass = 'text-warning'; }

    toastIcon.className = `${iconClass} me-2 ${colorClass}`;
    toastMessage.textContent = message;

    new bootstrap.Toast(toastEl, { autohide: true, delay: type === 'error' ? 5000 : 3000 }).show();
}

// ------------------ Moderator Pending Items ------------------
async function loadPendingItems() {
    try {
        const res = await fetch('/api/items/pending');
        const data = await res.json();
        const container = document.getElementById('pendingItemsContainer');
        if (!container) return;

        container.innerHTML = '';
        if (!data.length) { container.innerHTML = '<p>No pending items.</p>'; return; }

        data.forEach(item => {
            const div = document.createElement('div');
            div.className = 'pending-item-card card mb-2 p-2';
            div.dataset.itemId = item.id;
            div.innerHTML = `
                <h5>${item.title}</h5>
                <p>${truncateText(item.description, 150)}</p>
                <small>Submitted by: ${item.created_by_name}</small>
                <div class="mt-1">
                    <button class="btn btn-success btn-sm me-1" onclick="moderateItem(${item.id}, 'approve')">Approve</button>
                    <button class="btn btn-danger btn-sm" onclick="moderateItem(${item.id}, 'reject')">Reject</button>
                </div>
            `;
            container.appendChild(div);
        });
    } catch (e) {
        console.error(e);
        showToast('Failed to load pending items', 'error');
    }
}

async function moderateItem(itemId, action) {
    try {
        const res = await fetch(`/api/item/${itemId}/${action}`, { method: 'POST', credentials: 'same-origin' });
        const result = await res.json();
        if (result.success) {
            showToast(`Item ${action}d successfully!`, 'success');
            const card = document.querySelector(`.pending-item-card[data-item-id="${itemId}"]`);
            if (card) card.remove();
        } else {
            showToast(result.message || `Failed to ${action} item`, 'error');
        }
    } catch (e) { showToast('Network error. Please try again.', 'error'); }
}

// ------------------ Utilities ------------------
function truncateText(text, maxLength) {
    return text.length > maxLength ? text.substring(0, maxLength) + '...' : text;
}

// ------------------ Export ------------------
window.LostFoundApp = { loadPendingItems, moderateItem };
