import { Capacitor, registerPlugin } from '@capacitor/core';

export type MutationType =
  | 'task_status'
  | 'note_upsert'
  | 'triage_action'
  | 'file_edit'
  | 'music_like'
  | 'music_dislike'
  | 'coursework_triage';

export interface MutationRecord {
  id: string;
  timestamp: number;
  mutationType: MutationType;
  entityId: string;
  payload: Record<string, unknown>;
  synced: boolean;
  retryCount: number;
  lastError: string | null;
}

export interface SyncState {
  isOnline: boolean;
  isSyncing: boolean;
  pendingCount: number;
  lastSyncTimestamp: number | null;
  lastError: string | null;
  serverEndpoint: string;
  backend?: 'native-sqlite-wal' | 'indexeddb';
}

export interface WalBridgePlugin {
  getWalStatus(): Promise<{ walEnabled: boolean; journalMode: string; pendingCount: number; totalCount: number }>;
  enqueue(options: { id: string; timestamp: number; mutationType: MutationType; entityId: string; payload: Record<string, unknown> }): Promise<{ success: boolean; id: string }>;
  getPendingMutations(): Promise<{ mutations: MutationRecord[]; count: number }>;
  getAllMutations(options?: { limit?: number }): Promise<{ mutations: MutationRecord[] }>;
  markSynced(options: { ids: string[] }): Promise<{ success: boolean; updatedCount: number }>;
  clearSynced(): Promise<{ success: boolean; deletedCount: number }>;
  drainQueue(options: { endpoint: string }): Promise<{ syncedCount: number; errors: number }>;
}

const WalBridge = registerPlugin<WalBridgePlugin>('WalBridge');

const DB_NAME = 'whisker_mobile_wal_db';
const STORE_NAME = 'wal_mutations';
const DEFAULT_030_NETBIRD_URL = 'http://100.86.1.30:8000/api/v1/sync';
const CLIENT_NODE = 'P01.21.205';

// Storage backend. Native Android uses the SQLite WAL database via WalBridge.
// Browsers and dev previews use IndexedDB with the same record shape.
interface WalBackend {
  kind: 'native-sqlite-wal' | 'indexeddb';
  enqueue(record: MutationRecord): Promise<void>;
  getPending(): Promise<MutationRecord[]>;
  getAll(): Promise<MutationRecord[]>;
  markSynced(ids: string[]): Promise<void>;
  recordFailure(record: MutationRecord, error: string): Promise<void>;
  clearSynced(): Promise<void>;
}

function openIndexedDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') {
      reject(new Error('IndexedDB not supported in this runtime'));
      return;
    }
    const request = indexedDB.open(DB_NAME, 1);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        const store = db.createObjectStore(STORE_NAME, { keyPath: 'id' });
        store.createIndex('synced', 'synced', { unique: false });
        store.createIndex('timestamp', 'timestamp', { unique: false });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

function txDone(tx: IDBTransaction): Promise<void> {
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
}

class IndexedDbBackend implements WalBackend {
  kind = 'indexeddb' as const;
  private dbPromise: Promise<IDBDatabase> | null = null;

  private db(): Promise<IDBDatabase> {
    if (!this.dbPromise) this.dbPromise = openIndexedDb();
    return this.dbPromise;
  }

  private async all(): Promise<MutationRecord[]> {
    const db = await this.db();
    return new Promise((resolve, reject) => {
      const req = db.transaction(STORE_NAME, 'readonly').objectStore(STORE_NAME).getAll();
      req.onsuccess = () => resolve((req.result as MutationRecord[]) || []);
      req.onerror = () => reject(req.error);
    });
  }

  async enqueue(record: MutationRecord): Promise<void> {
    const db = await this.db();
    const tx = db.transaction(STORE_NAME, 'readwrite');
    tx.objectStore(STORE_NAME).put(record);
    await txDone(tx);
  }

  async getPending(): Promise<MutationRecord[]> {
    return (await this.all()).filter(m => !m.synced).sort((a, b) => a.timestamp - b.timestamp);
  }

  async getAll(): Promise<MutationRecord[]> {
    return (await this.all()).sort((a, b) => b.timestamp - a.timestamp);
  }

  async markSynced(ids: string[]): Promise<void> {
    const db = await this.db();
    const tx = db.transaction(STORE_NAME, 'readwrite');
    const store = tx.objectStore(STORE_NAME);
    for (const id of ids) {
      const req = store.get(id);
      req.onsuccess = () => {
        const rec = req.result as MutationRecord | undefined;
        if (rec) store.put({ ...rec, synced: true, lastError: null });
      };
    }
    await txDone(tx);
  }

  async recordFailure(record: MutationRecord, error: string): Promise<void> {
    const db = await this.db();
    const tx = db.transaction(STORE_NAME, 'readwrite');
    tx.objectStore(STORE_NAME).put({ ...record, retryCount: record.retryCount + 1, lastError: error });
    await txDone(tx);
  }

  async clearSynced(): Promise<void> {
    const db = await this.db();
    const tx = db.transaction(STORE_NAME, 'readwrite');
    const store = tx.objectStore(STORE_NAME);
    for (const rec of await this.all()) {
      if (rec.synced) store.delete(rec.id);
    }
    await txDone(tx);
  }
}

class NativeWalBackend implements WalBackend {
  kind = 'native-sqlite-wal' as const;

  async enqueue(record: MutationRecord): Promise<void> {
    await WalBridge.enqueue({
      id: record.id,
      timestamp: record.timestamp,
      mutationType: record.mutationType,
      entityId: record.entityId,
      payload: record.payload
    });
  }

  async getPending(): Promise<MutationRecord[]> {
    return (await WalBridge.getPendingMutations()).mutations;
  }

  async getAll(): Promise<MutationRecord[]> {
    return (await WalBridge.getAllMutations({ limit: 200 })).mutations;
  }

  async markSynced(ids: string[]): Promise<void> {
    await WalBridge.markSynced({ ids });
  }

  // The native drain records its own failures, so this only exists to satisfy the interface.
  async recordFailure(): Promise<void> {}

  async clearSynced(): Promise<void> {
    await WalBridge.clearSynced();
  }
}

class OfflineWAL {
  private backend: WalBackend | null = null;
  private subscribers: Set<(state: SyncState) => void> = new Set();
  private state: SyncState = {
    isOnline: false,
    isSyncing: false,
    pendingCount: 0,
    lastSyncTimestamp: null,
    lastError: null,
    serverEndpoint: DEFAULT_030_NETBIRD_URL
  };

  constructor() {
    if (typeof window !== 'undefined') {
      this.initConnectivityListeners();
      this.refreshPendingCount();
    }
  }

  private async getBackend(): Promise<WalBackend> {
    if (this.backend) return this.backend;
    if (Capacitor.isNativePlatform()) {
      this.backend = new NativeWalBackend();
    } else {
      this.backend = new IndexedDbBackend();
    }
    this.state.backend = this.backend.kind;
    return this.backend;
  }

  private initConnectivityListeners(): void {
    window.addEventListener('online', () => this.checkNetBirdConnection());
    window.addEventListener('offline', () => {
      this.state.isOnline = false;
      this.notify();
    });
    this.checkNetBirdConnection();
  }

  public subscribe(fn: (state: SyncState) => void): () => void {
    this.subscribers.add(fn);
    fn({ ...this.state });
    return () => {
      this.subscribers.delete(fn);
    };
  }

  private notify(): void {
    const snapshot = { ...this.state };
    for (const sub of this.subscribers) {
      sub(snapshot);
    }
  }

  public async checkNetBirdConnection(): Promise<boolean> {
    if (typeof navigator !== 'undefined' && !navigator.onLine) {
      this.state.isOnline = false;
      this.notify();
      return false;
    }

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 2000);
    try {
      const res = await fetch(`${this.state.serverEndpoint}/health`, {
        method: 'GET',
        signal: controller.signal
      }).catch(() => null);
      this.state.isOnline = !!(res && res.ok);
    } catch {
      this.state.isOnline = false;
    } finally {
      clearTimeout(timeoutId);
    }

    this.notify();
    return this.state.isOnline;
  }

  public setEndpoint(endpoint: string): void {
    this.state.serverEndpoint = endpoint;
    this.notify();
  }

  public async enqueue(mutationType: MutationType, entityId: string, payload: Record<string, unknown>): Promise<MutationRecord> {
    const backend = await this.getBackend();
    const record: MutationRecord = {
      id: `mut_${Date.now()}_${Math.random().toString(36).substring(2, 9)}`,
      timestamp: Date.now(),
      mutationType,
      entityId,
      payload,
      synced: false,
      retryCount: 0,
      lastError: null
    };

    await backend.enqueue(record);
    await this.refreshPendingCount();

    if (this.state.isOnline && !this.state.isSyncing) {
      this.drainQueue().catch(() => {});
    }

    return record;
  }

  public async getPendingMutations(): Promise<MutationRecord[]> {
    return (await this.getBackend()).getPending();
  }

  public async getAllMutations(): Promise<MutationRecord[]> {
    return (await this.getBackend()).getAll();
  }

  public async refreshPendingCount(): Promise<number> {
    try {
      const pending = await this.getPendingMutations();
      this.state.pendingCount = pending.length;
      this.notify();
      return pending.length;
    } catch {
      return 0;
    }
  }

  // Replays unsynced mutations to the 030 PostgreSQL API. A record is marked
  // synced only after the server answers 2xx. Anything else stays queued.
  public async drainQueue(): Promise<{ syncedCount: number; errors: number }> {
    if (this.state.isSyncing) return { syncedCount: 0, errors: 0 };
    this.state.isSyncing = true;
    this.state.lastError = null;
    this.notify();

    let syncedCount = 0;
    let errors = 0;

    try {
      const backend = await this.getBackend();

      if (backend.kind === 'native-sqlite-wal') {
        const res = await WalBridge.drainQueue({ endpoint: this.state.serverEndpoint });
        syncedCount = res.syncedCount;
        errors = res.errors;
      } else {
        for (const item of await backend.getPending()) {
          try {
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 4000);
            const res = await fetch(`${this.state.serverEndpoint}/mutations`, {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ ...item, client_node: CLIENT_NODE }),
              signal: controller.signal
            });
            clearTimeout(timeoutId);

            if (res.ok) {
              await backend.markSynced([item.id]);
              syncedCount++;
            } else {
              await backend.recordFailure(item, `HTTP ${res.status}: ${res.statusText}`);
              errors++;
            }
          } catch (err: unknown) {
            const msg = err instanceof Error ? err.message : String(err);
            await backend.recordFailure(item, `Offline / unreachable: ${msg}`);
            errors++;
            // Remaining items would fail the same way while offline.
            break;
          }
        }
      }

      this.state.lastSyncTimestamp = Date.now();
      if (errors > 0 && syncedCount === 0) {
        this.state.lastError = `Sync failed for ${errors} mutations over NetBird`;
      }
    } finally {
      this.state.isSyncing = false;
      await this.refreshPendingCount();
    }

    return { syncedCount, errors };
  }

  public async clearSynced(): Promise<void> {
    await (await this.getBackend()).clearSynced();
    await this.refreshPendingCount();
  }
}

export const offlineWAL = new OfflineWAL();
