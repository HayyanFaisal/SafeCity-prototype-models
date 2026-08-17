/**
 * Sentinel ITMS Command Center Frontend Application Logic
 * Real-time dynamic updates, live telemetry, and instant analytics.
 */

let trafficChart = null;
let violationsChart = null;
let lastViolationCount = 0;

// Initial Load
document.addEventListener('DOMContentLoaded', () => {
    initClock();
    fetchAnalytics();
    initRealtimePolling();
});

// Clock
function initClock() {
    setInterval(() => {
        const now = new Date();
        const el = document.getElementById('live-clock');
        if (el) el.innerText = now.toTimeString().split(' ')[0];
    }, 1000);
}

// Navigation View Switcher
function switchView(viewName) {
    const views = ['dashboard', 'live', 'anpr', 'speed', 'overspeed', 'helmet', 'vmmr', 'accident', 'alerts'];
    views.forEach(v => {
        const sec = document.getElementById(`view-${v}`);
        const nav = document.getElementById(`nav-${v}`);
        if (sec) sec.classList.add('hidden');
        if (nav) nav.classList.remove('bg-slate-800', 'text-white', 'border-l-4', 'border-cyan-400');
    });

    const activeSec = document.getElementById(`view-${viewName}`);
    const activeNav = document.getElementById(`nav-${viewName}`);
    if (activeSec) activeSec.classList.remove('hidden');
    if (activeNav) activeNav.classList.add('bg-slate-800', 'text-white', 'border-l-4', 'border-cyan-400');

    // Title update
    const titles = {
        'dashboard': 'Executive Traffic Analytics Dashboard',
        'live': 'Live Control Room & Inference Sandbox',
        'anpr': 'Automatic Number Plate Recognition Studio',
        'speed': 'Planar Homography Speed Radar',
        'overspeed': 'Overspeeding Enforcement & Integrated ANPR',
        'helmet': 'Motorcycle Helmet Compliance & ANPR Tracking',
        'vmmr': 'Vehicle Make, Model & Color Profiler',
        'accident': 'Emergency Accident & Hazard Response Room',
        'alerts': 'TextBee SMS Alerts & Officer Notifications'
    };
    const titleEl = document.getElementById('view-title');
    if (titleEl) titleEl.innerText = titles[viewName] || 'Command Center';

    fetchAnalytics();
}

// Fetch Analytics & Refresh UI
async function fetchAnalytics() {
    try {
        const res = await fetch('/api/analytics');
        const data = await res.json();

        // Update KPI Counters
        if (document.getElementById('stat-total-flow'))
            document.getElementById('stat-total-flow').innerText = data.summary.total_vehicles.toLocaleString();
        if (document.getElementById('stat-avg-speed'))
            document.getElementById('stat-avg-speed').innerHTML = `${data.summary.average_speed_kmh} <span class="text-sm font-normal text-slate-400">km/h</span>`;
        if (document.getElementById('stat-violations'))
            document.getElementById('stat-violations').innerText = data.summary.total_violations;
        if (document.getElementById('stat-sms-dispatches'))
            document.getElementById('stat-sms-dispatches').innerText = data.recent_sms_logs.length;

        // Render / Update Charts
        renderTrafficChart(data.charts.hourly_labels, data.charts.hourly_inflow);
        renderViolationsDonut(data.charts.violations_breakdown);

        // Populate Tables & Cards
        populateDashboardViolations(data.recent_violations);
        populateAnprGallery(data.recent_violations);
        populateOverspeedCards(data.recent_violations);
        populateHelmetCards(data.recent_violations);
        populateAccidentCards(data.recent_violations);
        populateSmsLogs(data.recent_sms_logs);

    } catch (e) {
        console.error("Failed to load analytics:", e);
    }
}

// Traffic Flow Chart
function renderTrafficChart(labels, data) {
    const ctx = document.getElementById('trafficFlowChart')?.getContext('2d');
    if (!ctx) return;
    if (trafficChart) {
        trafficChart.data.labels = labels;
        trafficChart.data.datasets[0].data = data;
        trafficChart.update();
        return;
    }

    trafficChart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [{
                label: 'Vehicle Inflow Rate (Vehicles/Hour)',
                data: data,
                borderColor: '#06b6d4',
                backgroundColor: 'rgba(6, 182, 212, 0.15)',
                tension: 0.4,
                fill: true,
                borderWidth: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                x: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } },
                y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#94a3b8' } }
            }
        }
    });
}

// Violations Donut
function renderViolationsDonut(breakdown) {
    const ctx = document.getElementById('violationsDonutChart')?.getContext('2d');
    if (!ctx) return;
    if (violationsChart) {
        violationsChart.data.labels = Object.keys(breakdown);
        violationsChart.data.datasets[0].data = Object.values(breakdown);
        violationsChart.update();
        return;
    }

    violationsChart = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: Object.keys(breakdown),
            datasets: [{
                data: Object.values(breakdown),
                backgroundColor: ['#ef4444', '#6366f1', '#f59e0b', '#06b6d4'],
                borderWidth: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { position: 'bottom', labels: { color: '#94a3b8', font: { size: 10 } } }
            }
        }
    });
}

// Populate Dashboard Infractions Table
function populateDashboardViolations(violations) {
    const tbody = document.getElementById('dashboard-violations-tbody');
    if (!tbody) return;
    tbody.innerHTML = '';

    violations.forEach(v => {
        const tr = document.createElement('tr');
        tr.className = 'hover:bg-slate-800/40 transition-colors border-b border-brand-border/30';
        tr.innerHTML = `
            <td class="p-3.5 font-mono text-cyan-400">${v.id}</td>
            <td class="p-3.5 text-slate-400">${v.time_display || v.timestamp}</td>
            <td class="p-3.5 font-bold ${v.type.includes('Accident') ? 'text-red-400' : 'text-amber-400'}">${v.type}</td>
            <td class="p-3.5"><span class="plate-badge">${v.plate_number}</span></td>
            <td class="p-3.5 font-mono font-bold ${v.speed_kmh > 50 ? 'text-rose-400' : 'text-emerald-400'}">${v.speed_kmh} km/h</td>
            <td class="p-3.5 text-slate-300">${v.location}</td>
            <td class="p-3.5">
                <span class="px-2 py-0.5 rounded text-[10px] uppercase font-bold bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                    ${v.status || 'Active'}
                </span>
            </td>
        `;
        tbody.appendChild(tr);
    });
}

// Populate ANPR Gallery
function populateAnprGallery(violations) {
    const gallery = document.getElementById('anpr-plate-gallery');
    if (!gallery) return;
    gallery.innerHTML = '';

    violations.forEach((v) => {
        if (v.plate_number === 'N/A' || v.plate_number === 'UNKNOWN') return;
        const card = document.createElement('div');
        card.className = 'glass-panel p-4 rounded-xl flex flex-col justify-between space-y-3';
        card.innerHTML = `
            <div class="flex justify-between items-center">
                <span class="plate-badge text-sm">${v.plate_number}</span>
                <span class="text-[10px] font-mono text-emerald-400">96.8% Conf</span>
            </div>
            <div class="bg-slate-950 p-2 rounded border border-brand-border flex items-center justify-center h-20">
                <span class="font-mono text-lg font-bold tracking-widest text-white border border-slate-700 px-3 py-1 rounded bg-black">
                    ${v.plate_number}
                </span>
            </div>
            <div class="text-[11px] text-slate-400 flex justify-between">
                <span>Type: ${v.vehicle_class || 'Vehicle'}</span>
                <span>${v.time_display || '18:20:00'}</span>
            </div>
        `;
        gallery.appendChild(card);
    });
}

// Populate Overspeed + ANPR Cards
function populateOverspeedCards(violations) {
    const container = document.getElementById('overspeed-cards-container');
    if (!container) return;
    container.innerHTML = '';

    const overspeeds = violations.filter(v => v.type.includes('Overspeed') || v.speed_kmh > 50);
    overspeeds.forEach(v => {
        const card = document.createElement('div');
        card.className = 'glass-panel p-5 rounded-xl border-rose-500/30 space-y-3';
        card.innerHTML = `
            <div class="flex justify-between items-center">
                <span class="text-xs font-bold text-rose-400 flex items-center gap-1">
                    <span class="material-symbols-outlined text-sm">electric_meter</span> OVERSPEED CITATION
                </span>
                <span class="font-mono text-xs text-slate-400">${v.time_display || '18:22:00'}</span>
            </div>
            <div class="p-3 bg-slate-950 rounded-lg border border-brand-border flex items-center justify-between">
                <div>
                    <span class="text-xs text-slate-400">Recorded Velocity</span>
                    <p class="text-2xl font-extrabold font-mono text-rose-400">${v.speed_kmh} <span class="text-xs text-slate-400">km/h</span></p>
                </div>
                <div class="text-right">
                    <span class="text-xs text-slate-400">Limit</span>
                    <p class="text-base font-bold font-mono text-amber-400">${v.speed_limit || 50} km/h</p>
                </div>
            </div>
            <div class="flex items-center justify-between pt-2 border-t border-brand-border/40">
                <span class="plate-badge">${v.plate_number}</span>
                <span class="text-xs text-emerald-400">SMS Alert Triggered</span>
            </div>
        `;
        container.appendChild(card);
    });
}

// Populate Helmet Infraction Cards
function populateHelmetCards(violations) {
    const container = document.getElementById('helmet-cards-container');
    if (!container) return;
    container.innerHTML = '';

    const helmets = violations.filter(v => v.type.includes('Helmet'));
    helmets.forEach(v => {
        const card = document.createElement('div');
        card.className = 'glass-panel p-5 rounded-xl border-indigo-500/30 space-y-3';
        card.innerHTML = `
            <div class="flex justify-between items-center">
                <span class="text-xs font-bold text-indigo-400 flex items-center gap-1">
                    <span class="material-symbols-outlined text-sm">sports_motorsports</span> NO-HELMET DETECTED
                </span>
                <span class="font-mono text-xs text-slate-400">${v.time_display || '18:24:00'}</span>
            </div>
            <div class="p-3 bg-slate-950 rounded-lg border border-brand-border space-y-1 text-xs">
                <p class="text-slate-300">Rider Compliance: <span class="text-rose-400 font-bold">NON-COMPLIANT</span></p>
                <p class="text-slate-400">Vehicle: Motorbike</p>
                <p class="text-slate-400">Paired Plate: <span class="plate-badge text-xs">${v.plate_number}</span></p>
            </div>
        `;
        container.appendChild(card);
    });
}

// Populate Accident Freeze Frames
function populateAccidentCards(violations) {
    const container = document.getElementById('accident-cards-container');
    if (!container) return;
    container.innerHTML = '';

    const accidents = violations.filter(v => v.type.includes('Accident'));
    accidents.forEach(v => {
        const card = document.createElement('div');
        card.className = 'glass-panel p-5 rounded-xl border-red-500/40 space-y-3';
        card.innerHTML = `
            <div class="flex justify-between items-center">
                <span class="text-xs font-bold text-red-400 flex items-center gap-1">
                    <span class="material-symbols-outlined text-sm animate-pulse">emergency</span> COLLISION DETECTED
                </span>
                <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-red-500/20 text-red-300">CRITICAL</span>
            </div>
            <div class="p-3 bg-slate-950 rounded-lg border border-brand-border text-xs text-slate-300">
                <p class="font-bold text-white mb-1">${v.severity || 'Multi-Vehicle Collision'}</p>
                <p class="text-slate-400">Location: ${v.location || 'Intersection Cam-02'}</p>
                <p class="text-slate-400">Timestamp: ${v.timestamp || '18:25:00'}</p>
            </div>
            <button class="w-full py-2 bg-red-600 hover:bg-red-500 text-white font-bold text-xs rounded-lg transition-colors">
                Broadcast Emergency Response (TextBee Alert Sent)
            </button>
        `;
        container.appendChild(card);
    });
}

// Populate SMS Dispatch Logs
function populateSmsLogs(logs) {
    const container = document.getElementById('sms-logs-container');
    if (!container) return;
    container.innerHTML = '';

    logs.forEach(l => {
        const div = document.createElement('div');
        div.className = 'p-3 bg-brand-dark rounded-lg border border-brand-border flex items-center justify-between';
        div.innerHTML = `
            <div>
                <p class="font-bold text-slate-200">${l.module}</p>
                <p class="text-slate-400 text-[11px]">${l.recipient_name} (${l.recipient_phone})</p>
                <p class="text-slate-500 text-[10px] truncate max-w-xs">${l.message}</p>
            </div>
            <div class="text-right font-mono">
                <span class="px-2 py-0.5 rounded text-[10px] font-bold ${l.status === 'Delivered' ? 'bg-emerald-500/10 text-emerald-400' : 'bg-amber-500/10 text-amber-400'}">
                    ${l.status}
                </span>
                <p class="text-[10px] text-slate-500 mt-1">${l.timestamp}</p>
            </div>
        `;
        container.appendChild(div);
    });
}

// Dynamic Speed Limit Adjuster (Real-Time Backend Update)
async function adjustSpeedLimit(val) {
    document.getElementById('speed-limit-val').innerText = val;
    document.getElementById('header-speed-limit').innerText = `${val} km/h`;
    
    try {
        await fetch('/api/config/speed_limit', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ speed_limit: parseFloat(val) })
        });
    } catch (e) {
        console.error("Failed to update speed limit:", e);
    }
}

// Change Video Source
async function changeVideoSource(source) {
    try {
        await fetch('/api/config/video_source', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ source: source })
        });
        const img = document.getElementById('live-video-stream');
        if (img) img.src = `/video_feed?t=${new Date().getTime()}`;
        fetchAnalytics();
    } catch (e) {
        console.error("Failed to switch video source:", e);
    }
}

// Upload Custom Video
async function uploadCustomVideo(event) {
    const file = event.target.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    try {
        const res = await fetch('/api/upload_video', {
            method: 'POST',
            body: formData
        });
        const data = await res.json();
        alert(data.message);
        const img = document.getElementById('live-video-stream');
        if (img) img.src = `/video_feed?t=${new Date().getTime()}`;
    } catch (e) {
        alert("Upload failed: " + e.message);
    }
}

// Active AI Pipeline Modules State
let activeModulesState = {
    anpr: true,
    speed: true,
    helmet: true,
    accident: true
};

// Dynamic Animated AI Module Button Toggle
async function toggleModuleButton(moduleName) {
    if (activeModulesState.hasOwnProperty(moduleName)) {
        activeModulesState[moduleName] = !activeModulesState[moduleName];
    }
    
    const btn = document.getElementById(`btn-mod-${moduleName}`);
    const activeClass = `active-${moduleName}`;
    
    if (btn) {
        if (activeModulesState[moduleName]) {
            btn.classList.add(activeClass);
        } else {
            btn.classList.remove(activeClass);
        }
    }

    const payload = {
        anpr: activeModulesState.anpr,
        speed: activeModulesState.speed,
        helmet: activeModulesState.helmet,
        vmmr: true,
        accident: activeModulesState.accident
    };

    try {
        await fetch('/api/config/modules', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
    } catch (e) {
        console.error("Failed to update pipeline modules:", e);
    }
}

// Save Officer Phone Number
async function saveOfficerPhone() {
    const phoneInput = document.getElementById('officer-phone-input');
    const phone = phoneInput ? phoneInput.value.trim() : "03055541713";
    try {
        const res = await fetch('/api/config/recipient_phone', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ phone: phone })
        });
        const data = await res.json();
        alert(`Security Officer Number Saved: ${data.recipient_phone}`);
    } catch (e) {
        alert("Failed to save phone number: " + e.message);
    }
}

// Send Test SMS via TextBee Webhook
async function sendTestSms() {
    const phoneInput = document.getElementById('officer-phone-input');
    const msgInput = document.getElementById('officer-msg-input');
    const phone = phoneInput ? phoneInput.value.trim() : "03055541713";
    const msg = msgInput ? msgInput.value.trim() : "[SENTINEL ITMS] Security Officer alert gateway connected to your Jazz terminal.";

    try {
        const res = await fetch('/api/alerts/test', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                phone: phone,
                message: msg
            })
        });
        const data = await res.json();
        alert(`TextBee SMS Dispatch: ${data.status} (Status Code: ${data.status_code})\nSent to: ${phone}`);
        fetchAnalytics();
    } catch (e) {
        alert("TextBee SMS dispatch error: " + e.message);
    }
}

// Real-Time Polling for live telemetry and database refreshes
function initRealtimePolling() {
    setInterval(async () => {
        try {
            const res = await fetch('/api/telemetry');
            const data = await res.json();
            
            if (data.telemetry?.fps) {
                const fpsEl = document.getElementById('header-fps');
                if (fpsEl) fpsEl.innerText = `${data.telemetry.fps} FPS`;
            }

            // Stream into telemetry drawer
            const logEl = document.getElementById('live-telemetry-log');
            if (logEl && data.telemetry) {
                const item = document.createElement('div');
                item.className = 'p-2 bg-slate-900/60 rounded border border-brand-border/40';
                item.innerHTML = `
                    <span class="text-slate-400">[${new Date().toLocaleTimeString()}]</span>
                    <span class="text-emerald-400">FPS: ${data.telemetry.fps}</span> | 
                    <span class="text-cyan-400">Vehicles: ${data.telemetry.active_vehicles}</span>
                `;
                logEl.prepend(item);
                if (logEl.children.length > 20) {
                    logEl.lastChild.remove();
                }
            }
        } catch (e) {}
    }, 1500);

    // Refresh analytics and event logs every 3 seconds
    setInterval(fetchAnalytics, 3000);
}
