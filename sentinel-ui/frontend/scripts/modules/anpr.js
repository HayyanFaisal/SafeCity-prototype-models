/**
 * SENTINEL — Number Plate Scanner Module Renderer (Friendly for Security Personnel)
 */

let _anprActivityChart = null;

window.renderANPRModule = function() {
  const container = document.getElementById('main-content');
  if (!container) return;

  container.innerHTML = `
    <div class="space-y-6 pb-12">
      <!-- Title & Module Header -->
      <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 class="text-2xl font-bold text-white tracking-tight flex items-center gap-3">
            <span class="p-2 rounded-lg bg-cyan-400/10 border border-cyan-400/20 text-cyan-400 material-symbols-outlined">badge</span>
            Number Plate Scanner & Vehicle Identifier
          </h1>
          <p class="text-sm text-gray-400 mt-1">Live camera stream with automatic number plate recognition and photo evidence</p>
        </div>
        <div class="flex items-center gap-3">
          <span class="px-3 py-1 rounded-full bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 text-xs font-semibold flex items-center gap-1.5">
            <span class="w-2 h-2 rounded-full bg-cyan-400 indicator-green-glow"></span> Plate Scanner Active
          </span>
        </div>
      </div>

      <!-- KPI Metrics Strip -->
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div class="glass-card p-4 border-l-4 border-l-cyan-400">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">SCANNED VEHICLES</div>
          <div class="text-2xl font-bold text-cyan-400 mt-1" id="anpr-kpi-confirmed">29</div>
          <div class="text-xs text-gray-400 mt-1">Unique Plates Logged</div>
        </div>

        <div class="glass-card p-4 border-l-4 border-l-primary">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">LIVE DETECTIONS</div>
          <div class="text-2xl font-bold text-primary mt-1" id="anpr-kpi-total">29</div>
          <div class="text-xs text-gray-400 mt-1">Real-time camera reads</div>
        </div>

        <div class="glass-card p-4 border-l-4 border-l-green-400">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">SCAN QUALITY</div>
          <div class="text-2xl font-bold text-green-400 mt-1" id="anpr-kpi-conf">High (92%)</div>
          <div class="text-xs text-gray-400 mt-1">Clear Optical Read</div>
        </div>

        <div class="glass-card p-4 border-l-4 border-l-purple-400">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">CAMERA SPEED</div>
          <div class="text-2xl font-bold text-purple-400 mt-1" id="anpr-kpi-fps">28.5 FPS</div>
          <div class="text-xs text-gray-400 mt-1">Smooth Live Video</div>
        </div>
      </div>

      <!-- Visual Analytics Gauges Strip -->
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <!-- Scan Quality Meter -->
        <div class="glass-card p-4 flex flex-col justify-between">
          <div class="flex items-center justify-between text-xs text-gray-400 font-bold uppercase">
            <span>Read Quality Level</span>
            <span class="text-green-400 font-mono">High Quality</span>
          </div>
          <div class="space-y-2 mt-3 text-xs">
            <div>
              <div class="flex justify-between text-gray-300 text-[11px] mb-1">
                <span>Clear Reads</span>
                <span class="font-mono text-green-400 font-bold">85%</span>
              </div>
              <div class="w-full bg-gray-800 h-2 rounded-full overflow-hidden">
                <div class="bg-green-400 h-full rounded-full" style="width: 85%"></div>
              </div>
            </div>
            <div>
              <div class="flex justify-between text-gray-300 text-[11px] mb-1">
                <span>Moderate Reads</span>
                <span class="font-mono text-orange-400 font-bold">15%</span>
              </div>
              <div class="w-full bg-gray-800 h-2 rounded-full overflow-hidden">
                <div class="bg-orange-400 h-full rounded-full" style="width: 15%"></div>
              </div>
            </div>
          </div>
        </div>

        <!-- Road Lane Distribution -->
        <div class="glass-card p-4 flex flex-col justify-between">
          <div class="flex items-center justify-between text-xs text-gray-400 font-bold uppercase">
            <span>Traffic Lane Split</span>
            <span class="text-cyan-400 font-mono">2 Lanes Monitored</span>
          </div>
          <div class="grid grid-cols-2 gap-3 mt-3">
            <div class="p-3 rounded-lg bg-surface-container-high/60 border border-gray-800 text-center">
              <div class="text-xs text-gray-400 font-bold">MAIN ROAD</div>
              <div class="text-xl font-bold text-cyan-400 mt-1 font-mono">70%</div>
              <div class="text-[10px] text-gray-500 mt-0.5">Primary Traffic</div>
            </div>
            <div class="p-3 rounded-lg bg-surface-container-high/60 border border-gray-800 text-center">
              <div class="text-xs text-gray-400 font-bold">RIGHT LANE</div>
              <div class="text-xl font-bold text-yellow-400 mt-1 font-mono">30%</div>
              <div class="text-[10px] text-gray-500 mt-0.5">Far Lane Camera</div>
            </div>
          </div>
        </div>

        <!-- Live Scan Rate Chart -->
        <div class="glass-card p-4 flex flex-col justify-between">
          <div class="flex items-center justify-between text-xs text-gray-400 font-bold uppercase">
            <span>Vehicle Scan Flow</span>
            <span class="text-primary font-mono font-bold">Live</span>
          </div>
          <div class="h-24 mt-2">
            <canvas id="anpr-scans-chart"></canvas>
          </div>
        </div>
      </div>

      <!-- Split Layout: Live Video (7 Cols) + Evidence Table (5 Cols) -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <!-- Live Video Stream Player (7 Cols) -->
        <div class="lg:col-span-7 space-y-3">
          <div class="glass-card overflow-hidden">
            <div class="p-3.5 border-b border-gray-800 flex items-center justify-between bg-surface-container-high/40">
              <div class="flex items-center gap-2.5">
                <span class="material-symbols-outlined text-cyan-400 text-lg">videocam</span>
                <span class="text-sm font-bold text-white">Live Camera Feed & Plate Overlay</span>
              </div>
              <span class="px-2.5 py-0.5 rounded bg-green-500/10 text-green-400 border border-green-500/20 text-xs font-bold animate-pulse-live">● LIVE CAMERA FEED</span>
            </div>

            <!-- Live Stream Viewport -->
            <div class="relative bg-black aspect-video flex items-center justify-center overflow-hidden">
              <img src="${getLiveStreamUrl('anpr')}" class="w-full h-full object-contain" alt="Live Plate Stream" onerror="this.onerror=null; this.src='${getVideoUrl('anpr')}';">
            </div>

            <div class="p-3 bg-surface-container-lowest text-xs text-gray-400 flex items-center justify-between font-mono border-t border-gray-800">
              <span>Main Gate Road Camera #1</span>
              <span class="text-cyan-400 font-bold">Real-Time Plate Extraction Active</span>
            </div>
          </div>
        </div>

        <!-- Real-Time Plate Log Table (5 Cols) -->
        <div class="lg:col-span-5 space-y-3">
          <div class="glass-card p-4 flex flex-col h-[560px]">
            <div class="flex items-center justify-between pb-3 border-b border-gray-800">
              <div>
                <h3 class="text-base font-bold text-white flex items-center gap-2">
                  <span class="material-symbols-outlined text-cyan-400">table_chart</span>
                  Scanned Plates Log
                </h3>
                <p class="text-xs text-gray-400 mt-0.5">Click any plate photo to inspect full size</p>
              </div>
              <input type="text" id="anpr-search" placeholder="Search plate..." class="bg-surface-container-highest border border-gray-700 text-xs px-2.5 py-1.5 rounded-lg text-white placeholder-gray-500 focus:outline-none focus:border-cyan-400 w-32 sm:w-36">
            </div>

            <div class="flex-1 overflow-y-auto mt-3 pr-1">
              <table class="w-full text-left text-xs border-collapse">
                <thead>
                  <tr class="text-[10px] font-bold uppercase text-gray-400 border-b border-gray-800 bg-surface-container-lowest/50 sticky top-0 backdrop-blur z-10">
                    <th class="py-2.5 px-2">Plate Photo</th>
                    <th class="py-2.5 px-2">Number Plate</th>
                    <th class="py-2.5 px-2">Quality</th>
                    <th class="py-2.5 px-2">Vehicle</th>
                    <th class="py-2.5 px-2">Lane</th>
                  </tr>
                </thead>
                <tbody id="anpr-table-body" class="divide-y divide-gray-800/60 font-sans">
                  <tr><td colspan="5" class="py-12 text-center text-gray-500">Loading scanned plates...</td></tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;

  initANPRScanChart();

  let cachedPlates = [];

  const updateTable = (plates) => {
    cachedPlates = plates || [];
    const tbody = document.getElementById('anpr-table-body');
    if (!tbody) return;

    const searchTerm = (document.getElementById('anpr-search')?.value || '').trim().toUpperCase();
    const filtered = searchTerm ? cachedPlates.filter(p => p.plate_text && p.plate_text.toUpperCase().includes(searchTerm)) : cachedPlates;

    if (filtered.length === 0) {
      tbody.innerHTML = `<tr><td colspan="5" class="py-8 text-center text-gray-500">No plates match search query</td></tr>`;
      return;
    }

    tbody.innerHTML = filtered.map(p => {
      const confNum = parseFloat(p.confidence) || 0.0;
      const confPct = Math.round(confNum * 100);
      const isConfirmed = confNum >= 0.40;
      const cropFilename = `ID${p.track_id}_${p.plate_text}.jpg`;
      const cropUrl = getImageUrl(`/crops/anpr/${cropFilename}`);
      const friendlyZone = p.zone === 'right_boost' ? 'Right Lane' : (p.zone || 'Main Lane');

      return `
        <tr class="hover:bg-surface-container-high/50 transition">
          <td class="py-2 px-2">
            <img src="${cropUrl}" alt="${p.plate_text}" class="evidence-thumb cursor-pointer" 
                 onclick="openImageModal('${cropUrl}', 'Plate Photo: ${p.plate_text} (Vehicle #${p.track_id})')"
                 onerror="this.style.opacity='0.3';">
          </td>
          <td class="py-2 px-2">
            <div class="plate-badge confirmed">
              <span class="material-symbols-outlined text-xs">pin</span>
              <span>${p.plate_text || 'UNKNOWN'}</span>
            </div>
            <div class="text-[10px] text-gray-400 font-mono mt-0.5">${formatTimestamp(p.timestamp)}</div>
          </td>
          <td class="py-2 px-2">
            <div class="flex items-center gap-2">
              <div class="conf-bar-track">
                <div class="conf-bar-fill ${isConfirmed ? 'bg-green-400' : 'bg-orange-400'}" style="width: ${confPct}%;"></div>
              </div>
              <span class="font-mono text-[11px] ${isConfirmed ? 'text-green-400 font-bold' : 'text-orange-400'}">${confPct}%</span>
            </div>
          </td>
          <td class="py-2 px-2">
            <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-blue-500/10 text-primary border border-primary/20">Car #${p.track_id}</span>
          </td>
          <td class="py-2 px-2">
            <span class="px-2 py-0.5 rounded text-[10px] font-semibold ${friendlyZone === 'Right Lane' ? 'bg-yellow-500/10 text-yellow-400 border border-yellow-500/20' : 'bg-gray-800 text-gray-300'}">
              ${friendlyZone}
            </span>
          </td>
        </tr>
      `;
    }).join('');
  };

  document.getElementById('anpr-search')?.addEventListener('input', () => updateTable(cachedPlates));

  // High-speed live frame sync (400ms) with base ANPR pipeline
  const syncLivePlates = async () => {
    try {
      const data = await apiFetch('/api/live_sync/anpr');
      if (data && data.records && data.records.length > 0) {
        updateTable(data.records);
        const count = data.count || data.records.length;
        const totalEl = document.getElementById('anpr-kpi-total');
        const confEl = document.getElementById('anpr-kpi-confirmed');
        if (totalEl) totalEl.textContent = count;
        if (confEl) confEl.textContent = count;
      } else {
        // Fallback to static plate logs if stream just started
        const staticPlates = await apiFetch('/api/anpr/plates');
        if (staticPlates && staticPlates.length > 0) {
          updateTable(staticPlates);
          const count = staticPlates.length;
          const totalEl = document.getElementById('anpr-kpi-total');
          const confEl = document.getElementById('anpr-kpi-confirmed');
          if (totalEl) totalEl.textContent = count;
          if (confEl) confEl.textContent = count;
        }
      }
    } catch (e) {
      console.warn('Live sync error:', e);
    }
  };

  syncLivePlates();
  registerPolling(setInterval(syncLivePlates, 400));
};

function initANPRScanChart() {
  if (typeof Chart === 'undefined') return;
  const canvas = document.getElementById('anpr-scans-chart');
  if (!canvas) return;

  if (_anprActivityChart) _anprActivityChart.destroy();
  const ctx = canvas.getContext('2d');
  _anprActivityChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: ['1m ago', '2m ago', '3m ago', '4m ago', '5m ago', 'Now'],
      datasets: [{
        label: 'Scans/min',
        data: [14, 22, 19, 28, 25, 29],
        backgroundColor: '#00bcd4',
        borderRadius: 4
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false }, ticks: { color: '#8c909f', font: { size: 9 } } },
        y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#8c909f', font: { size: 9 } } }
      }
    }
  });
}
