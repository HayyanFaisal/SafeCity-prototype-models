/**
 * SENTINEL — Utilities, Toasts, Lightbox Modal, and Background Event Watchers
 */

/**
 * Display sleek glassmorphic Toast notification
 */
function showToast(message, type = 'info', title = null) {
  const container = document.getElementById('toast-container');
  if (!container) return;

  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;

  const iconMap = {
    violation: 'warning',
    success: 'check_circle',
    warning: 'error_outline',
    info: 'info'
  };
  const icon = iconMap[type] || 'info';

  const defaultTitle = type === 'violation' ? 'VIOLATION DETECTED' : (type === 'success' ? 'SYSTEM NOTIFICATION' : 'ALERT');

  toast.innerHTML = `
    <span class="material-symbols-outlined text-${type === 'violation' ? 'red-400' : (type === 'success' ? 'green-400' : 'blue-400')} text-2xl">${icon}</span>
    <div class="flex-1">
      <div class="text-xs font-bold uppercase tracking-wider text-${type === 'violation' ? 'red-400' : 'gray-300'}">${title || defaultTitle}</div>
      <div class="text-sm font-medium text-gray-100">${message}</div>
    </div>
    <button onclick="this.parentElement.remove()" class="text-gray-400 hover:text-white">
      <span class="material-symbols-outlined text-sm">close</span>
    </button>
  `;

  container.appendChild(toast);
  setTimeout(() => toast.classList.add('show'), 10);

  setTimeout(() => {
    toast.classList.remove('show');
    setTimeout(() => toast.remove(), 350);
  }, 4500);
}

/**
 * Image Lightbox / Modal
 */
function openImageModal(imgSrc, title = 'Evidence Snapshot') {
  const modal = document.getElementById('image-modal');
  const modalImg = document.getElementById('modal-image');
  const modalTitle = document.getElementById('modal-title');

  if (!modal || !modalImg) return;

  modalImg.src = imgSrc;
  if (modalTitle) modalTitle.textContent = title;
  modal.classList.add('active');
}

function closeImageModal() {
  const modal = document.getElementById('image-modal');
  if (modal) modal.classList.remove('active');
}

/**
 * Background watcher for real-time violations
 */
let _lastHelmetCount = 0;
let _lastSpeedCount = 0;
let _lastPlateCount = 0;
let _watcherInitialized = false;

function startViolationWatcher() {
  if (_watcherInitialized) return;
  _watcherInitialized = true;

  // Poll status every 3 seconds to check for delta increases
  setInterval(async () => {
    const status = await apiFetch('/api/status');
    if (!status) return;

    // Check Helmet Violations
    const helmetViolators = status.helmet?.unique_violators || 0;
    if (_lastHelmetCount > 0 && helmetViolators > _lastHelmetCount) {
      const delta = helmetViolators - _lastHelmetCount;
      showToast(`${delta} new Helmet Violation(s) detected by ByteTrack engine!`, 'violation', 'HELMET ALERT');
    }
    _lastHelmetCount = helmetViolators;

    // Check Overspeed Events
    const speedEvents = status.speed?.overspeed_events || 0;
    if (_lastSpeedCount > 0 && speedEvents > _lastSpeedCount) {
      const delta = speedEvents - _lastSpeedCount;
      showToast(`${delta} new vehicle(s) exceeded the speed limit (> 8.0 km/h)!`, 'violation', 'OVERSPEED ALERT');
    }
    _lastSpeedCount = speedEvents;

    // Check ANPR Plates Confirmed
    const plateCount = status.anpr?.plates_confirmed || 0;
    if (_lastPlateCount > 0 && plateCount > _lastPlateCount) {
      // Optional subtle feedback
    }
    _lastPlateCount = plateCount;
  }, 3500);
}
