/**
 * SENTINEL — Central API Communication & Polling Layer
 */

const API_BASE = window.location.origin;

/**
 * Fetch JSON safely with error suppression.
 */
async function apiFetch(endpoint) {
  try {
    const url = endpoint.startsWith('http') ? endpoint : `${API_BASE}${endpoint}`;
    const res = await fetch(url);
    if (!res.ok) {
      return null;
    }
    return await res.json();
  } catch (err) {
    // console.warn(`[API] Fetch error for ${endpoint}:`, err);
    return null;
  }
}

/**
 * Post JSON data to backend.
 */
async function apiPost(endpoint, bodyData) {
  try {
    const url = endpoint.startsWith('http') ? endpoint : `${API_BASE}${endpoint}`;
    const res = await fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(bodyData)
    });
    return await res.json();
  } catch (err) {
    console.error(`[API] Post error for ${endpoint}:`, err);
    return { error: err.message };
  }
}

/**
 * Upload FormData (e.g. video files).
 */
async function apiUpload(endpoint, formData) {
  try {
    const url = endpoint.startsWith('http') ? endpoint : `${API_BASE}${endpoint}`;
    const res = await fetch(url, {
      method: 'POST',
      body: formData
    });
    return await res.json();
  } catch (err) {
    console.error(`[API] Upload error for ${endpoint}:`, err);
    return { error: err.message };
  }
}

/**
 * Start a recurring polling timer that triggers immediately once, then at ms interval.
 */
function pollEndpoint(endpoint, intervalMs, callback) {
  const execute = async () => {
    const data = await apiFetch(endpoint);
    if (data !== null) {
      callback(data);
    }
  };
  execute();
  return setInterval(execute, intervalMs);
}

/**
 * Build asset URL helpers
 */
function getImageUrl(path) {
  if (!path) return '';
  if (path.startsWith('http') || path.startsWith('data:')) return path;
  return `${API_BASE}${path.startsWith('/') ? path : '/' + path}`;
}

function getVideoUrl(moduleName) {
  return `${API_BASE}/video/${moduleName}`;
}

function getLiveStreamUrl(moduleName) {
  return `${API_BASE}/stream/${moduleName}`;
}

function formatTimestamp(isoOrSec) {
  if (!isoOrSec) return '--';
  if (typeof isoOrSec === 'number' || !isNaN(parseFloat(isoOrSec)) && !isoOrSec.includes('T')) {
    const totalSec = Math.floor(parseFloat(isoOrSec));
    const mins = String(Math.floor(totalSec / 60)).padStart(2, '0');
    const secs = String(totalSec % 60).padStart(2, '0');
    return `${mins}:${secs}`;
  }
  try {
    const d = new Date(isoOrSec);
    return d.toTimeString().slice(0, 8);
  } catch {
    return String(isoOrSec);
  }
}
