/**
 * SENTINEL — Client-side Router, Sidebar State & Application Lifecycle
 */

const MODULE_TITLES = {
  'overview': 'Main Safety Overview',
  'anpr': 'Number Plate Scanner',
  'speed': 'Vehicle Speed Radar',
  'overspeed': 'Speed Limit Violations & Evidence',
  'helmet': 'Helmet Safety Scanner',
  'color': 'Vehicle Color & Model Finder',
  'accident': 'Accident & Crash Alerts',
  'streams': 'Camera Feeds & Settings'
};

let currentActiveModule = 'overview';
let activePollingTimers = [];

/**
 * Stop all active polling intervals when switching modules
 */
function clearModulePolling() {
  activePollingTimers.forEach(id => clearInterval(id));
  activePollingTimers = [];
}

/**
 * Register a timer to be automatically cleared on next route change
 */
function registerPolling(timerId) {
  activePollingTimers.push(timerId);
}

/**
 * Main Router function
 */
function navigateToModule(moduleKey) {
  if (!MODULE_TITLES[moduleKey]) {
    moduleKey = 'overview';
  }

  clearModulePolling();
  currentActiveModule = moduleKey;

  // Update URL hash without reload
  window.location.hash = moduleKey;

  // Update Topbar Breadcrumb & Title
  const breadcrumbEl = document.getElementById('topbar-breadcrumb');
  if (breadcrumbEl) {
    breadcrumbEl.innerHTML = `
      <span class="text-gray-400">Home</span>
      <span class="material-symbols-outlined text-xs text-gray-500">chevron_right</span>
      <span class="text-primary font-semibold">${MODULE_TITLES[moduleKey]}</span>
    `;
  }

  // Update Sidebar active item highlight
  document.querySelectorAll('.nav-item').forEach(el => {
    const route = el.getAttribute('data-route');
    if (route === moduleKey) {
      el.classList.add('bg-primary/10', 'text-primary', 'border-l-4', 'border-primary');
      el.classList.remove('text-gray-400', 'hover:text-gray-200');
    } else {
      el.classList.remove('bg-primary/10', 'text-primary', 'border-l-4', 'border-primary');
      el.classList.add('text-gray-400', 'hover:text-gray-200');
    }
  });

  // Call the dedicated module render function
  const renderFunctions = {
    'overview': window.renderOverviewModule,
    'anpr': window.renderANPRModule,
    'speed': window.renderSpeedModule,
    'overspeed': window.renderOverspeedModule,
    'helmet': window.renderHelmetModule,
    'color': window.renderColorModule,
    'accident': window.renderAccidentModule,
    'streams': window.renderStreamsModule
  };

  const fn = renderFunctions[moduleKey];
  if (typeof fn === 'function') {
    fn();
  } else {
    console.error(`Render function not found for module: ${moduleKey}`);
  }

  // Scroll to top of main container
  const mainContent = document.getElementById('main-content');
  if (mainContent) mainContent.scrollTop = 0;
}

/**
 * Global Live Clock
 */
function startLiveClock() {
  const clockEl = document.getElementById('topbar-clock');
  const dateEl = document.getElementById('topbar-date');
  if (!clockEl) return;

  const update = () => {
    const now = new Date();
    clockEl.textContent = now.toTimeString().slice(0, 8);
    if (dateEl) {
      dateEl.textContent = now.toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' });
    }
  };
  update();
  setInterval(update, 1000);
}

/**
 * Sidebar Collapse Toggle
 */
function setupSidebarToggle() {
  const sidebar = document.getElementById('sidebar');
  const toggleBtn = document.getElementById('sidebar-toggle');
  if (!sidebar || !toggleBtn) return;

  toggleBtn.addEventListener('click', () => {
    sidebar.classList.toggle('collapsed');
    const isCollapsed = sidebar.classList.contains('collapsed');
    localStorage.setItem('sentinel_sidebar_collapsed', isCollapsed ? 'true' : 'false');
  });

  // Restore state
  if (localStorage.getItem('sentinel_sidebar_collapsed') === 'true') {
    sidebar.classList.add('collapsed');
  }
}

/**
 * Bind Nav Item click handlers
 */
function setupNavigationListeners() {
  document.querySelectorAll('.nav-item').forEach(el => {
    el.addEventListener('click', e => {
      e.preventDefault();
      const route = el.getAttribute('data-route');
      navigateToModule(route);
    });
  });

  // Handle browser back/forward or hash changes
  window.addEventListener('hashchange', () => {
    const hashRoute = window.location.hash.replace('#', '');
    if (hashRoute && hashRoute !== currentActiveModule) {
      navigateToModule(hashRoute);
    }
  });
}

/**
 * Global Keyboard shortcuts (e.g. Esc to close modal)
 */
function setupKeyboardListeners() {
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape') {
      closeImageModal();
    }
  });
}

// Boot up application on DOM load
document.addEventListener('DOMContentLoaded', () => {
  startLiveClock();
  setupSidebarToggle();
  setupNavigationListeners();
  setupKeyboardListeners();
  startViolationWatcher();

  // Initial Route from URL hash or default to overview
  const initialHash = window.location.hash.replace('#', '') || 'overview';
  navigateToModule(initialHash);
});
