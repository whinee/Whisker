/**
 * PanesController manages in-app split-screen pane geometry, resizer drag handling,
 * and layout mode transitions (split-horizontal, split-vertical, single-work, single-code, single-chat).
 */
class PanesController {
  constructor() {
    this.container = document.getElementById('mainWorkspace');
    this.leftPane = document.getElementById('leftPane');
    this.rightPane = document.getElementById('rightPane');
    this.splitter = document.getElementById('splitterHandle');
    this.currentMode = 'split-horizontal';
    this.splitRatio = 0.5;
    this.isDragging = false;

    this.initSplitter();
  }

  setMode(mode) {
    this.currentMode = mode;
    this.container.className = `main-workspace ${mode}`;

    if (mode === 'single-work') {
      this.leftPane.classList.remove('hidden');
      this.rightPane.classList.add('hidden');
      this.splitter.style.display = 'none';
      this.leftPane.style.flex = '1';
    } else if (mode === 'single-code' || mode === 'single-chat') {
      this.leftPane.classList.add('hidden');
      this.rightPane.classList.remove('hidden');
      this.splitter.style.display = 'none';
      this.rightPane.style.flex = '1';
    } else {
      // Split modes
      this.leftPane.classList.remove('hidden');
      this.rightPane.classList.remove('hidden');
      this.splitter.style.display = 'block';
      this.applyRatio();
    }

    // Update active button indicator
    document.querySelectorAll('[data-layout-mode]').forEach((btn) => {
      btn.classList.toggle('active', btn.getAttribute('data-layout-mode') === mode);
    });
  }

  applyRatio() {
    if (this.currentMode === 'split-horizontal') {
      this.leftPane.style.flex = `0 0 ${this.splitRatio * 100}%`;
      this.rightPane.style.flex = `0 0 ${(1 - this.splitRatio) * 100}%`;
    } else if (this.currentMode === 'split-vertical') {
      this.leftPane.style.flex = `0 0 ${this.splitRatio * 100}%`;
      this.rightPane.style.flex = `0 0 ${(1 - this.splitRatio) * 100}%`;
    }
  }

  initSplitter() {
    this.splitter.addEventListener('mousedown', (e) => {
      e.preventDefault();
      this.isDragging = true;
      this.splitter.classList.add('dragging');
      document.body.style.cursor = this.currentMode === 'split-horizontal' ? 'col-resize' : 'row-resize';
    });

    window.addEventListener('mousemove', (e) => {
      if (!this.isDragging) return;

      const rect = this.container.getBoundingClientRect();
      if (this.currentMode === 'split-horizontal') {
        const offset = e.clientX - rect.left;
        this.splitRatio = Math.max(0.2, Math.min(0.8, offset / rect.width));
      } else if (this.currentMode === 'split-vertical') {
        const offset = e.clientY - rect.top;
        this.splitRatio = Math.max(0.2, Math.min(0.8, offset / rect.height));
      }
      this.applyRatio();
    });

    window.addEventListener('mouseup', () => {
      if (this.isDragging) {
        this.isDragging = false;
        this.splitter.classList.remove('dragging');
        document.body.style.cursor = 'default';
      }
    });
  }
}

window.PanesController = PanesController;
