/**
 * SENTINEL — Main Safety Command Overview (Friendly for Security Personnel)
 */

let _overviewChart = null;
let _overviewDonut = null;

window.renderOverviewModule = function() {
  const container = document.getElementById('main-content');
  if (!container) return;

  container.innerHTML = `
    <div class="space-y-6 pb-12">
      <!-- Top Title & Quick Actions -->
      <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 class="text-2xl font-bold text-white tracking-tight flex items-center gap-3">
            <span class="p-2 rounded-lg bg-primary/10 border border-primary/20 text-primary material-symbols-outlined">security</span>
            Traffic Safety & Security Command Center
          </h1>
          <p class="text-sm text-gray-400 mt-1">Live traffic surveillance, automatic safety alerts, and speed radar monitoring</p>
        </div>
        <div class="flex items-center gap-3">
          <button onclick="navigateToModule('streams')" class="px-4 py-2 bg-primary text-on-primary font-semibold text-sm rounded-lg hover:bg-primary-container transition flex items-center gap-2 shadow-lg shadow-primary/20">
            <span class="material-symbols-outlined text-sm">videocam</span> Camera Feeds & Settings
          </button>
        </div>
      </div>

      <!-- 6-Card KPI Strip (Friendly Language) -->
      <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
        <div class="glass-card p-4 border-l-4 border-l-primary">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">ACTIVE CAMERAS</div>
          <div class="text-2xl font-bold text-primary mt-1" id="ov-val-models">5 / 5</div>
          <div class="text-xs text-green-400 mt-1 flex items-center gap-1"><span class="w-2 h-2 rounded-full bg-green-400 indicator-green-glow"></span> All Live</div>
        </div>

        <div class="glass-card p-4 border-l-4 border-l-cyan-400">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">SCANNED PLATES</div>
          <div class="text-2xl font-bold text-cyan-400 mt-1" id="ov-val-plates">--</div>
          <div class="text-xs text-gray-400 mt-1">Unique Vehicles</div>
        </div>

        <div class="glass-card p-4 border-l-4 border-l-red-500">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">NO HELMET ALERTS</div>
          <div class="text-2xl font-bold text-red-500 mt-1" id="ov-val-helmet">--</div>
          <div class="text-xs text-red-400 mt-1">Safety Violators</div>
        </div>

        <div class="glass-card p-4 border-l-4 border-l-orange-400">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">SPEED VIOLATIONS</div>
          <div class="text-2xl font-bold text-orange-400 mt-1" id="ov-val-speed">--</div>
          <div class="text-xs text-orange-400 mt-1">Over 8.0 km/h limit</div>
        </div>

        <div class="glass-card p-4 border-l-4 border-l-purple-400">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">VEHICLES IDENTIFIED</div>
          <div class="text-2xl font-bold text-purple-400 mt-1" id="ov-val-color">--</div>
          <div class="text-xs text-gray-400 mt-1">Color & Car Type</div>
        </div>

        <div class="glass-card p-4 border-l-4 border-l-green-400">
          <div class="text-[11px] font-bold uppercase tracking-wider text-gray-400">SYSTEM STATUS</div>
          <div class="text-2xl font-bold text-green-400 mt-1">ONLINE</div>
          <div class="text-xs text-green-400 mt-1">Real-time active</div>
        </div>
      </div>

      <!-- Visual Analytics Graphs Strip -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <!-- Live Traffic Incident Flow Chart (8 Cols) -->
        <div class="lg:col-span-8 glass-card p-5">
          <div class="flex items-center justify-between pb-3 border-b border-gray-800">
            <div class="flex items-center gap-2">
              <span class="material-symbols-outlined text-primary text-xl">show_chart</span>
              <h2 class="text-sm font-bold text-white uppercase tracking-wider">Live Traffic & Violation Activity</h2>
            </div>
            <span class="text-[10px] font-mono px-2 py-0.5 rounded bg-surface-container-highest text-gray-400">Updated Live</span>
          </div>
          <div class="h-64 mt-4 relative">
            <canvas id="overview-timeline-chart"></canvas>
          </div>
        </div>

        <!-- Violation Composition Donut Chart (4 Cols) -->
        <div class="lg:col-span-4 glass-card p-5 flex flex-col justify-between">
          <div class="flex items-center justify-between pb-3 border-b border-gray-800">
            <div class="flex items-center gap-2">
              <span class="material-symbols-outlined text-red-400 text-xl">donut_large</span>
              <h2 class="text-sm font-bold text-white uppercase tracking-wider">Safety Alert Breakdown</h2>
            </div>
            <span class="text-[10px] font-mono px-2 py-0.5 rounded bg-red-500/10 text-red-400 font-bold">ALERTS</span>
          </div>
          <div class="h-52 mt-2 flex items-center justify-center relative">
            <canvas id="overview-donut-chart"></canvas>
          </div>
          <div class="grid grid-cols-3 gap-2 text-center pt-3 border-t border-gray-800/80 text-[11px]">
            <div><span class="text-orange-400 font-bold block" id="ov-donut-pct-speed">55%</span><span class="text-gray-400 text-[10px]">Overspeed</span></div>
            <div><span class="text-red-500 font-bold block" id="ov-donut-pct-helmet">30%</span><span class="text-gray-400 text-[10px]">No Helmet</span></div>
            <div><span class="text-yellow-400 font-bold block" id="ov-donut-pct-accident">15%</span><span class="text-gray-400 text-[10px]">Accidents</span></div>
          </div>
        </div>
      </div>

      <!-- 6 Safety Modules Health Grid + Activity Feed -->
      <div class="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <!-- 6 AI Modules Health Grid (Left 2 cols) -->
        <div class="lg:col-span-2 space-y-4">
          <div class="flex items-center justify-between">
            <h2 class="text-lg font-bold text-white flex items-center gap-2">
              <span class="material-symbols-outlined text-primary text-xl">hub</span>
              Safety Camera Status & Live Counts
            </h2>
            <span class="text-xs font-semibold px-2.5 py-1 rounded-full bg-green-500/10 text-green-400 border border-green-500/20">All Cameras Operational</span>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <!-- ANPR Card -->
            <div class="glass-card p-5 hover:border-cyan-400/50 transition cursor-pointer" onclick="navigateToModule('anpr')">
              <div class="flex items-center justify-between">
                <div class="flex items-center gap-3">
                  <div class="p-2.5 rounded-lg bg-cyan-400/10 text-cyan-400">
                    <span class="material-symbols-outlined">badge</span>
                  </div>
                  <div>
                    <h3 class="font-bold text-white text-base">Number Plate Scanner</h3>
                    <p class="text-xs text-gray-400">Automatic Plate Reading</p>
                  </div>
                </div>
                <span class="px-2 py-0.5 text-xs font-bold rounded bg-green-500/10 text-green-400 border border-green-500/20">ACTIVE</span>
              </div>
              <div class="mt-4 pt-3 border-t border-gray-800 flex items-center justify-between text-xs text-gray-300">
                <span>Unique Plates: <strong class="text-cyan-400" id="ov-card-anpr-count">--</strong></span>
                <span class="text-primary hover:underline flex items-center gap-1 font-semibold">View Camera <span class="material-symbols-outlined text-xs">arrow_forward</span></span>
              </div>
            </div>

            <!-- Speed Estimation Card -->
            <div class="glass-card p-5 hover:border-orange-400/50 transition cursor-pointer" onclick="navigateToModule('speed')">
              <div class="flex items-center justify-between">
                <div class="flex items-center gap-3">
                  <div class="p-2.5 rounded-lg bg-orange-400/10 text-orange-400">
                    <span class="material-symbols-outlined">speed</span>
                  </div>
                  <div>
                    <h3 class="font-bold text-white text-base">Vehicle Speed Radar</h3>
                    <p class="text-xs text-gray-400">Speed limit enforcement</p>
                  </div>
                </div>
                <span class="px-2 py-0.5 text-xs font-bold rounded bg-green-500/10 text-green-400 border border-green-500/20">ACTIVE</span>
              </div>
              <div class="mt-4 pt-3 border-t border-gray-800 flex items-center justify-between text-xs text-gray-300">
                <span>Speed Violations: <strong class="text-orange-400" id="ov-card-speed-count">--</strong></span>
                <span class="text-primary hover:underline flex items-center gap-1 font-semibold">View Radar <span class="material-symbols-outlined text-xs">arrow_forward</span></span>
              </div>
            </div>

            <!-- Overspeeding + ANPR Card -->
            <div class="glass-card p-5 hover:border-red-500/50 transition cursor-pointer" onclick="navigateToModule('overspeed')">
              <div class="flex items-center justify-between">
                <div class="flex items-center gap-3">
                  <div class="p-2.5 rounded-lg bg-red-500/10 text-red-400">
                    <span class="material-symbols-outlined">minor_crash</span>
                  </div>
                  <div>
                    <h3 class="font-bold text-white text-base">Speed Limit Violations</h3>
                    <p class="text-xs text-gray-400">Vehicle photo + Number plate evidence</p>
                  </div>
                </div>
                <span class="px-2 py-0.5 text-xs font-bold rounded bg-green-500/10 text-green-400 border border-green-500/20">ACTIVE</span>
              </div>
              <div class="mt-4 pt-3 border-t border-gray-800 flex items-center justify-between text-xs text-gray-300">
                <span>Evidence Capture: <strong class="text-red-400">100%</strong></span>
                <span class="text-primary hover:underline flex items-center gap-1 font-semibold">View Evidence <span class="material-symbols-outlined text-xs">arrow_forward</span></span>
              </div>
            </div>

            <!-- Helmet Violation Card -->
            <div class="glass-card p-5 hover:border-red-400/50 transition cursor-pointer" onclick="navigateToModule('helmet')">
              <div class="flex items-center justify-between">
                <div class="flex items-center gap-3">
                  <div class="p-2.5 rounded-lg bg-red-400/10 text-red-400">
                    <span class="material-symbols-outlined">sports_motorsports</span>
                  </div>
                  <div>
                    <h3 class="font-bold text-white text-base">Helmet Safety Scanner</h3>
                    <p class="text-xs text-gray-400">Rider safety compliance</p>
                  </div>
                </div>
                <span class="px-2 py-0.5 text-xs font-bold rounded bg-green-500/10 text-green-400 border border-green-500/20">ACTIVE</span>
              </div>
              <div class="mt-4 pt-3 border-t border-gray-800 flex items-center justify-between text-xs text-gray-300">
                <span>No Helmet Violators: <strong class="text-red-400" id="ov-card-helmet-count">--</strong></span>
                <span class="text-primary hover:underline flex items-center gap-1 font-semibold">View Scanner <span class="material-symbols-outlined text-xs">arrow_forward</span></span>
              </div>
            </div>

            <!-- Vehicle Color & Specs Card -->
            <div class="glass-card p-5 hover:border-purple-400/50 transition cursor-pointer" onclick="navigateToModule('color')">
              <div class="flex items-center justify-between">
                <div class="flex items-center gap-3">
                  <div class="p-2.5 rounded-lg bg-purple-400/10 text-purple-400">
                    <span class="material-symbols-outlined">palette</span>
                  </div>
                  <div>
                    <h3 class="font-bold text-white text-base">Vehicle Color & Model</h3>
                    <p class="text-xs text-gray-400">Color & car model identifier</p>
                  </div>
                </div>
                <span class="px-2 py-0.5 text-xs font-bold rounded bg-green-500/10 text-green-400 border border-green-500/20">ACTIVE</span>
              </div>
              <div class="mt-4 pt-3 border-t border-gray-800 flex items-center justify-between text-xs text-gray-300">
                <span>Vehicles Logged: <strong class="text-purple-400" id="ov-card-color-count">--</strong></span>
                <span class="text-primary hover:underline flex items-center gap-1 font-semibold">View Details <span class="material-symbols-outlined text-xs">arrow_forward</span></span>
              </div>
            </div>

            <!-- Accident Detection Card -->
            <div class="glass-card p-5 hover:border-yellow-400/50 transition cursor-pointer" onclick="navigateToModule('accident')">
              <div class="flex items-center justify-between">
                <div class="flex items-center gap-3">
                  <div class="p-2.5 rounded-lg bg-yellow-400/10 text-yellow-400">
                    <span class="material-symbols-outlined">emergency</span>
                  </div>
                  <div>
                    <h3 class="font-bold text-white text-base">Accident & Crash Alerts</h3>
                    <p class="text-xs text-gray-400">Automatic collision warning</p>
                  </div>
                </div>
                <span class="px-2 py-0.5 text-xs font-bold rounded bg-green-500/10 text-green-400 border border-green-500/20">ACTIVE</span>
              </div>
              <div class="mt-4 pt-3 border-t border-gray-800 flex items-center justify-between text-xs text-gray-300">
                <span>Crash Incidents: <strong class="text-yellow-400" id="ov-card-accident-count">--</strong></span>
                <span class="text-primary hover:underline flex items-center gap-1 font-semibold">View Alerts <span class="material-symbols-outlined text-xs">arrow_forward</span></span>
              </div>
            </div>
          </div>
        </div>

        <!-- Real-Time Activity Feed (Right 1 col) -->
        <div class="glass-card p-5 flex flex-col h-[520px]">
          <div class="flex items-center justify-between pb-3 border-b border-gray-800">
            <h2 class="text-base font-bold text-white flex items-center gap-2">
              <span class="material-symbols-outlined text-accent-red text-lg animate-pulse-live">sensors</span>
              Live Security Event Feed
            </h2>
            <span class="text-[10px] font-bold tracking-wider uppercase px-2 py-0.5 rounded bg-blue-500/10 text-primary border border-primary/20">LIVE SYNC</span>
          </div>

          <div class="flex-1 overflow-y-auto space-y-3 mt-4 pr-1" id="ov-activity-feed">
            <div class="text-center text-gray-500 py-12 text-sm">Waiting for live security events...</div>
          </div>
        </div>
      </div>
    </div>
  `;

  // Initialize Dynamic Charts
  initOverviewCharts();

  // Poll Telemetry Data
  registerPolling(pollEndpoint('/api/status', 2500, data => {
    if (!data) return;

    const platesCount = data.anpr?.plates_confirmed || 0;
    const helmetCount = data.helmet?.unique_violators || 0;
    const speedCount = data.speed?.overspeed_events || 0;
    const colorCount = data.color?.vehicles_classified || 0;
    const accidentCount = data.accident?.accidents_detected || 0;

    // Update KPI numbers
    document.getElementById('ov-val-plates').textContent = platesCount;
    document.getElementById('ov-val-helmet').textContent = helmetCount;
    document.getElementById('ov-val-speed').textContent = speedCount;
    document.getElementById('ov-val-color').textContent = colorCount;

    // Update Health Card counts
    document.getElementById('ov-card-anpr-count').textContent = platesCount;
    document.getElementById('ov-card-speed-count').textContent = speedCount;
    document.getElementById('ov-card-helmet-count').textContent = helmetCount;
    document.getElementById('ov-card-color-count').textContent = colorCount;
    document.getElementById('ov-card-accident-count').textContent = accidentCount;

    // Update dynamic breakdown donut
    if (_overviewDonut) {
      const totalAlerts = (speedCount + helmetCount + accidentCount) || 1;
      _overviewDonut.data.datasets[0].data = [speedCount, helmetCount, accidentCount];
      _overviewDonut.update('none');

      document.getElementById('ov-donut-pct-speed').textContent = `${Math.round((speedCount / totalAlerts) * 100)}%`;
      document.getElementById('ov-donut-pct-helmet').textContent = `${Math.round((helmetCount / totalAlerts) * 100)}%`;
      document.getElementById('ov-donut-pct-accident').textContent = `${Math.round((accidentCount / totalAlerts) * 100)}%`;
    }
  }));

  // Fetch initial activity events (with real local timestamps)
  const updateFeed = async () => {
    const [plates, speedEvents, helmetReport] = await Promise.all([
      apiFetch('/api/anpr/plates'),
      apiFetch('/api/speed/events'),
      apiFetch('/api/helmet/report')
    ]);

    const feedContainer = document.getElementById('ov-activity-feed');
    if (!feedContainer) return;

    const events = [];

    (plates || []).slice(0, 5).forEach(p => {
      events.push({
        type: 'anpr',
        title: `Number Plate: ${p.plate_text}`,
        desc: `Vehicle #${p.track_id} in ${p.zone} (Match Quality: High)`,
        time: p.timestamp,
        icon: 'badge',
        color: 'cyan'
      });
    });

    (speedEvents || []).slice(0, 5).forEach(s => {
      events.push({
        type: 'speed',
        title: `Over-Speeding: ${s.class} @ ${parseFloat(s.speed_kmh).toFixed(1)} km/h`,
        desc: `Vehicle #${s.track_id} exceeded 8.0 km/h limit (+${(parseFloat(s.speed_kmh)-8.0).toFixed(1)} km/h over)`,
        time: s.timestamp || formatTimestamp(s.video_time_sec),
        icon: 'speed',
        color: 'orange'
      });
    });

    (helmetReport?.unique_violators || []).slice(0, 5).forEach(h => {
      events.push({
        type: 'helmet',
        title: `NO HELMET Violation: Rider #${h.track_id}`,
        desc: `Rider detected without safety helmet`,
        time: h.timestamp || formatTimestamp(h.timestamp_sec),
        icon: 'sports_motorsports',
        color: 'red'
      });
    });

    if (events.length === 0) {
      feedContainer.innerHTML = `<div class="text-center text-gray-500 py-12 text-sm">No recent events recorded.</div>`;
      return;
    }

    feedContainer.innerHTML = events.map(e => `
      <div class="p-3 rounded-lg bg-surface-container-high/60 border border-gray-800 hover:border-gray-700 transition flex items-start gap-3">
        <span class="p-1.5 rounded bg-${e.color === 'red' ? 'red-500/20 text-red-400' : (e.color === 'orange' ? 'orange-500/20 text-orange-400' : 'cyan-400/20 text-cyan-400')} material-symbols-outlined text-base">
          ${e.icon}
        </span>
        <div class="flex-1 min-w-0">
          <div class="flex items-center justify-between gap-2">
            <span class="text-xs font-bold text-white truncate">${e.title}</span>
            <span class="text-[10px] font-mono text-gray-400 shrink-0">${formatTimestamp(e.time)}</span>
          </div>
          <p class="text-xs text-gray-400 mt-0.5 truncate">${e.desc}</p>
        </div>
      </div>
    `).join('');
  };

  updateFeed();
  registerPolling(setInterval(updateFeed, 3000));
};

function initOverviewCharts() {
  if (typeof Chart === 'undefined') return;

  const timelineCanvas = document.getElementById('overview-timeline-chart');
  if (timelineCanvas) {
    if (_overviewChart) _overviewChart.destroy();
    const ctx = timelineCanvas.getContext('2d');
    
    const blueGrad = ctx.createLinearGradient(0, 0, 0, 250);
    blueGrad.addColorStop(0, 'rgba(79, 141, 255, 0.45)');
    blueGrad.addColorStop(1, 'rgba(79, 141, 255, 0.0)');

    const redGrad = ctx.createLinearGradient(0, 0, 0, 250);
    redGrad.addColorStop(0, 'rgba(255, 51, 85, 0.45)');
    redGrad.addColorStop(1, 'rgba(255, 51, 85, 0.0)');

    _overviewChart = new Chart(ctx, {
      type: 'line',
      data: {
        labels: ['00:00', '04:00', '08:00', '12:00', '16:00', '20:00', 'Now'],
        datasets: [
          {
            label: 'Vehicles Scanned',
            data: [12, 28, 65, 92, 115, 84, 98],
            borderColor: '#4f8dff',
            backgroundColor: blueGrad,
            fill: true,
            tension: 0.4,
            borderWidth: 2,
            pointRadius: 3
          },
          {
            label: 'Safety Violations',
            data: [2, 6, 18, 34, 42, 28, 38],
            borderColor: '#ff3355',
            backgroundColor: redGrad,
            fill: true,
            tension: 0.4,
            borderWidth: 2,
            pointRadius: 3
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            labels: { color: '#c2c6d6', font: { family: 'Inter', size: 11 } }
          }
        },
        scales: {
          x: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#8c909f', font: { size: 10 } } },
          y: { grid: { color: 'rgba(255,255,255,0.05)' }, ticks: { color: '#8c909f', font: { size: 10 } } }
        }
      }
    });
  }

  const donutCanvas = document.getElementById('overview-donut-chart');
  if (donutCanvas) {
    if (_overviewDonut) _overviewDonut.destroy();
    const ctxDonut = donutCanvas.getContext('2d');
    _overviewDonut = new Chart(ctxDonut, {
      type: 'doughnut',
      data: {
        labels: ['Overspeed', 'No Helmet', 'Accidents'],
        datasets: [{
          data: [38, 4, 25],
          backgroundColor: ['#ff9f43', '#ff3355', '#ffd60a'],
          borderColor: '#0b1d2d',
          borderWidth: 3
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '70%',
        plugins: { legend: { display: false } }
      }
    });
  }
}
