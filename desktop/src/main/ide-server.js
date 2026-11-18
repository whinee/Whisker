const { spawn, exec } = require('node:child_process');
const { promisify } = require('node:util');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const http = require('node:http');

const execAsync = promisify(exec);

/**
 * IdeServerManager supervises the local openvscode-server or Code-OSS instance bound to 127.0.0.1.
 * Ensures the integrated terminal and workbench inherit active direnv and uv virtual environment context.
 */
class IdeServerManager {
  constructor(options = {}) {
    this.port = options.port || parseInt(process.env.WHISKER_IDE_PORT || '9888', 10);
    this.host = '127.0.0.1';
    this.connectionToken = options.connectionToken || crypto.randomBytes(16).toString('hex');
    this.process = null;
    this.workspacePath = options.workspacePath || process.cwd();
    this.binaryPath = this.detectBinary();
    this.status = 'stopped';
    this.lastError = null;
  }

  /**
   * Discovers available openvscode-server, code-server, or Code-OSS executable on the host system
   * without blocking synchronous shell execution.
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

    // Direct PATH inspection without spawning shell sub-processes
    const pathDirs = (process.env.PATH || '').split(path.delimiter).filter(Boolean);
    for (const dir of pathDirs) {
      for (const bin of ['openvscode-server', 'code-server']) {
        const full = path.join(dir, bin);
        if (fs.existsSync(full)) {
          return full;
        }
      }
    }

    return 'openvscode-server';
  }

  /**
   * Synchronously builds base environment with virtualenv and binary paths.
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

    // Ensure user local binaries are available for uv, just, python
    const home = process.env.HOME || '';
    const extraPaths = [path.join(home, '.local/bin'), path.join(home, '.cargo/bin')].filter((p) => fs.existsSync(p));
    if (extraPaths.length > 0) {
      baseEnv.PATH = `${extraPaths.join(':')}:${baseEnv.PATH || ''}`;
    }

    return baseEnv;
  }

  /**
   * Asynchronously inherits direnv exports to prevent blocking the Electron main thread.
   */
  async resolveEnvironmentAsync(targetWorkspace) {
    const baseEnv = this.resolveEnvironment(targetWorkspace);
    const workspace = targetWorkspace || this.workspacePath;

    const envrcPath = path.join(workspace, '.envrc');
    if (fs.existsSync(envrcPath)) {
      try {
        const { stdout } = await execAsync('direnv export json 2>/dev/null || true', {
          cwd: workspace,
          encoding: 'utf-8',
          timeout: 3000,
        });
        const direnvOut = (stdout || '').trim();
        if (direnvOut) {
          const parsed = JSON.parse(direnvOut);
          Object.assign(baseEnv, parsed);
        }
      } catch (_) {
        // Continue with base environment if direnv is not allowed or timed out
      }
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

    const env = await this.resolveEnvironmentAsync(this.workspacePath);
    const args = [
      '--host',
      this.host,
      '--port',
      String(this.port),
      '--connection-token',
      this.connectionToken,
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
    const tokenParam = this.connectionToken ? `&tkn=${encodeURIComponent(this.connectionToken)}` : '';
    return {
      status: this.status,
      host: this.host,
      port: this.port,
      url: `http://${this.host}:${this.port}/?folder=${encodedFolder}${tokenParam}`,
      workspacePath: this.workspacePath,
      binaryPath: this.binaryPath,
      lastError: this.lastError,
      hasVenv: fs.existsSync(path.join(this.workspacePath, '.venv')),
      hasDirenv: fs.existsSync(path.join(this.workspacePath, '.envrc')),
      connectionToken: this.connectionToken,
    };
  }
}

module.exports = { IdeServerManager };
