import { registerPlugin } from '@capacitor/core';

export interface FileEntry {
  name: string;
  path: string;
  isDirectory: boolean;
  size: number;
  lastModified: number;
  extension?: string;
  category: 'notes' | 'coursework' | 'music' | 'system' | 'other';
  // Music-specific metadata
  trackArtist?: string;
  trackAlbum?: string;
  playCount?: number;
  isLiked?: boolean;
  sponsorBlockClean?: boolean;
  // Coursework-specific metadata
  courseCode?: string;
  thesisFlag?: boolean;
  biberVerified?: boolean;
  latexCompiled?: boolean;
}

export interface StoragePermissionStatus {
  granted: boolean;
  canManageExternalStorage: boolean;
  message: string;
}

export interface ListSystemsOptions {
  subpath?: string;
}

export interface ReadFileOptions {
  path: string;
  encoding?: 'utf8' | 'base64';
}

export interface WriteFileOptions {
  path: string;
  content: string;
  encoding?: 'utf8' | 'base64';
}

export interface DeleteFileOptions {
  path: string;
}

export interface StatOptions {
  path: string;
}

export interface OpenPdfOptions {
  path: string;
}

export interface PlayAudioOptions {
  path: string;
}

export interface CreateDirectoryOptions {
  path: string;
}

export interface SystemsOverview {
  notesCount: number;
  courseworkCount: number;
  musicCount: number;
  rootPath: string;
}

export interface StorageBridgePlugin {
  checkPermissions(): Promise<StoragePermissionStatus>;
  requestPermissions(): Promise<StoragePermissionStatus>;
  listSystems(options?: ListSystemsOptions): Promise<{ files: FileEntry[]; rootPath: string }>;
  readFile(options: ReadFileOptions): Promise<{ content: string; encoding: string }>;
  writeFile(options: WriteFileOptions): Promise<{ success: boolean; bytesWritten: number }>;
  deleteFile(options: DeleteFileOptions): Promise<{ success: boolean }>;
  stat(options: StatOptions): Promise<FileEntry>;
  openPdf(options: OpenPdfOptions): Promise<{ opened: boolean; path: string }>;
  playAudio(options: PlayAudioOptions): Promise<{ played: boolean; path: string }>;
  createDirectory(options: CreateDirectoryOptions): Promise<{ success: boolean; path: string }>;
  getSystemsOverview(): Promise<SystemsOverview>;
}

export const StorageBridge = registerPlugin<StorageBridgePlugin>('StorageBridge', {
  web: () => import('./storage-bridge-web').then(m => new m.StorageBridgeWeb())
});
