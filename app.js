/**
 * Juris Path — Scroll Animation Controller
 * High-performance 210-Frame Canvas Engine
 */

const TOTAL_FRAMES = 210;
const CANVAS_BG_COLOR = '#070c18';

const state = {
  loadedCount: 0,
  currentFrame: 1,
  targetFrame: 1
};

const canvas = document.getElementById('animationCanvas');
const ctx = canvas ? canvas.getContext('2d', { alpha: false }) : null;
const preloader = document.getElementById('preloader');
const loaderBar = document.getElementById('loaderBar');
const loadText = document.getElementById('loadText');
const loadPercent = document.getElementById('loadPercent');
const animationSection = document.getElementById('animationSection');
const scrollCue = document.getElementById('scrollCue');

const images = new Array(TOTAL_FRAMES + 1);

function getFrameSrc(index) {
  const padded = String(index).padStart(3, '0');
  return `frames/ezgif-frame-${padded}.jpg`;
}

// 1. High-Performance Frame Preloader
function preloadFrames() {
  let loaded = 0;

  // Frame 1 immediate load
  const firstImg = new Image();
  firstImg.onload = () => {
    images[1] = firstImg;
    loaded++;
    state.loadedCount = loaded;
    resizeCanvas();
    drawFrame(1);
  };
  firstImg.src = getFrameSrc(1);

  // Preload remaining frames
  for (let i = 2; i <= TOTAL_FRAMES; i++) {
    const img = new Image();
    img.onload = () => {
      images[i] = img;
      loaded++;
      state.loadedCount = loaded;
      const pct = Math.round((loaded / TOTAL_FRAMES) * 100);

      if (loaderBar) loaderBar.style.width = `${pct}%`;
      if (loadPercent) loadPercent.textContent = `${pct}%`;
      if (loadText) loadText.textContent = `Buffering ${loaded} of ${TOTAL_FRAMES} frames...`;

      if (loaded >= 30 && document.body.classList.contains('loading-state')) {
        document.body.classList.remove('loading-state');
      }
    };
    img.onerror = () => {
      loaded++;
    };
    img.src = getFrameSrc(i);
  }
}

// 2. Responsive Canvas Drawing with Aspect-Fill Scaling
function resizeCanvas() {
  if (!canvas || !ctx) return;

  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const width = window.innerWidth;
  const height = window.innerHeight;

  canvas.width = width * dpr;
  canvas.height = height * dpr;
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = 'high';

  drawFrame(Math.round(state.currentFrame));
}

function drawFrame(frameNum) {
  if (!ctx || !canvas) return;

  const clamped = Math.max(1, Math.min(TOTAL_FRAMES, frameNum));
  let img = images[clamped];

  // Graceful fallback to nearest available loaded frame
  if (!img || !img.complete || img.naturalWidth === 0) {
    for (let offset = 1; offset < TOTAL_FRAMES; offset++) {
      const prev = images[clamped - offset];
      if (prev && prev.complete && prev.naturalWidth > 0) {
        img = prev;
        break;
      }
      const next = images[clamped + offset];
      if (next && next.complete && next.naturalWidth > 0) {
        img = next;
        break;
      }
    }
  }

  if (!img || !img.complete || img.naturalWidth === 0) return;

  const cWidth = canvas.width;
  const cHeight = canvas.height;
  const imgRatio = img.naturalWidth / img.naturalHeight;
  const canvasRatio = cWidth / cHeight;

  let drawWidth, drawHeight, offsetX, offsetY;

  if (canvasRatio > imgRatio) {
    drawWidth = cWidth;
    drawHeight = cWidth / imgRatio;
    offsetX = 0;
    offsetY = (cHeight - drawHeight) / 2;
  } else {
    drawHeight = cHeight;
    drawWidth = cHeight * imgRatio;
    offsetX = (cWidth - drawWidth) / 2;
    offsetY = 0;
  }

  ctx.fillStyle = CANVAS_BG_COLOR;
  ctx.fillRect(0, 0, cWidth, cHeight);
  ctx.drawImage(img, offsetX, offsetY, drawWidth, drawHeight);
}

// 3. Scroll Scrubbing Sync
function updateScrollProgress() {
  if (!animationSection) return;

  const rect = animationSection.getBoundingClientRect();
  const totalScrollable = rect.height - window.innerHeight;

  if (totalScrollable <= 0) return;

  const progress = Math.max(0, Math.min(1, -rect.top / totalScrollable));
  state.targetFrame = 1 + progress * (TOTAL_FRAMES - 1);

  if (scrollCue) {
    scrollCue.style.opacity = progress > 0.05 ? '0' : '1';
  }
}

// 4. 60 FPS Render Loop
function renderLoop() {
  const diff = state.targetFrame - state.currentFrame;
  if (Math.abs(diff) > 0.01) {
    state.currentFrame += diff * 0.22;
  } else {
    state.currentFrame = state.targetFrame;
  }

  drawFrame(Math.round(state.currentFrame));
  requestAnimationFrame(renderLoop);
}

// 5. Events & Initialization
function attachEvents() {
  window.addEventListener('scroll', updateScrollProgress, { passive: true });
  window.addEventListener('resize', resizeCanvas);
}

window.addEventListener('DOMContentLoaded', () => {
  document.body.classList.add('loading-state');
  resizeCanvas();
  preloadFrames();
  attachEvents();
  updateScrollProgress();
  requestAnimationFrame(renderLoop);
});
