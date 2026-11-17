import { WebPlugin } from '@capacitor/core';
import type {
  StorageBridgePlugin,
  StoragePermissionStatus,
  ListSystemsOptions,
  ReadFileOptions,
  WriteFileOptions,
  DeleteFileOptions,
  StatOptions,
  FileEntry,
  OpenPdfOptions,
  PlayAudioOptions,
  CreateDirectoryOptions,
  SystemsOverview
} from './storage-bridge';

const ROOT_SYSTEMS_PATH = '/storage/emulated/0/systems';

interface VirtualFile {
  name: string;
  path: string;
  isDirectory: boolean;
  size: number;
  lastModified: number;
  content: string;
  category: 'notes' | 'coursework' | 'music' | 'system' | 'other';
  trackArtist?: string;
  trackAlbum?: string;
  playCount?: number;
  isLiked?: boolean;
  sponsorBlockClean?: boolean;
  courseCode?: string;
  thesisFlag?: boolean;
  biberVerified?: boolean;
  latexCompiled?: boolean;
}

export class StorageBridgeWeb extends WebPlugin implements StorageBridgePlugin {
  private files: Map<string, VirtualFile> = new Map();

  constructor() {
    super();
    this.initDefaultVirtualFiles();
  }

  private initDefaultVirtualFiles(): void {
    const defaultFiles: Array<VirtualFile> = [
      {
        name: 'P01d',
        path: `${ROOT_SYSTEMS_PATH}/P01d`,
        content: '',
        isDirectory: true,
        size: 0,
        lastModified: Date.now() - 86400000,
        category: 'notes'
      },
      {
        name: '16.81 File Naming Conventions.md',
        path: `${ROOT_SYSTEMS_PATH}/P01d/16.81 File Naming Conventions.md`,
        content: '# 16.81 File Naming Conventions\n\nCanonical Johnny Decimal system specification for Lyra Personal Systems.\n\n$$\\text{Score} = \\sum_{i=1}^{n} w_i \\cdot x_i$$\n\n- P01: Personal System\n- 00-09 Meta and Indexing\n- 10-19 Systems and Architecture\n- 20-29 Sysadmin and Hardware\n- 30-39 Education\n- 40-49 Hardware and Software\n',
        isDirectory: false,
        size: 284,
        lastModified: Date.now() - 3600000 * 5,
        category: 'notes'
      },
      {
        name: 'daily-notes-2026-11-18.md',
        path: `${ROOT_SYSTEMS_PATH}/P01d/daily-notes-2026-11-18.md`,
        content: '# Daily Note: 2026-11-18\n\nWhiskerMobile client active on `P01.21.205 tapas-aoi-neko`.\n\n## Priorities\n- [x] Offline SQLite Write-Ahead Log\n- [x] Native SAF / MANAGE_EXTERNAL_STORAGE bridge\n- [ ] Review 5-minute triage queue\n\n$$\\Delta E = mc^2$$\n',
        isDirectory: false,
        size: 242,
        lastModified: Date.now() - 1800000,
        category: 'notes'
      },
      {
        name: 'reading-log-autumn.md',
        path: `${ROOT_SYSTEMS_PATH}/P01d/reading-log-autumn.md`,
        content: '# Reading Log: Autumn 2026\n\nNotes on distributed consensus, hybrid vector retrieval, and Johnny Decimal taxonomies.\n\n$$k = 60, \\quad RRF(d) = \\sum_{r \\in R} \\frac{1}{k + r(d)}$$\n',
        isDirectory: false,
        size: 198,
        lastModified: Date.now() - 86400000 * 2,
        category: 'notes'
      },
      {
        name: '30-39 Education',
        path: `${ROOT_SYSTEMS_PATH}/30-39 Education`,
        content: '',
        isDirectory: true,
        size: 0,
        lastModified: Date.now() - 86400000 * 3,
        category: 'coursework'
      },
      {
        name: 'Thesis-Defense-Outline.pdf',
        path: `${ROOT_SYSTEMS_PATH}/30-39 Education/Thesis-Defense-Outline.pdf`,
        content: 'JVBERi0xLjQKJcTl8uXr... [Simulated XeLaTeX Coursework PDF — Defense Ready]',
        isDirectory: false,
        size: 1245180,
        lastModified: Date.now() - 7200000,
        category: 'coursework',
        courseCode: 'P01.31.10',
        thesisFlag: true,
        biberVerified: true,
        latexCompiled: true
      },
      {
        name: '31.10-Discrete-Math-Problem-Set-04.pdf',
        path: `${ROOT_SYSTEMS_PATH}/30-39 Education/31.10-Discrete-Math-Problem-Set-04.pdf`,
        content: 'JVBERi0xLjQKJcTl8uXr... [Simulated XeLaTeX Problem Set — Biber Verified]',
        isDirectory: false,
        size: 458920,
        lastModified: Date.now() - 86400000,
        category: 'coursework',
        courseCode: 'P01.31.10',
        thesisFlag: false,
        biberVerified: true,
        latexCompiled: true
      },
      {
        name: '32.05-Operating-Systems-Kernel-Lab.pdf',
        path: `${ROOT_SYSTEMS_PATH}/30-39 Education/32.05-Operating-Systems-Kernel-Lab.pdf`,
        content: 'JVBERi0xLjQKJcTl8uXr... [Simulated XeLaTeX Lab Report — Linux Scheduling]',
        isDirectory: false,
        size: 892340,
        lastModified: Date.now() - 86400000 * 4,
        category: 'coursework',
        courseCode: 'P01.32.05',
        thesisFlag: false,
        biberVerified: true,
        latexCompiled: true
      },
      {
        name: 'Music',
        path: `${ROOT_SYSTEMS_PATH}/Music`,
        content: '',
        isDirectory: true,
        size: 0,
        lastModified: Date.now() - 86400000 * 5,
        category: 'music'
      },
      {
        name: 'Kikagaku-Moyo-Tree-Smoke.flac',
        path: `${ROOT_SYSTEMS_PATH}/Music/Kikagaku-Moyo-Tree-Smoke.flac`,
        content: 'fLaC... [Simulated Binary FLAC 24-bit/48kHz Audio File >= 3 Plays Auto-Acquired]',
        isDirectory: false,
        size: 28415200,
        lastModified: Date.now() - 14400000,
        category: 'music',
        trackArtist: 'Kikagaku Moyo',
        trackAlbum: 'Masana Temples',
        playCount: 4,
        isLiked: false,
        sponsorBlockClean: true
      },
      {
        name: 'Ichiko-Aoba-Seabed-Eden.flac',
        path: `${ROOT_SYSTEMS_PATH}/Music/Ichiko-Aoba-Seabed-Eden.flac`,
        content: 'fLaC... [Simulated Binary FLAC 24-bit/96kHz Audio File Liked Auto-Acquired]',
        isDirectory: false,
        size: 34182900,
        lastModified: Date.now() - 86400000,
        category: 'music',
        trackArtist: 'Ichiko Aoba',
        trackAlbum: 'Windswept Adan',
        playCount: 7,
        isLiked: true,
        sponsorBlockClean: true
      },
      {
        name: 'Lamp-Yume-no-Kuni.flac',
        path: `${ROOT_SYSTEMS_PATH}/Music/Lamp-Yume-no-Kuni.flac`,
        content: 'fLaC... [Simulated Binary FLAC 24-bit/48kHz Audio File >= 3 Plays Auto-Acquired]',
        isDirectory: false,
        size: 22894100,
        lastModified: Date.now() - 86400000 * 2,
        category: 'music',
        trackArtist: 'Lamp',
        trackAlbum: 'For Lovers',
        playCount: 5,
        isLiked: true,
        sponsorBlockClean: true
      }
    ];

    for (const f of defaultFiles) {
      this.files.set(f.path, f);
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
          category: file.category,
          trackArtist: file.trackArtist,
          trackAlbum: file.trackAlbum,
          playCount: file.playCount,
          isLiked: file.isLiked,
          sponsorBlockClean: file.sponsorBlockClean,
          courseCode: file.courseCode,
          thesisFlag: file.thesisFlag,
          biberVerified: file.biberVerified,
          latexCompiled: file.latexCompiled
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
      category: file.category,
      trackArtist: file.trackArtist,
      trackAlbum: file.trackAlbum,
      playCount: file.playCount,
      isLiked: file.isLiked,
      sponsorBlockClean: file.sponsorBlockClean,
      courseCode: file.courseCode,
      thesisFlag: file.thesisFlag,
      biberVerified: file.biberVerified,
      latexCompiled: file.latexCompiled
    };
  }

  async openPdf(options: OpenPdfOptions): Promise<{ opened: boolean; path: string }> {
    const file = this.files.get(options.path);
    if (!file) throw new Error(`PDF not found: ${options.path}`);
    return { opened: true, path: options.path };
  }

  async playAudio(options: PlayAudioOptions): Promise<{ played: boolean; path: string }> {
    const file = this.files.get(options.path);
    if (!file) throw new Error(`Audio file not found: ${options.path}`);
    return { played: true, path: options.path };
  }

  async createDirectory(options: CreateDirectoryOptions): Promise<{ success: boolean; path: string }> {
    const name = options.path.split('/').filter(Boolean).pop() ?? 'folder';
    this.files.set(options.path, {
      name,
      path: options.path,
      isDirectory: true,
      size: 0,
      lastModified: Date.now(),
      content: '',
      category: 'system'
    });
    this.persist();
    return { success: true, path: options.path };
  }

  async getSystemsOverview(): Promise<SystemsOverview> {
    let notesCount = 0;
    let courseworkCount = 0;
    let musicCount = 0;

    for (const [path, file] of this.files.entries()) {
      if (file.isDirectory) continue;
      if (path.includes('/P01d/')) notesCount++;
      else if (path.includes('/30-39 Education/')) courseworkCount++;
      else if (path.includes('/Music/')) musicCount++;
    }

    return {
      notesCount,
      courseworkCount,
      musicCount,
      rootPath: ROOT_SYSTEMS_PATH
    };
  }
}
