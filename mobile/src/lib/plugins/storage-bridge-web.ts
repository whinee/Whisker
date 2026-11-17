import { WebPlugin } from '@capacitor/core';
import type { StorageBridgePlugin, StoragePermissionStatus, ListSystemsOptions, ReadFileOptions, WriteFileOptions, DeleteFileOptions, StatOptions, FileEntry } from './storage-bridge';

const ROOT_SYSTEMS_PATH = '/storage/emulated/0/systems';

interface VirtualFile {
  name: string;
  path: string;
  isDirectory: boolean;
  size: number;
  lastModified: number;
  content: string;
  category: 'notes' | 'coursework' | 'music' | 'system' | 'other';
}

export class StorageBridgeWeb extends WebPlugin implements StorageBridgePlugin {
  private files: Map<string, VirtualFile> = new Map();

  constructor() {
    super();
    this.initDefaultVirtualFiles();
  }

  private initDefaultVirtualFiles(): void {
    const defaultFiles: Array<{ path: string; content: string; isDirectory: boolean; category: 'notes' | 'coursework' | 'music' | 'system' | 'other' }> = [
      {
        path: `${ROOT_SYSTEMS_PATH}/P01d`,
        content: '',
        isDirectory: true,
        category: 'notes'
      },
      {
        path: `${ROOT_SYSTEMS_PATH}/P01d/16.81 File Naming Conventions.md`,
        content: '# 16.81 File Naming Conventions\n\nCanonical Johnny Decimal system specification for Lyra Personal Systems.\n\n$$\\text{Score} = \\sum_{i=1}^{n} w_i \\cdot x_i$$\n\n- P01: Personal System\n- 00-09 Meta and Indexing\n- 10-19 Systems and Architecture\n- 20-29 Sysadmin and Hardware\n- 30-39 Education\n- 40-49 Hardware and Software\n',
        isDirectory: false,
        category: 'notes'
      },
      {
        path: `${ROOT_SYSTEMS_PATH}/P01d/daily-notes-2026-11-18.md`,
        content: '# Daily Note: 2026-11-18\n\nWhiskerMobile client active on `P01.21.205 tapas-aoi-neko`.\n\n## Priorities\n- [x] Offline SQLite Write-Ahead Log\n- [x] Native SAF / MANAGE_EXTERNAL_STORAGE bridge\n- [ ] Review 5-minute triage queue\n\n$$\\Delta E = mc^2$$\n',
        isDirectory: false,
        category: 'notes'
      },
      {
        path: `${ROOT_SYSTEMS_PATH}/30-39 Education`,
        content: '',
        isDirectory: true,
        category: 'coursework'
      },
      {
        path: `${ROOT_SYSTEMS_PATH}/30-39 Education/Thesis-Defense-Outline.pdf`,
        content: 'JVBERi0xLjQKJcTl8uXr... [Simulated Binary PDF Coursework File]',
        isDirectory: false,
        category: 'coursework'
      },
      {
        path: `${ROOT_SYSTEMS_PATH}/Music`,
        content: '',
        isDirectory: true,
        category: 'music'
      },
      {
        path: `${ROOT_SYSTEMS_PATH}/Music/Kikagaku-Moyo-Tree-Smoke.flac`,
        content: 'fLaC... [Simulated Binary FLAC Audio File >= 3 Plays Auto-Downloader]',
        isDirectory: false,
        category: 'music'
      },
      {
        path: `${ROOT_SYSTEMS_PATH}/Music/Ichiko-Aoba-Seabed-Eden.flac`,
        content: 'fLaC... [Simulated Binary FLAC Audio File Liked Auto-Downloader]',
        isDirectory: false,
        category: 'music'
      }
    ];

    for (const f of defaultFiles) {
      const name = f.path.split('/').filter(Boolean).pop() ?? '';
      this.files.set(f.path, {
        name,
        path: f.path,
        isDirectory: f.isDirectory,
        size: f.content.length,
        lastModified: Date.now(),
        content: f.content,
        category: f.category
      });
    }

    try {
      const stored = localStorage.getItem('whisker_virtual_fs');
      if (stored) {
        const parsed = JSON.parse(stored);
        for (const item of parsed) {
          this.files.set(item.path, item);
        }
      }
    } catch {
      // LocalStorage access fallback
    }
  }

  private persist(): void {
    try {
      const array = Array.from(this.files.values());
      localStorage.setItem('whisker_virtual_fs', JSON.stringify(array));
    } catch {
      // Ignore in restricted environments
    }
  }

  async checkPermissions(): Promise<StoragePermissionStatus> {
    return {
      granted: true,
      canManageExternalStorage: true,
      message: 'Web fallback: MANAGE_EXTERNAL_STORAGE simulated'
    };
  }

  async requestPermissions(): Promise<StoragePermissionStatus> {
    return {
      granted: true,
      canManageExternalStorage: true,
      message: 'Web fallback: All permissions granted'
    };
  }

  async listSystems(options?: ListSystemsOptions): Promise<{ files: FileEntry[]; rootPath: string }> {
    const targetPath = options?.subpath ? `${ROOT_SYSTEMS_PATH}/${options.subpath.replace(/^\/+/, '')}` : ROOT_SYSTEMS_PATH;
    const result: FileEntry[] = [];

    for (const [path, file] of this.files.entries()) {
      if (path === targetPath) continue;
      const parent = path.substring(0, path.lastIndexOf('/'));
      if (parent === targetPath) {
        const ext = file.name.includes('.') ? file.name.split('.').pop() : undefined;
        result.push({
          name: file.name,
          path: file.path,
          isDirectory: file.isDirectory,
          size: file.size,
          lastModified: file.lastModified,
          extension: ext,
          category: file.category
        });
      }
    }

    result.sort((a, b) => {
      if (a.isDirectory && !b.isDirectory) return -1;
      if (!a.isDirectory && b.isDirectory) return 1;
      return a.name.localeCompare(b.name);
    });

    return {
      files: result,
      rootPath: targetPath
    };
  }

  async readFile(options: ReadFileOptions): Promise<{ content: string; encoding: string }> {
    const file = this.files.get(options.path);
    if (!file) {
      throw new Error(`File not found: ${options.path}`);
    }
    if (file.isDirectory) {
      throw new Error(`Path is a directory: ${options.path}`);
    }
    return {
      content: file.content,
      encoding: options.encoding ?? 'utf8'
    };
  }

  async writeFile(options: WriteFileOptions): Promise<{ success: boolean; bytesWritten: number }> {
    const name = options.path.split('/').filter(Boolean).pop() ?? 'file';
    let category: 'notes' | 'coursework' | 'music' | 'system' | 'other' = 'notes';
    if (options.path.includes('/Music/')) category = 'music';
    else if (options.path.includes('/30-39 Education/')) category = 'coursework';

    this.files.set(options.path, {
      name,
      path: options.path,
      isDirectory: false,
      size: options.content.length,
      lastModified: Date.now(),
      content: options.content,
      category
    });
    this.persist();

    return {
      success: true,
      bytesWritten: options.content.length
    };
  }

  async deleteFile(options: DeleteFileOptions): Promise<{ success: boolean }> {
    const deleted = this.files.delete(options.path);
    if (deleted) this.persist();
    return { success: deleted };
  }

  async stat(options: StatOptions): Promise<FileEntry> {
    const file = this.files.get(options.path);
    if (!file) {
      throw new Error(`Path does not exist: ${options.path}`);
    }
    return {
      name: file.name,
      path: file.path,
      isDirectory: file.isDirectory,
      size: file.size,
      lastModified: file.lastModified,
      extension: file.name.includes('.') ? file.name.split('.').pop() : undefined,
      category: file.category
    };
  }
}
