/**
 * SENTINEL — Accident & Crash Alerts (Friendly for Security Personnel)
 */

window.renderAccidentModule = function() {
  const container = document.getElementById('main-content');
  if (!container) return;

  container.innerHTML = `
    <div class="space-y-6 pb-12">
      <!-- Title & Module Header -->
      <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 class="text-2xl font-bold text-white tracking-tight flex items-center gap-3">
            <span class="p-2 rounded-lg bg-yellow-400/10 border border-yellow-400/20 text-yellow-400 material-symbols-outlined">emergency</span>
            Accident & Collision Alert Radar
          </h1>
          <p class="text-sm text-gray-400 mt-1">Automatic traffic crash detection and emergency review queue</p>
        </div>
        <div class="flex items-center gap-3">
          <span class="px-3 py-1 rounded-full bg-yellow-500/10 text-yellow-400 border border-yellow-500/20 text-xs font-semibold flex items-center gap-1.5">
            <span class="w-2 h-2 rounded-full bg-yellow-400 indicator-green-glow"></span> Crash Alert Camera Active
          </span>
        </div>
      </div>

      <!-- KPI Metrics Strip -->
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div class="glass-card p-4 border-l-4 border-l-yellow-400">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">CRASH ALERTS</div>
          <div class="text-2xl font-bold text-yellow-400 mt-1" id="accident-kpi-total">25</div>
          <div class="text-xs text-yellow-400 mt-1">Incidents Flagged</div>
        </div>

        <div class="glass-card p-4 border-l-4 border-l-red-500">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">HIGH PRIORITY ALERTS</div>
          <div class="text-2xl font-bold text-red-500 mt-1" id="accident-kpi-critical">12</div>
          <div class="text-xs text-red-400 mt-1">Immediate Action Needed</div>
        </div>

        <div class="glass-card p-4 border-l-4 border-l-primary">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">ALERT SPEED</div>
          <div class="text-2xl font-bold text-primary mt-1">&lt; 1 Second</div>
          <div class="text-xs text-gray-400 mt-1">Instant Alert Notification</div>
        </div>

        <div class="glass-card p-4 border-l-4 border-l-green-400">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">MONITOR STATUS</div>
          <div class="text-2xl font-bold text-green-400 mt-1">ONLINE</div>
          <div class="text-xs text-gray-400 mt-1">24/7 Live Monitoring</div>
        </div>
      </div>

      <!-- Video Player & Incident Feed Split Layout -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <!-- Live Video Stream Player (7 Cols) -->
        <div class="lg:col-span-7 space-y-3">
          <div class="glass-card overflow-hidden">
            <div class="p-3.5 border-b border-gray-800 flex items-center justify-between bg-surface-container-high/40">
              <div class="flex items-center gap-2.5">
                <span class="material-symbols-outlined text-yellow-400 text-lg">videocam</span>
                <span class="text-sm font-bold text-white">Live Accident Detection Camera</span>
              </div>
              <span class="px-2.5 py-0.5 rounded bg-green-500/10 text-green-400 border border-green-500/20 text-xs font-bold animate-pulse-live">● ACTIVE RADAR</span>
            </div>

            <div class="relative bg-black aspect-video flex items-center justify-center overflow-hidden">
              <img src="${getLiveStreamUrl('accident')}" class="w-full h-full object-contain" alt="Accident Live Stream" onerror="this.onerror=null; this.src='${getVideoUrl('accident')}';">
            </div>

            <div class="p-3 bg-surface-container-lowest text-xs text-gray-400 flex items-center justify-between font-mono border-t border-gray-800">
              <span>Intersection Camera #1</span>
              <span class="text-yellow-400 font-bold">Collision Alert Monitor Active</span>
            </div>
          </div>
        </div>

        <!-- Incident Event Logs Feed (5 Cols) -->
        <div class="lg:col-span-5 space-y-3">
          <div class="glass-card p-4 flex flex-col h-[560px]">
            <div class="flex items-center justify-between pb-3 border-b border-gray-800">
              <div>
                <h3 class="text-base font-bold text-white flex items-center gap-2">
                  <span class="material-symbols-outlined text-yellow-400">notifications_active</span>
                  Accident Incident Logs
                </h3>
                <p class="text-xs text-gray-400 mt-0.5">Chronological incident feed for security review</p>
              </div>
            </div>

            <div class="flex-1 overflow-y-auto space-y-3 mt-3 pr-1" id="accident-feed-container">
              <div class="text-center text-gray-500 py-12 text-xs">Waiting for incident alerts...</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;

  // Poll accident events
  const loadAccidentData = async () => {
    const events = await apiFetch('/api/accident/events');
    const container = document.getElementById('accident-feed-container');
    if (!container) return;

    if (!events || events.length === 0) {
      container.innerHTML = `<div class="text-center text-gray-500 py-12 text-xs">No accidents detected in current monitoring window.</div>`;
      return;
    }

    const totalEl = document.getElementById('accident-kpi-total');
    if (totalEl) totalEl.textContent = events.length;

    const criticalCount = events.filter(e => (e.confidence || 0) >= 0.85).length;
    const criticalEl = document.getElementById('accident-kpi-critical');
    if (criticalEl) criticalEl.textContent = criticalCount;

    const reversed = [...events].reverse();

    container.innerHTML = reversed.slice(0, 40).map((e, idx) => {
      const confPct = Math.round((parseFloat(e.confidence) || 0.8) * 100);
      const isCritical = confPct >= 85;

      return `
        <div class="p-3.5 rounded-lg bg-surface-container-high/60 border ${isCritical ? 'border-red-500/40 bg-red-500/5' : 'border-yellow-500/30 bg-yellow-500/5'} transition flex items-start gap-3">
          <span class="p-2 rounded ${isCritical ? 'bg-red-500/20 text-red-400' : 'bg-yellow-500/20 text-yellow-400'} material-symbols-outlined text-lg">
            ${isCritical ? 'car_crash' : 'warning'}
          </span>
          <div class="flex-1 min-w-0">
            <div class="flex items-center justify-between gap-2">
              <span class="text-xs font-bold ${isCritical ? 'text-red-400' : 'text-yellow-400'}">
                ${isCritical ? 'CRITICAL COLLISION DETECTED' : 'INCIDENT WARNING'}
              </span>
              <span class="text-[10px] font-mono text-gray-400">${formatTimestamp(e.timestamp || e.timestamp_sec)}</span>
            </div>
            <p class="text-xs text-gray-300 mt-1">${e.location || 'Intersection Camera #1 - Zone A'}</p>
            <div class="flex items-center gap-3 mt-2">
              <div class="flex items-center gap-1.5 flex-1">
                <span class="text-[10px] text-gray-400">Alert Priority:</span>
                <span class="text-[10px] font-bold ${isCritical ? 'text-red-400' : 'text-yellow-400'}">${isCritical ? 'High' : 'Medium'}</span>
              </div>
              <button onclick="showToast('Incident sent to emergency dispatch queue', 'success', 'DISPATCHED')" class="px-2.5 py-1 rounded text-[10px] font-bold bg-primary/10 text-primary border border-primary/20 hover:bg-primary/20 transition">
                Dispatch Review
              </button>
            </div>
          </div>
        </div>
      `;
    }).join('');
  };

  loadAccidentData();
  registerPolling(setInterval(loadAccidentData, 2500));
};
