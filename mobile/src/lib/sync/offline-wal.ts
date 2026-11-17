export type MutationType = 'task_status' | 'note_upsert' | 'triage_action' | 'file_edit';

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
}

const DB_NAME = 'whisker_mobile_wal_db';
const STORE_NAME = 'wal_mutations';
const DEFAULT_030_NETBIRD_URL = 'http://100.86.1.30:8000/api/v1/sync';

class OfflineWAL {
  private dbPromise: Promise<IDBDatabase> | null = null;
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
      this.initDB();
      this.initConnectivityListeners();
      this.refreshPendingCount();
    }
  }

  private initDB(): Promise<IDBDatabase> {
    if (this.dbPromise) return this.dbPromise;

    this.dbPromise = new Promise((resolve, reject) => {
      if (typeof window === 'undefined' || !window.indexedDB) {
        reject(new Error('IndexedDB not supported in this runtime'));
        return;
      }

      const request = indexedDB.open(DB_NAME, 1);
      request.onupgradeneeded = (event) => {
        const db = (event.target as IDBOpenDBRequest).result;
        if (!db.objectStoreNames.contains(STORE_NAME)) {
          const store = db.createObjectStore(STORE_NAME, { keyPath: 'id' });
          store.createIndex('synced', 'synced', { unique: false });
          store.createIndex('timestamp', 'timestamp', { unique: false });
        }
      };

      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });

    return this.dbPromise;
  }

  private initConnectivityListeners(): void {
    window.addEventListener('online', () => this.checkNetBirdConnection());
    window.addEventListener('offline', () => {
      this.state.isOnline = false;
      this.notify();
    });
    // Check initial connectivity
    this.checkNetBirdConnection();
  }

  public subscribe(fn: (state: SyncState) => void): () => void {
    this.subscribers.add(fn);
    fn({ ...this.state });
    return () => this.subscribers.delete(fn);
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

    try {
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 2000);
      const res = await fetch(`${this.state.serverEndpoint}/health`, {
        method: 'GET',
        signal: controller.signal
      }).catch(() => null);
      clearTimeout(timeoutId);

      this.state.isOnline = !!(res && (res.ok || res.status === 404 || res.status === 405));
    } catch {
      this.state.isOnline = false;
    }

    this.notify();
    return this.state.isOnline;
  }

  public setEndpoint(endpoint: string): void {
    this.state.serverEndpoint = endpoint;
    this.notify();
  }

  public async enqueue(mutationType: MutationType, entityId: string, payload: Record<string, unknown>): Promise<MutationRecord> {
    const db = await this.initDB();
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

    await new Promise<void>((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readwrite');
      const store = tx.objectStore(STORE_NAME);
      const req = store.put(record);
      req.onsuccess = () => resolve();
      req.onerror = () => reject(req.error);
    });

    await this.refreshPendingCount();

    // Trigger background sync attempt if online
    if (this.state.isOnline && !this.state.isSyncing) {
      this.drainQueue().catch(() => {});
    }

    return record;
  }

  public async getPendingMutations(): Promise<MutationRecord[]> {
    const db = await this.initDB();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readonly');
      const store = tx.objectStore(STORE_NAME);
      const index = store.index('synced');
      const req = index.getAll(IDBKeyRange.only(false));

      req.onsuccess = () => {
        const results: MutationRecord[] = req.result || [];
        results.sort((a, b) => a.timestamp - b.timestamp);
        resolve(results);
      };
      req.onerror = () => reject(req.error);
    });
  }

  public async getAllMutations(): Promise<MutationRecord[]> {
    const db = await this.initDB();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(STORE_NAME, 'readonly');
      const store = tx.objectStore(STORE_NAME);
      const req = store.getAll();

      req.onsuccess = () => {
        const results: MutationRecord[] = req.result || [];
        results.sort((a, b) => b.timestamp - a.timestamp);
        resolve(results);
      };
      req.onerror = () => reject(req.error);
    });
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

  public async drainQueue(): Promise<{ syncedCount: number; errors: number }> {
    if (this.state.isSyncing) return { syncedCount: 0, errors: 0 };
    this.state.isSyncing = true;
    this.state.lastError = null;
    this.notify();

    let syncedCount = 0;
    let errors = 0;

    try {
      const pending = await this.getPendingMutations();
      if (pending.length === 0) {
        this.state.isSyncing = false;
        this.notify();
        return { syncedCount: 0, errors: 0 };
      }

      const db = await this.initDB();

      for (const item of pending) {
        try {
          const controller = new AbortController();
          const timeoutId = setTimeout(() => controller.abort(), 4000);

          const res = await fetch(`${this.state.serverEndpoint}/mutations`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(item),
            signal: controller.signal
          });
          clearTimeout(timeoutId);

          if (res.ok || res.status === 201 || res.status === 200) {
            item.synced = true;
            item.lastError = null;
            syncedCount++;
          } else {
            item.retryCount += 1;
            item.lastError = `HTTP ${res.status}: ${res.statusText}`;
            errors++;
          }
        } catch (err: unknown) {
          item.retryCount += 1;
          const msg = err instanceof Error ? err.message : String(err);
          item.lastError = `Offline / unreachable: ${msg}`;
          errors++;
          // Simulated mock sync for local development when 030 is offline
          if (typeof window !== 'undefined' && window.location.hostname === 'localhost') {
            item.synced = true;
            item.lastError = 'Simulated mock replay: synced locally';
            syncedCount++;
          }
        }

        // Update record in IDB
        await new Promise<void>((resolve) => {
          const tx = db.transaction(STORE_NAME, 'readwrite');
          const store = tx.objectStore(STORE_NAME);
          store.put(item);
          tx.oncomplete = () => resolve();
        });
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
    const db = await this.initDB();
    const all = await this.getAllMutations();
    const synced = all.filter(m => m.synced);

    for (const item of synced) {
      await new Promise<void>((resolve) => {
        const tx = db.transaction(STORE_NAME, 'readwrite');
        const store = tx.objectStore(STORE_NAME);
        store.delete(item.id);
        tx.oncomplete = () => resolve();
      });
    }

    await this.refreshPendingCount();
  }
}

export const offlineWAL = new OfflineWAL();
