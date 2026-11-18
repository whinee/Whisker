import { offlineWAL, type MutationRecord } from './offline-wal';
import { StorageBridge } from '$lib/plugins/storage-bridge';

export type ConflictChoice = 'keep_205' | 'keep_030' | 'merge_ai';

export interface RemoteDelta {
  id: string;
  entityId: string;
  path?: string;
  content?: string;
  timestamp: number;
  authorNode: string;
  hash?: string;
}

export interface SyncConflict {
  id: string;
  entityId: string;
  path: string;
  localContent: string;
  remoteContent: string;
  localTimestamp: number;
  remoteTimestamp: number;
  resolved: boolean;
  chosenResolution?: ConflictChoice;
}

export interface ReconciliationReport {
  drainedCount: number;
  drainErrors: number;
  pulledCount: number;
  conflicts: SyncConflict[];
  timestamp: number;
}

const CLIENT_NODE = '205';

export class ReconciliationClient {
  private lastPulledTimestamp = 0;
  private pendingConflicts: SyncConflict[] = [];
  private listeners: Array<(conflicts: SyncConflict[]) => void> = [];

  public subscribe(fn: (conflicts: SyncConflict[]) => void): () => void {
    this.listeners.push(fn);
    fn(this.pendingConflicts);
    return () => {
      this.listeners = this.listeners.filter((l) => l !== fn);
    };
  }

  private notify(): void {
    for (const l of this.listeners) l(this.pendingConflicts);
  }

  public getConflicts(): SyncConflict[] {
    return this.pendingConflicts;
  }

  // Step 1: Drain local mutations.
  // Step 2: Pull remote deltas.
  // Step 3: Compare with local un-synced edits. If concurrent, raise a conflict.
  public async reconcile(serverEndpoint: string): Promise<ReconciliationReport> {
    const drainResult = await offlineWAL.drainQueue();

    let pulledCount = 0;
    const newConflicts: SyncConflict[] = [];

    try {
      const url = `${serverEndpoint}/pull?since=${this.lastPulledTimestamp}&client_node=${CLIENT_NODE}`;
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 4000);

      const res = await fetch(url, {
        method: 'GET',
        headers: { Accept: 'application/json' },
        signal: controller.signal
      });
      clearTimeout(timeoutId);

      if (res.ok) {
        const data = (await res.json()) as { deltas?: RemoteDelta[]; currentTimestamp?: number };
        const deltas = data.deltas ?? [];
        pulledCount = deltas.length;
        if (data.currentTimestamp) {
          this.lastPulledTimestamp = data.currentTimestamp;
        }

        const pendingMutations = await offlineWAL.getPendingMutations();

        for (const delta of deltas) {
          const conflictingLocal = pendingMutations.find(
            (m) => m.entityId === delta.entityId || (m.payload?.path && m.payload.path === delta.path)
          );

          if (conflictingLocal) {
            const conflict: SyncConflict = {
              id: `conflict-${delta.id}-${Date.now()}`,
              entityId: delta.entityId,
              path: delta.path ?? (conflictingLocal.payload?.path as string) ?? delta.entityId,
              localContent: String(conflictingLocal.payload?.content ?? ''),
              remoteContent: delta.content ?? '',
              localTimestamp: conflictingLocal.timestamp,
              remoteTimestamp: delta.timestamp,
              resolved: false
            };
            newConflicts.push(conflict);
          } else if (delta.path && delta.content !== undefined) {
            // No local contention: apply remote delta directly to storage.
            await StorageBridge.writeFile({
              path: delta.path,
              content: delta.content,
              encoding: 'utf8'
            });
          }
        }
      }
    } catch {
      // Server pull is skipped while offline.
    }

    if (newConflicts.length > 0) {
      this.pendingConflicts = [...this.pendingConflicts, ...newConflicts];
      this.notify();
    }

    return {
      drainedCount: drainResult.syncedCount,
      drainErrors: drainResult.errors,
      pulledCount,
      conflicts: this.pendingConflicts,
      timestamp: Date.now()
    };
  }

  // Resolve a detected conflict:
  // - keep_205: Enqueue a local upsert to overwrite 030 on the next sync.
  // - keep_030: Write the remote content into local storage.
  // - merge_ai: Delegate three-way merge to 00.05 AI.
  public async resolveConflict(conflictId: string, choice: ConflictChoice): Promise<void> {
    const c = this.pendingConflicts.find((item) => item.id === conflictId);
    if (!c) return;

    c.chosenResolution = choice;
    c.resolved = true;

    if (choice === 'keep_205') {
      await offlineWAL.enqueue('note_upsert', c.path, {
        path: c.path,
        content: c.localContent,
        forceWins: true,
        resolvedAt: Date.now()
      });
    } else if (choice === 'keep_030') {
      await StorageBridge.writeFile({
        path: c.path,
        content: c.remoteContent,
        encoding: 'utf8'
      });
    } else if (choice === 'merge_ai') {
      await offlineWAL.enqueue('triage_action', c.id, {
        action: 'merge_with_ai',
        path: c.path,
        localContent: c.localContent,
        remoteContent: c.remoteContent,
        systemRef: '00.05 AI'
      });
    }

    this.pendingConflicts = this.pendingConflicts.filter((item) => item.id !== conflictId);
    this.notify();
  }
}

export const reconciliation = new ReconciliationClient();
