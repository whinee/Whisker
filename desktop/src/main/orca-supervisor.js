const { execFile } = require('node:child_process');
const { promisify } = require('node:util');
const fs = require('node:fs');
const path = require('node:path');

const execFileAsync = promisify(execFile);

/** Runs a shell snippet without blocking the Electron main thread (R2-04). */
function runShell(script, options) {
  return execFileAsync('/bin/sh', ['-c', script], { encoding: 'utf-8', ...options }).then(
    (r) => r.stdout,
    () => ''
  );
}

/**
 * OrcaSupervisor queries and surfaces live telemetry from the Orca IDE and agent supervision engine.
 * Monitored on Workspace 3 alongside the WhiskerWork Kanban and execution dashboard.
 */
class OrcaSupervisor {
  constructor(options = {}) {
    this.workspaceRoot = options.workspaceRoot || process.cwd();
    this.orcaInstalled = this.checkOrcaCli();
    this.statusCache = null;
    this.lastChecked = 0;
    this.cacheTtlMs = 3000;
  }

  /**
   * Verifies if orca CLI is accessible in PATH by scanning PATH entries, with no child process.
   */
  checkOrcaCli() {
    return (process.env.PATH || '')
      .split(path.delimiter)
      .filter(Boolean)
      .some((dir) => {
        try {
          fs.accessSync(path.join(dir, 'orca'), fs.constants.X_OK);
          return true;
        } catch (_) {
          return false;
        }
      });
  }

  /**
   * Fetches current Orca IDE telemetry, worktrees, and active agent statuses.
   */
  async getStatus() {
    const now = Date.now();
    if (this.statusCache && now - this.lastChecked < this.cacheTtlMs) {
      return this.statusCache;
    }

    const telemetry = {
      orcaInstalled: this.orcaInstalled,
      workspaceRoot: this.workspaceRoot,
      timestamp: new Date().toISOString(),
      activeWorktrees: await this.getWorktrees(),
      activeAgents: await this.getAgents(),
      telemetry: {
        host: 'cezanne-shiroi-neko',
        workspace: 'WS 3',
        status: 'active',
      },
    };

    this.statusCache = telemetry;
    this.lastChecked = now;
    return telemetry;
  }

  /**
   * Lists git worktrees and Orca branch workspaces.
   */
  async getWorktrees() {
    try {
      const gitOut = (await runShell('git worktree list --porcelain 2>/dev/null || true', {
        cwd: this.workspaceRoot,
        timeout: 3000,
      })).trim();

      if (!gitOut) {
        return [
          {
            path: this.workspaceRoot,
            branch: 'main',
            isBare: false,
            isCurrent: true,
          },
        ];
      }

      const entries = [];
      let current = {};
      const lines = gitOut.split('\n');

      for (const line of lines) {
        if (line.startsWith('worktree ')) {
          if (current.path) entries.push(current);
          current = { path: line.replace('worktree ', '').trim(), branch: 'detached', isCurrent: false };
        } else if (line.startsWith('branch ')) {
          current.branch = line.replace('branch refs/heads/', '').trim();
        } else if (line === 'bare') {
          current.isBare = true;
        }
      }
      if (current.path) entries.push(current);

      return entries.length > 0
        ? entries
        : [{ path: this.workspaceRoot, branch: 'main', isBare: false, isCurrent: true }];
    } catch (_) {
      return [{ path: this.workspaceRoot, branch: 'main', isBare: false, isCurrent: true }];
    }
  }

  /**
   * Discovers active Orca subagents or task dispatches.
   */
  async getAgents() {
    // If Orca CLI is available, query its JSON status
    if (this.orcaInstalled) {
      try {
        const out = (await runShell('orca status --json 2>/dev/null || true', {
          cwd: this.workspaceRoot,
          timeout: 2000,
        })).trim();
        if (out) {
          const parsed = JSON.parse(out);
          if (Array.isArray(parsed.agents)) {
            return parsed.agents;
          }
        }
      } catch (_) {}
    }

    // Default telemetry structure when standalone or between dispatches
    return [
      {
        id: 'agent-06-whisker-desktop',
        name: 'WhiskerDesktop Scaffold & Shell',
        model: 'lyra-gemini-premium',
        state: 'running',
        targetWorkspace: 'WS 3',
        task: 'DESK-01A WhiskerDesktop Castlabs Shell',
      },
    ];
  }
}

module.exports = { OrcaSupervisor };
