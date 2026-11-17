const { spawn, execSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');

/**
 * IdeServerManager supervises the local openvscode-server or Code-OSS instance bound to 127.0.0.1.
 * Ensures the integrated terminal and workbench inherit active direnv and uv virtual environment context.
 */
class IdeServerManager {
  constructor(options = {}) {
    this.port = options.port || parseInt(process.env.WHISKER_IDE_PORT || '9888', 10);
    this.host = '127.0.0.1';
    this.process = null;
    this.workspacePath = options.workspacePath || process.cwd();
    this.binaryPath = this.detectBinary();
    this.status = 'stopped';
    this.lastError = null;
  }

  /**
   * Discovers available openvscode-server, code-server, or Code-OSS executable on the host system.
   */
  detectBinary() {
    const candidates = [
      process.env.OPENVSCODE_SERVER_BIN,
      '/usr/bin/openvscode-server',
      '/usr/local/bin/openvscode-server',
      path.join(process.env.HOME || '', '.local/bin/openvscode-server'),
      path.join(process.env.HOME || '', '.local/share/openvscode-server/bin/openvscode-server'),
      '/usr/bin/code-server',
      '/usr/local/bin/code-server',
      path.join(process.env.HOME || '', '.local/bin/code-server'),
    ].filter(Boolean);

    for (const cand of candidates) {
      if (fs.existsSync(cand)) {
        return cand;
      }
    }

    // Fall back to PATH search
    try {
      const out = execSync('which openvscode-server || which code-server || true', { encoding: 'utf-8' }).trim();
      if (out && fs.existsSync(out)) {
        return out;
      }
    } catch (_) {}

    return 'openvscode-server';
  }

  /**
   * Resolves terminal and workbench environment by inheriting active direnv exports and uv virtualenv.
   */
  resolveEnvironment(targetWorkspace) {
    const baseEnv = { ...process.env };
    const workspace = targetWorkspace || this.workspacePath;

    // Check for local project virtualenv (.venv)
    const venvPath = path.join(workspace, '.venv');
    if (fs.existsSync(venvPath)) {
      baseEnv.VIRTUAL_ENV = venvPath;
      baseEnv.UV_PROJECT_ENVIRONMENT = venvPath;
      const venvBin = path.join(venvPath, 'bin');
      if (fs.existsSync(venvBin)) {
        baseEnv.PATH = `${venvBin}:${baseEnv.PATH || ''}`;
      }
    }

    // Inherit direnv environment if .envrc is present in workspace
    const envrcPath = path.join(workspace, '.envrc');
    if (fs.existsSync(envrcPath)) {
      try {
        const direnvOut = execSync('direnv export json 2>/dev/null || true', {
          cwd: workspace,
          encoding: 'utf-8',
          timeout: 3000,
        }).trim();
        if (direnvOut) {
          const parsed = JSON.parse(direnvOut);
          Object.assign(baseEnv, parsed);
        }
      } catch (_) {
        // Continue with base environment if direnv is not allowed or timed out
      }
    }

    // Ensure user local binaries are available for uv, just, python
    const home = process.env.HOME || '';
    const extraPaths = [path.join(home, '.local/bin'), path.join(home, '.cargo/bin')].filter((p) => fs.existsSync(p));
    if (extraPaths.length > 0) {
      baseEnv.PATH = `${extraPaths.join(':')}:${baseEnv.PATH || ''}`;
    }

    return baseEnv;
  }

  /**
   * Starts the local openvscode-server or code-server daemon.
   */
  async start(workspacePath) {
    if (this.process && !this.process.killed) {
      return this.getStatus();
    }

    if (workspacePath) {
      this.workspacePath = workspacePath;
    }

    const env = this.resolveEnvironment(this.workspacePath);
    const args = [
      '--host',
      this.host,
      '--port',
      String(this.port),
      '--without-connection-token',
      '--telemetry-level',
      'off',
      this.workspacePath,
    ];

    try {
      this.status = 'starting';
      this.process = spawn(this.binaryPath, args, {
        cwd: this.workspacePath,
        env,
        stdio: ['ignore', 'pipe', 'pipe'],
      });

      this.process.stdout.on('data', (data) => {
        const msg = data.toString();
        if (msg.includes('OpenVSCode Server') || msg.includes('listening on') || msg.includes('http://')) {
          this.status = 'running';
        }
      });

      this.process.stderr.on('data', (data) => {
        this.lastError = data.toString().trim();
      });

      this.process.on('exit', (code, signal) => {
        this.status = 'stopped';
        this.process = null;
      });

      this.process.on('error', (err) => {
        this.status = 'error';
        this.lastError = err.message;
        this.process = null;
      });

      // Poll until port responds or timeout
      await this.waitForPort(this.host, this.port, 5000);
      this.status = 'running';
    } catch (err) {
      this.status = 'error';
      this.lastError = err.message;
    }

    return this.getStatus();
  }

  /**
   * Probes localhost port until HTTP response or timeout is reached.
   */
  waitForPort(host, port, timeoutMs) {
    const startTime = Date.now();
    return new Promise((resolve) => {
      const check = () => {
        const req = http.get(`http://${host}:${port}/`, (res) => {
          req.destroy();
          resolve(true);
        });
        req.on('error', () => {
          req.destroy();
          if (Date.now() - startTime > timeoutMs) {
            resolve(false);
          } else {
            setTimeout(check, 250);
          }
        });
      };
      check();
    });
  }

  /**
   * Stops the running server process.
   */
  stop() {
    if (this.process && !this.process.killed) {
      this.process.kill('SIGTERM');
      this.status = 'stopped';
      this.process = null;
      return true;
    }
    return false;
  }

  /**
   * Returns current server status and URL for the embedded iframe/webview.
   */
  getStatus() {
    const encodedFolder = encodeURIComponent(this.workspacePath);
    return {
      status: this.status,
      host: this.host,
      port: this.port,
      url: `http://${this.host}:${this.port}/?folder=${encodedFolder}`,
      workspacePath: this.workspacePath,
      binaryPath: this.binaryPath,
      lastError: this.lastError,
      hasVenv: fs.existsSync(path.join(this.workspacePath, '.venv')),
      hasDirenv: fs.existsSync(path.join(this.workspacePath, '.envrc')),
    };
  }
}

module.exports = { IdeServerManager };
