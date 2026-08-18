/**
 * SENTINEL — Stream & AI Model Source Manager Module Renderer
 */

const REPO_PRECONFIGURED_VIDEOS = [
  {
    title: 'Main Gate — Plate & Vehicle Stream',
    filepath: 'NumPlate/anpr_project/video.mp4',
    size: '146.9 MB',
    resolution: '1920x1080 @ 25 FPS',
    modules: ['Plates', 'Color'],
    description: 'Multi-lane traffic feed with diverse vehicle types and clear number plates'
  },
  {
    title: 'Intersection — Motorcycle Safety Feed',
    filepath: 'helmet_violation/video(1).mp4',
    size: '108.5 MB',
    resolution: '1920x1080 @ 25 FPS',
    modules: ['Helmets'],
    description: 'Urban intersection camera with motorcycle traffic and safety compliance'
  },
  {
    title: 'Highway Segment — Speed Radar Stream',
    filepath: 'speed_estimation/video(1).mp4',
    size: '108.5 MB',
    resolution: '1920x1080 @ 25 FPS',
    modules: ['Speed', 'Violations'],
    description: 'Calibrated road segment for measuring vehicle speeds and overspeeding'
  },
  {
    title: 'Junction — Collision Radar Stream',
    filepath: 'accident_detection_model.pt/accident_input.mp4',
    size: '10.2 MB',
    resolution: '1280x720 @ 30 FPS',
    modules: ['Accidents'],
    description: 'Vehicle impact and collision monitoring feed'
  }
];

window.renderStreamsModule = function() {
  const container = document.getElementById('main-content');
  if (!container) return;

  container.innerHTML = `
    <div class="space-y-6 pb-12">
      <!-- Title & Module Header -->
      <div class="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 class="text-2xl font-bold text-white tracking-tight flex items-center gap-3">
            <span class="p-2 rounded-lg bg-primary/10 border border-primary/20 text-primary material-symbols-outlined">tune</span>
            Camera Feeds & Video Sources
          </h1>
          <p class="text-sm text-gray-400 mt-1">Select active camera feeds, upload video recordings, and monitor camera status</p>
        </div>
        <div class="flex items-center gap-3">
          <span class="px-3 py-1 rounded-full bg-green-500/10 text-green-400 border border-green-500/20 text-xs font-semibold flex items-center gap-1.5">
            <span class="w-2 h-2 rounded-full bg-green-400 indicator-green-glow"></span> Cameras Ready
          </span>
        </div>
      </div>

      <!-- Main 2-Column Configuration Grid -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <!-- Left: Quick Launch & Upload Source (7 Cols) -->
        <div class="lg:col-span-7 space-y-6">
          <!-- Quick Launch Pre-Configured Videos -->
          <div class="glass-card p-5">
            <div class="flex items-center justify-between pb-3 border-b border-gray-800">
              <div>
                <h3 class="text-base font-bold text-white flex items-center gap-2">
                  <span class="material-symbols-outlined text-primary">video_library</span>
                  Available Camera Video Feeds
                </h3>
                <p class="text-xs text-gray-400 mt-0.5">Standard camera recordings from monitored sectors</p>
              </div>
            </div>

            <div class="grid grid-cols-1 sm:grid-cols-2 gap-3.5 mt-4">
              ${REPO_PRECONFIGURED_VIDEOS.map((v, i) => `
                <div class="p-4 rounded-xl bg-surface-container-high/60 border border-gray-800 hover:border-primary/40 transition flex flex-col justify-between">
                  <div>
                    <div class="flex items-center justify-between gap-2">
                      <span class="text-xs font-bold text-white truncate">${v.title}</span>
                      <span class="text-[10px] font-mono px-1.5 py-0.5 rounded bg-gray-800 text-gray-300">${v.size}</span>
                    </div>
                    <div class="text-[11px] text-gray-400 font-mono mt-1 truncate">${v.filepath}</div>
                    <p class="text-xs text-gray-400 mt-2 line-clamp-2">${v.description}</p>
                  </div>
                  <div class="mt-4 pt-3 border-t border-gray-800/80 flex items-center justify-between">
                    <div class="flex items-center gap-1">
                      ${v.modules.map(m => `<span class="px-1.5 py-0.5 rounded text-[10px] font-bold uppercase bg-blue-500/10 text-primary border border-primary/20">${m}</span>`).join('')}
                    </div>
                    <button onclick="quickLaunchStream(${i})" class="px-3 py-1 bg-primary text-on-primary font-bold text-xs rounded hover:bg-primary-container transition flex items-center gap-1">
                      <span class="material-symbols-outlined text-xs">play_arrow</span> View Feed
                    </button>
                  </div>
                </div>
              `).join('')}
            </div>
          </div>

          <!-- Video File Drag & Drop Upload Zone -->
          <div class="glass-card p-5">
            <div class="pb-3 border-b border-gray-800">
              <h3 class="text-base font-bold text-white flex items-center gap-2">
                <span class="material-symbols-outlined text-cyan-400">cloud_upload</span>
                Upload Custom Video Stream
              </h3>
              <p class="text-xs text-gray-400 mt-0.5">Upload .mp4, .avi, or .mov files to run live inference</p>
            </div>

            <div id="drop-zone" class="mt-4 border-2 border-dashed border-gray-700 hover:border-primary rounded-xl p-8 text-center cursor-pointer transition bg-surface-container-lowest/50">
              <span class="material-symbols-outlined text-4xl text-primary animate-bounce">upload_file</span>
              <div class="text-sm font-bold text-white mt-2">Drag and drop your video file here</div>
              <div class="text-xs text-gray-400 mt-1">or click to browse local files (Max: 2GB)</div>
              <input type="file" id="video-file-input" accept="video/mp4,video/avi,video/quicktime,video/x-matroska" class="hidden">
            </div>

            <div id="upload-progress-container" class="mt-3 hidden">
              <div class="flex items-center justify-between text-xs text-gray-300 mb-1">
                <span id="upload-filename">uploading...</span>
                <span id="upload-pct" class="font-mono text-primary font-bold">0%</span>
              </div>
              <div class="w-full bg-gray-800 h-2 rounded-full overflow-hidden">
                <div id="upload-progress-bar" class="bg-primary h-full rounded-full transition-all duration-200" style="width: 0%"></div>
              </div>
            </div>

            <!-- RTSP Stream Input -->
            <div class="mt-4 pt-4 border-t border-gray-800">
              <label class="text-xs font-bold uppercase tracking-wider text-gray-300 block mb-1.5">Live RTSP / Network Stream URL</label>
              <div class="flex gap-2">
                <input type="text" id="rtsp-url-input" placeholder="rtsp://admin:pass@192.168.1.100:554/live/ch0" class="flex-1 bg-surface-container-highest border border-gray-700 text-xs px-3 py-2 rounded-lg text-white placeholder-gray-500 focus:outline-none focus:border-primary font-mono">
                <button onclick="connectRTSPStream()" class="px-4 py-2 bg-gray-800 hover:bg-gray-700 text-white text-xs font-bold rounded-lg border border-gray-700 transition">
                  Connect RTSP
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- Right: AI Model Toggles & Process Control (5 Cols) -->
        <div class="lg:col-span-5 space-y-6">
          <div class="glass-card p-5">
            <div class="pb-3 border-b border-gray-800">
              <h3 class="text-base font-bold text-white flex items-center gap-2">
                <span class="material-symbols-outlined text-green-400">memory</span>
                AI Model Inference Selector
              </h3>
              <p class="text-xs text-gray-400 mt-0.5">Toggle and monitor active AI neural networks</p>
            </div>

            <!-- Checkbox Model List -->
            <div class="space-y-3 mt-4" id="model-toggles-list">
              <label class="flex items-center justify-between p-3 rounded-lg bg-surface-container-high/60 border border-gray-800 cursor-pointer hover:border-gray-700 transition">
                <div class="flex items-center gap-3">
                  <input type="checkbox" id="mod-toggle-anpr" value="anpr" checked class="w-4 h-4 rounded text-primary focus:ring-primary border-gray-700 bg-gray-900">
                  <div>
                    <div class="text-xs font-bold text-white">ANPR License Plate Recognition</div>
                    <div class="text-[11px] text-gray-400">YOLOv8 + fast-plate-ocr (cct-s-v2)</div>
                  </div>
                </div>
                <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-green-500/10 text-green-400 border border-green-500/20" id="mod-status-anpr">READY</span>
              </label>

              <label class="flex items-center justify-between p-3 rounded-lg bg-surface-container-high/60 border border-gray-800 cursor-pointer hover:border-gray-700 transition">
                <div class="flex items-center gap-3">
                  <input type="checkbox" id="mod-toggle-speed" value="speed" checked class="w-4 h-4 rounded text-primary focus:ring-primary border-gray-700 bg-gray-900">
                  <div>
                    <div class="text-xs font-bold text-white">Speed Estimation & Tracking</div>
                    <div class="text-[11px] text-gray-400">YOLOv8s + BotSort + Homography</div>
                  </div>
                </div>
                <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-green-500/10 text-green-400 border border-green-500/20" id="mod-status-speed">READY</span>
              </label>

              <label class="flex items-center justify-between p-3 rounded-lg bg-surface-container-high/60 border border-gray-800 cursor-pointer hover:border-gray-700 transition">
                <div class="flex items-center gap-3">
                  <input type="checkbox" id="mod-toggle-helmet" value="helmet" checked class="w-4 h-4 rounded text-primary focus:ring-primary border-gray-700 bg-gray-900">
                  <div>
                    <div class="text-xs font-bold text-white">Helmet Violation & Re-ID</div>
                    <div class="text-[11px] text-gray-400">helmet_model.pt + ByteTrack (conf=0.38)</div>
                  </div>
                </div>
                <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-green-500/10 text-green-400 border border-green-500/20" id="mod-status-helmet">READY</span>
              </label>

              <label class="flex items-center justify-between p-3 rounded-lg bg-surface-container-high/60 border border-gray-800 cursor-pointer hover:border-gray-700 transition">
                <div class="flex items-center gap-3">
                  <input type="checkbox" id="mod-toggle-color" value="color" checked class="w-4 h-4 rounded text-primary focus:ring-primary border-gray-700 bg-gray-900">
                  <div>
                    <div class="text-xs font-bold text-white">Vehicle Color & VMMR Specs</div>
                    <div class="text-[11px] text-gray-400">CLIP ViT-B/32 + ConvNeXt fold1</div>
                  </div>
                </div>
                <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-green-500/10 text-green-400 border border-green-500/20" id="mod-status-color">READY</span>
              </label>

              <label class="flex items-center justify-between p-3 rounded-lg bg-surface-container-high/60 border border-gray-800 cursor-pointer hover:border-gray-700 transition">
                <div class="flex items-center gap-3">
                  <input type="checkbox" id="mod-toggle-accident" value="accident" checked class="w-4 h-4 rounded text-primary focus:ring-primary border-gray-700 bg-gray-900">
                  <div>
                    <div class="text-xs font-bold text-white">Accident & Collision Detection</div>
                    <div class="text-[11px] text-gray-400">accident_detection_model.pt</div>
                  </div>
                </div>
                <span class="px-2 py-0.5 rounded text-[10px] font-bold bg-green-500/10 text-green-400 border border-green-500/20" id="mod-status-accident">READY</span>
              </label>
            </div>

            <!-- Batch Actions Controls -->
            <div class="mt-6 space-y-3">
              <button onclick="startSelectedModels()" class="w-full py-3 bg-primary text-on-primary font-bold text-sm rounded-xl hover:bg-primary-container transition flex items-center justify-center gap-2 shadow-lg shadow-primary/25">
                <span class="material-symbols-outlined">play_circle</span>
                Start Selected AI Models
              </button>

              <button onclick="stopAllModels()" class="w-full py-2.5 bg-red-500/10 text-red-400 border border-red-500/30 hover:bg-red-500/20 font-bold text-xs rounded-xl transition flex items-center justify-center gap-2">
                <span class="material-symbols-outlined text-sm">stop_circle</span>
                Stop All Running Engines
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  `;

  setupUploadHandlers();
  updateLiveModuleStatus();
  registerPolling(setInterval(updateLiveModuleStatus, 3500));
};

/**
 * Setup drag-drop file upload listeners
 */
function setupUploadHandlers() {
  const dropZone = document.getElementById('drop-zone');
  const fileInput = document.getElementById('video-file-input');
  if (!dropZone || !fileInput) return;

  dropZone.addEventListener('click', () => fileInput.click());

  dropZone.addEventListener('dragover', e => {
    e.preventDefault();
    dropZone.classList.add('border-primary', 'bg-primary/5');
  });

  dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('border-primary', 'bg-primary/5');
  });

  dropZone.addEventListener('drop', e => {
    e.preventDefault();
    dropZone.classList.remove('border-primary', 'bg-primary/5');
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileUpload(e.dataTransfer.files[0]);
    }
  });

  fileInput.addEventListener('change', () => {
    if (fileInput.files && fileInput.files[0]) {
      handleFileUpload(fileInput.files[0]);
    }
  });
}

/**
 * Execute Video File Upload to Backend
 */
async function handleFileUpload(file) {
  const progressContainer = document.getElementById('upload-progress-container');
  const progressBar = document.getElementById('upload-progress-bar');
  const progressPct = document.getElementById('upload-pct');
  const filenameEl = document.getElementById('upload-filename');

  if (progressContainer) progressContainer.classList.remove('hidden');
  if (filenameEl) filenameEl.textContent = `Uploading: ${file.name} (${(file.size / (1024*1024)).toFixed(1)} MB)`;
  if (progressBar) progressBar.style.width = '45%';
  if (progressPct) progressPct.textContent = '45%';

  const formData = new FormData();
  formData.append('video', file);

  const res = await apiUpload('/api/stream/upload', formData);

  if (progressBar) progressBar.style.width = '100%';
  if (progressPct) progressPct.textContent = '100%';

  if (res && res.status === 'uploaded') {
    showToast(`Video ${file.name} uploaded successfully! Ready for AI inference.`, 'success', 'UPLOAD COMPLETE');
  } else {
    showToast(`Failed to upload video: ${res.error || 'Server error'}`, 'warning', 'UPLOAD FAILED');
  }
}

/**
 * Quick Launch a Pre-Configured Stream
 */
window.quickLaunchStream = function(index) {
  const item = REPO_PRECONFIGURED_VIDEOS[index];
  if (!item) return;

  const targetModule = item.modules[0];
  showToast(`Loaded ${item.title}. Redirecting to ${targetModule.toUpperCase()} module...`, 'info', 'STREAM LAUNCHED');
  
  setTimeout(() => {
    navigateToModule(targetModule);
  }, 400);
};

/**
 * Start selected models via backend subprocess manager
 */
window.startSelectedModels = async function() {
  const modules = ['anpr', 'speed', 'helmet', 'color', 'accident'];
  const selected = [];

  modules.forEach(m => {
    const cb = document.getElementById(`mod-toggle-${m}`);
    if (cb && cb.checked) {
      selected.push(m);
    }
  });

  if (selected.length === 0) {
    showToast('Please select at least one AI model to start.', 'warning', 'NO SELECTION');
    return;
  }

  showToast(`Starting inference engines: ${selected.join(', ')}...`, 'info', 'STARTING ENGINES');

  for (const mod of selected) {
    await apiPost('/api/module/start', { module: mod });
  }

  showToast(`Selected AI models are now running inference!`, 'success', 'ENGINES RUNNING');
  updateLiveModuleStatus();
};

/**
 * Stop all models
 */
window.stopAllModels = async function() {
  const modules = ['anpr', 'speed', 'helmet', 'color', 'accident'];
  for (const mod of modules) {
    await apiPost('/api/module/stop', { module: mod });
  }
  showToast('All running AI inference processes have been stopped.', 'warning', 'ENGINES STOPPED');
  updateLiveModuleStatus();
};

/**
 * Connect RTSP Stream handler
 */
window.connectRTSPStream = function() {
  const input = document.getElementById('rtsp-url-input');
  const url = (input?.value || '').trim();
  if (!url) {
    showToast('Please enter a valid RTSP stream URL.', 'warning', 'INVALID URL');
    return;
  }
  showToast(`Connecting to RTSP feed: ${url}...`, 'info', 'CONNECTING RTSP');
};

/**
 * Update model status badges
 */
async function updateLiveModuleStatus() {
  const status = await apiFetch('/api/status');
  if (!status) return;

  const active = status.active_modules || [];
  const modules = ['anpr', 'speed', 'helmet', 'color', 'accident'];

  modules.forEach(m => {
    const statusBadge = document.getElementById(`mod-status-${m}`);
    if (statusBadge) {
      const isRunning = active.includes(m);
      statusBadge.textContent = isRunning ? 'RUNNING' : 'READY';
      statusBadge.className = isRunning
        ? 'px-2 py-0.5 rounded text-[10px] font-bold bg-green-500/20 text-green-400 border border-green-500/40 animate-pulse-live'
        : 'px-2 py-0.5 rounded text-[10px] font-bold bg-blue-500/10 text-primary border border-primary/20';
    }
  });
}
