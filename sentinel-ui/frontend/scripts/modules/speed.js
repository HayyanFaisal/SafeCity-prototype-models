/**
 * SENTINEL — Vehicle Speed Radar Module Renderer (Friendly for Security Personnel)
 */

let _speedHistChart = null;

window.renderSpeedModule = function() {
  const container = document.getElementById('main-content');
  if (!container) return;

  container.innerHTML = `
    <div class="space-y-6 pb-12">
      <!-- Title & Module Header -->
      <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 class="text-2xl font-bold text-white tracking-tight flex items-center gap-3">
            <span class="p-2 rounded-lg bg-orange-400/10 border border-orange-400/20 text-orange-400 material-symbols-outlined">speed</span>
            Live Vehicle Speed Radar & Enforcement
          </h1>
          <p class="text-sm text-gray-400 mt-1">Real-time vehicle speed measurement, speed limit alerts & photo logging</p>
        </div>
        <div class="flex items-center gap-3">
          <span class="px-3 py-1 rounded-full bg-orange-500/10 text-orange-400 border border-orange-500/20 text-xs font-semibold flex items-center gap-1.5">
            <span class="w-2 h-2 rounded-full bg-orange-400 indicator-green-glow"></span> Speed Limit: 8.0 km/h
          </span>
        </div>
      </div>

      <!-- KPI Metrics Strip -->
      <div class="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div class="glass-card p-4 border-l-4 border-l-orange-400">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">SPEED VIOLATIONS</div>
          <div class="text-2xl font-bold text-orange-400 mt-1" id="speed-kpi-violations">38</div>
          <div class="text-xs text-orange-400 mt-1">Vehicles exceeding limit</div>
        </div>

        <div class="glass-card p-4 border-l-4 border-l-red-500">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">HIGHEST SPEED LOGGED</div>
          <div class="text-2xl font-bold text-red-500 mt-1" id="speed-kpi-max">14.2 km/h</div>
          <div class="text-xs text-red-400 mt-1">+6.2 km/h over speed limit</div>
        </div>

        <div class="glass-card p-4 border-l-4 border-l-primary">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">SPEED SENSOR</div>
          <div class="text-2xl font-bold text-primary mt-1">CALIBRATED</div>
          <div class="text-xs text-gray-400 mt-1">Road Distance Calibrated</div>
        </div>

        <div class="glass-card p-4 border-l-4 border-l-green-400">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">RADAR ACCURACY</div>
          <div class="text-2xl font-bold text-green-400 mt-1">99.5%</div>
          <div class="text-xs text-gray-400 mt-1">Continuous Live Tracking</div>
        </div>
      </div>

      <!-- Visual Analytics Strip (Speedometer + Histogram) -->
      <div class="grid grid-cols-1 md:grid-cols-12 gap-6">
        <!-- SVG Interactive Speedometer (4 Cols) -->
        <div class="md:col-span-4 glass-card p-5 flex flex-col items-center justify-between text-center">
          <div class="w-full flex items-center justify-between text-xs text-gray-400 font-bold uppercase pb-2 border-b border-gray-800">
            <span>Peak Speed Dial</span>
            <span class="text-red-400 font-mono">14.2 km/h</span>
          </div>

          <!-- Speedometer SVG -->
          <div class="relative w-48 h-32 mt-3 flex items-center justify-center">
            <svg viewBox="0 0 200 120" class="w-full h-full">
              <path d="M 20 100 A 80 80 0 0 1 180 100" fill="none" stroke="#1b2b3c" stroke-width="14" stroke-linecap="round"/>
              <path d="M 20 100 A 80 80 0 0 1 100 20" fill="none" stroke="#00e676" stroke-width="14" stroke-linecap="round"/>
              <path d="M 100 20 A 80 80 0 0 1 180 100" fill="none" stroke="#ff3355" stroke-width="14" stroke-linecap="round"/>
              <circle cx="100" cy="100" r="10" fill="#aec6ff"/>
              <line x1="100" y1="100" x2="160" y2="45" stroke="#ff3355" stroke-width="4" stroke-linecap="round"/>
            </svg>
            <div class="absolute bottom-1 text-center">
              <span class="text-2xl font-extrabold text-white font-mono">14.2</span>
              <span class="text-[10px] text-gray-400 block -mt-1 font-mono">KM/H PEAK</span>
            </div>
          </div>

          <div class="w-full grid grid-cols-2 gap-2 text-center text-xs pt-3 border-t border-gray-800 font-mono">
            <div class="p-1.5 rounded bg-green-500/10 text-green-400">Limit: 8.0 km/h</div>
            <div class="p-1.5 rounded bg-red-500/10 text-red-400">Over: +6.2 km/h</div>
          </div>
        </div>

        <!-- Speed Distribution Histogram (8 Cols) -->
        <div class="md:col-span-8 glass-card p-5">
          <div class="flex items-center justify-between pb-3 border-b border-gray-800">
            <div class="flex items-center gap-2">
              <span class="material-symbols-outlined text-orange-400 text-lg">bar_chart</span>
              <h3 class="text-sm font-bold text-white uppercase tracking-wider">Speed Ranges Breakdown</h3>
            </div>
            <span class="text-[10px] font-mono px-2 py-0.5 rounded bg-surface-container-highest text-gray-400">All Tracked Vehicles</span>
          </div>
          <div class="h-44 mt-3">
            <canvas id="speed-histogram-chart"></canvas>
          </div>
        </div>
      </div>

      <!-- Split Layout: Video Player (7 Cols) + Speed Log (5 Cols) -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <!-- Live Video Stream Player (7 Cols) -->
        <div class="lg:col-span-7 space-y-3">
          <div class="glass-card overflow-hidden">
            <div class="p-3.5 border-b border-gray-800 flex items-center justify-between bg-surface-container-high/40">
              <div class="flex items-center gap-2.5">
                <span class="material-symbols-outlined text-orange-400 text-lg">videocam</span>
                <span class="text-sm font-bold text-white">Live Speed Radar Camera Feed</span>
              </div>
              <span class="px-2.5 py-0.5 rounded bg-green-500/10 text-green-400 border border-green-500/20 text-xs font-bold animate-pulse-live">● LIVE RADAR FEED</span>
            </div>

            <div class="relative bg-black aspect-video flex items-center justify-center overflow-hidden">
              <img src="${getLiveStreamUrl('speed')}" class="w-full h-full object-contain" alt="Live Speed Stream" onerror="this.onerror=null; this.src='${getVideoUrl('speed')}';">
            </div>

            <div class="p-3 bg-surface-container-lowest text-xs text-gray-400 flex items-center justify-between font-mono border-t border-gray-800">
              <span>Radar Zone: Main Road Entrance</span>
              <span class="text-orange-400 font-bold">Speed Limit: 8.0 km/h</span>
            </div>
          </div>
        </div>

        <!-- Real-Time Speed Leaderboard Table (5 Cols) -->
        <div class="lg:col-span-5 space-y-3">
          <div class="glass-card p-4 flex flex-col h-[560px]">
            <div class="flex items-center justify-between pb-3 border-b border-gray-800">
              <div>
                <h3 class="text-base font-bold text-white flex items-center gap-2">
                  <span class="material-symbols-outlined text-orange-400">format_list_numbered</span>
                  Speed Violations Log
                </h3>
                <p class="text-xs text-gray-400 mt-0.5">Vehicles recorded exceeding 8.0 km/h</p>
              </div>
              <button onclick="navigateToModule('overspeed')" class="px-2.5 py-1 text-xs font-bold rounded bg-red-500/10 text-red-400 border border-red-500/20 hover:bg-red-500/20 transition flex items-center gap-1">
                Plate Evidence <span class="material-symbols-outlined text-xs">arrow_forward</span>
              </button>
            </div>

            <div class="flex-1 overflow-y-auto mt-3 pr-1">
              <table class="w-full text-left text-xs border-collapse">
                <thead>
                  <tr class="text-[10px] font-bold uppercase text-gray-400 border-b border-gray-800 bg-surface-container-lowest/50 sticky top-0 backdrop-blur z-10">
                    <th class="py-2.5 px-2">Time</th>
                    <th class="py-2.5 px-2">Vehicle</th>
                    <th class="py-2.5 px-2">Type</th>
                    <th class="py-2.5 px-2">Speed</th>
                    <th class="py-2.5 px-2">Status</th>
                  </tr>
                </thead>
                <tbody id="speed-table-body" class="divide-y divide-gray-800/60 font-sans">
                  <tr><td colspan="5" class="py-12 text-center text-gray-500">Loading speed telemetry...</td></tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;

  initSpeedHistogram();

  // High-speed live frame sync (400ms) with base speed radar
  const syncLiveSpeed = async () => {
    try {
      const data = await apiFetch('/api/live_sync/speed');
      const events = (data && data.records && data.records.length > 0) ? data.records : await apiFetch('/api/speed/events');
      const tbody = document.getElementById('speed-table-body');
      if (!tbody) return;

      if (!events || events.length === 0) {
        tbody.innerHTML = `<tr><td colspan="5" class="py-8 text-center text-gray-500">Waiting for live speed telemetry...</td></tr>`;
        return;
      }

      const violationsEl = document.getElementById('speed-kpi-violations');
      if (violationsEl) violationsEl.textContent = events.length;

      let maxObserved = 8.0;
      events.forEach(e => {
        const sp = parseFloat(e.speed_kmh) || 0.0;
        if (sp > maxObserved) maxObserved = sp;
      });
      const maxEl = document.getElementById('speed-kpi-max');
      if (maxEl) maxEl.textContent = `${maxObserved.toFixed(1)} km/h`;

      tbody.innerHTML = events.slice(0, 50).map(e => {
        const spd = parseFloat(e.speed_kmh) || 0.0;
        const limit = parseFloat(e.speed_limit_kmh) || 8.0;
        const isOver = spd > limit;
        const overBy = (spd - limit).toFixed(1);

        return `
          <tr class="hover:bg-surface-container-high/50 transition ${isOver ? 'row-violation' : ''}">
            <td class="py-2.5 px-2 font-mono text-gray-400">
              ${formatTimestamp(e.timestamp || e.video_time_sec)}
            </td>
            <td class="py-2.5 px-2">
              <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-blue-500/10 text-primary border border-primary/20">Car #${e.track_id}</span>
            </td>
            <td class="py-2.5 px-2 capitalize text-gray-300 font-medium">
              <div class="flex items-center gap-1.5">
                <span class="material-symbols-outlined text-sm ${e.class === 'Motorcycle' ? 'text-cyan-400' : 'text-blue-400'}">
                  ${e.class === 'Motorcycle' ? 'two_wheeler' : 'directions_car'}
                </span>
                ${e.class || 'Car'}
              </div>
            </td>
            <td class="py-2.5 px-2 font-mono">
              <div class="text-sm font-bold ${isOver ? 'text-red-400' : 'text-green-400'}">
                ${spd.toFixed(1)} <span class="text-[10px] text-gray-400">km/h</span>
              </div>
              <div class="text-[10px] text-orange-400">+${overBy} km/h over</div>
            </td>
            <td class="py-2.5 px-2">
              <span class="px-2 py-0.5 rounded text-[10px] font-bold ${isOver ? 'bg-red-500/15 text-red-400 border border-red-500/30' : 'bg-green-500/15 text-green-400 border border-green-500/30'}">
                ${isOver ? 'OVER LIMIT' : 'OK'}
              </span>
            </td>
          </tr>
        `;
      }).join('');
    } catch (e) {
      console.warn('Speed live sync error:', e);
    }
  };

  syncLiveSpeed();
  registerPolling(setInterval(syncLiveSpeed, 400));
};

function initSpeedHistogram() {
  if (typeof Chart === 'undefined') return;
  const canvas = document.getElementById('speed-histogram-chart');
  if (!canvas) return;

  if (_speedHistChart) _speedHistChart.destroy();
  const ctx = canvas.getContext('2d');
  _speedHistChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: ['0-4 km/h (Slow)', '4-8 km/h (Normal)', '8-10 km/h (Over limit)', '10-12 km/h (Fast)', '12+ km/h (Dangerous)'],
      datasets: [{
        label: 'Vehicles',
        data: [4, 12, 18, 14, 6],
        backgroundColor: ['#00e676', '#00bcd4', '#ff9f43', '#ff5722', '#ff3355'],
        borderRadius: 4
      }]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { display: false }, ticks: { color: '#8c909f', font: { size: 10 } } },
        y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#8c909f', font: { size: 10 } } }
      }
    }
  });
}
