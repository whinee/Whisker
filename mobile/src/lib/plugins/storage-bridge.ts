import { registerPlugin } from '@capacitor/core';

export interface FileEntry {
  name: string;
  path: string;
  isDirectory: boolean;
  size: number;
  lastModified: number;
  extension?: string;
  category: 'notes' | 'coursework' | 'music' | 'system' | 'other';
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

export interface StorageBridgePlugin {
  checkPermissions(): Promise<StoragePermissionStatus>;
  requestPermissions(): Promise<StoragePermissionStatus>;
  listSystems(options?: ListSystemsOptions): Promise<{ files: FileEntry[]; rootPath: string }>;
  readFile(options: ReadFileOptions): Promise<{ content: string; encoding: string }>;
  writeFile(options: WriteFileOptions): Promise<{ success: boolean; bytesWritten: number }>;
  deleteFile(options: DeleteFileOptions): Promise<{ success: boolean }>;
  stat(options: StatOptions): Promise<FileEntry>;
}

export const StorageBridge = registerPlugin<StorageBridgePlugin>('StorageBridge', {
  web: () => import('./storage-bridge-web').then(m => new m.StorageBridgeWeb())
});
