import { LDrawModel } from '../ldraw/LDrawDataModels';
import { parseLDraw } from '../ldraw/LDrawParser';

export interface SceneFile {
  filename: string;
  displayName: string;
  content?: string;
  path?: string;
}

export interface FolderStructure {
  type: 'folder' | 'file';
  name: string;
  path?: string;
  children?: FolderStructure[];
}

export interface SaveResult {
  success: boolean;
  message: string;
  filename: string;
  normalizedPath: string;
}

interface StoredBrowserScene {
  name: string;
  path: string;
  content: string;
}

const BROWSER_SCENES_STORAGE_KEY = 'ldraw-core-viewer:saved-scenes:v1';

function readBrowserScenes(): Record<string, StoredBrowserScene> {
  try {
    if (typeof window === 'undefined' || !window.localStorage) return {};
    const raw = window.localStorage.getItem(BROWSER_SCENES_STORAGE_KEY);
    if (!raw) return {};
    const parsed = JSON.parse(raw) as Record<string, StoredBrowserScene>;
    return parsed && typeof parsed === 'object' ? parsed : {};
  } catch {
    return {};
  }
}

function writeBrowserScene(path: string, name: string, content: string): void {
  try {
    if (typeof window === 'undefined' || !window.localStorage) return;
    const all = readBrowserScenes();
    all[path] = { name, path, content };
    window.localStorage.setItem(BROWSER_SCENES_STORAGE_KEY, JSON.stringify(all));
  } catch {
    // Ignore quota/security errors in restricted iframe contexts
  }
}

function mergeBrowserScenesIntoStructure(folderStructure: FolderStructure): FolderStructure {
  const stored = Object.values(readBrowserScenes());
  if (stored.length === 0) return folderStructure;

  const rootChildren: FolderStructure[] = folderStructure.children ? [...folderStructure.children] : [];
  const scenesFolderIdx = rootChildren.findIndex((c) => c.type === 'folder' && c.name === 'scenes');
  let scenesChildren: FolderStructure[] =
    scenesFolderIdx >= 0 && rootChildren[scenesFolderIdx].children
      ? [...rootChildren[scenesFolderIdx].children!]
      : [];

  for (const item of stored) {
    if (item.path.startsWith('scenes/') && item.path.indexOf('/', 7) === -1) {
      if (!scenesChildren.some((f) => f.path === item.path)) {
        scenesChildren.push({ type: 'file', name: item.name, path: item.path });
      }
    } else if (!item.path.includes('/')) {
      if (!rootChildren.some((f) => f.path === item.path)) {
        rootChildren.push({ type: 'file', name: item.name, path: item.path });
      }
    } else if (!scenesChildren.some((f) => f.path === item.path)) {
      scenesChildren.push({ type: 'file', name: item.name, path: item.path });
    }
  }

  if (scenesChildren.length > 0) {
    scenesChildren = scenesChildren.sort((a, b) => a.name.localeCompare(b.name));
    const updatedScenesFolder: FolderStructure = {
      type: 'folder',
      name: 'scenes',
      children: scenesChildren,
    };
    if (scenesFolderIdx >= 0) {
      rootChildren[scenesFolderIdx] = updatedScenesFolder;
    } else {
      rootChildren.push(updatedScenesFolder);
    }
  }

  return {
    ...folderStructure,
    children: rootChildren,
  };
}

export class SceneFileManager {
  /**
   * Persist an imported scene in browser storage so it appears in the picker and reloads cleanly
   */
  public static registerImportedBrowserScene(fileName: string, content: string): { path: string; name: string } {
    const cleanBase = fileName.split(/[\\/]/).pop() || 'imported.ldr';
    const finalName = /\.(ldr|dat)$/i.test(cleanBase) ? cleanBase : `${cleanBase}.ldr`;
    const fullPath = `scenes/${finalName}`;
    writeBrowserScene(fullPath, finalName, content);
    return { path: fullPath, name: finalName };
  }

  /**
   * Fetches the folder structure of available scene files
   */
  public static async getFolderStructure(): Promise<FolderStructure> {
    try {
      // Construct API URL with current origin to ensure correct port
      const apiUrl = new URL('/api/scenes', window.location.origin).href;
      
      const response = await fetch(apiUrl);
      if (!response.ok) {
        throw new Error('Failed to fetch scenes');
      }
      
      const folderStructure = await response.json() as FolderStructure;
      return mergeBrowserScenesIntoStructure(folderStructure);
    } catch (error) {
      console.error('Error fetching folder structure:', error);
      return {
        type: 'folder',
        name: 'public',
        children: []
      };
    }
  }

  /**
   * Fetches the list of available scene files (backward compatibility)
   */
  public static async getAvailableScenes(): Promise<SceneFile[]> {
    try {
      const folderStructure = await this.getFolderStructure();
      const sceneFiles: SceneFile[] = [];
      
      // Recursively extract files from folder structure
      const extractFiles = (node: FolderStructure, currentPath: string = '') => {
        if (node.type === 'file' && node.path) {
          sceneFiles.push({
            filename: node.path,
            displayName: node.name,
            path: node.path
          });
        } else if (node.type === 'folder' && node.children) {
          for (const child of node.children) {
            extractFiles(child, currentPath);
          }
        }
      };
      
      extractFiles(folderStructure);
      
      // Sort alphabetically by display name
      sceneFiles.sort((a, b) => a.displayName.localeCompare(b.displayName));
      
      return sceneFiles;
    } catch (error) {
      console.error('Error fetching scenes:', error);
      return [];
    }
  }
  
  /**
   * Loads a specific scene file by path
   */
  public static async loadScene(scenePath: string): Promise<{ content: string; model: LDrawModel }> {
    try {
      const baseUrl = window.location.origin;
      // Handle paths with or without scenes/ prefix
      const path = scenePath.includes('/') ? scenePath : `scenes/${scenePath}`;

      const stored = readBrowserScenes()[path];
      if (stored && typeof stored.content === 'string') {
        const model = parseLDraw(stored.content);
        return { content: stored.content, model };
      }

      const url = new URL(path.split('/').map(encodeURIComponent).join('/'), baseUrl).href;
      
      console.log(`Loading scene from ${url}`);
      
      const response = await fetch(url);
      if (!response.ok) {
        throw new Error(`Failed to load scene: ${response.statusText}`);
      }
      
      const content = await response.text();
      const model = parseLDraw(content);
      
      return { content, model };
    } catch (error) {
      console.error(`Error loading scene ${scenePath}:`, error);
      throw error;
    }
  }
  
  /**
   * Loads the default scene file
   */
  public static async loadDefaultScene(): Promise<{ content: string; model: LDrawModel }> {
    return this.loadScene('default.ldr');
  }
  
  /**
   * Saves a scene file with the given filename and content
   */
  public static async saveScene(fileName: string, content: string): Promise<string> {
    try {
      // Always put files in scenes folder if they don't have a path
      let fullPath = fileName;
      if (!fileName.includes('/')) {
        fullPath = `scenes/${fileName}`;
      }
      
      const basename = fullPath.slice(fullPath.lastIndexOf('/') + 1);
      const updatedContent = content.replace(
        /^([ \t]*0[ \t]+Name:[ \t]*)[^\r\n]*/im,
        (_, prefix: string) => prefix + basename
      );

      const response = await fetch(`/api/save`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          filename: fullPath,
          content: updatedContent
        })
      });
      
      if (!response.ok) {
        throw new Error(`Failed to save file: ${response.statusText}`);
      }

      if (typeof response.json === 'function') {
        const payload = await response.json().catch(() => null);
        if (payload && payload.storage === 'browser') {
          writeBrowserScene(fullPath, basename, updatedContent);
        }
      }
      
      return updatedContent;
    } catch (error) {
      console.error(`Error saving file ${fileName}:`, error);
      throw error;
    }
  }
  
  /**
   * Creates a new empty scene with the given name
   */
  public static createNewScene(fileName: string): { content: string; model: LDrawModel } {
    // Add .ldr extension if not provided
    const fileNameWithExt = fileName.toLowerCase().endsWith('.ldr') 
      ? fileName 
      : `${fileName}.ldr`;
    
    // Create new scene content with proper filename
    const newSceneContent = `0 New Model
0 Name: ${fileNameWithExt}
0 Author: LDraw User
`;
    
    return {
      content: newSceneContent,
      model: parseLDraw(newSceneContent)
    };
  }

  /**
   * Handles saving the current file, prompting for a filename if none exists
   * @param currentFileName Current filename (empty if new file)
   * @param content Content to save
   * @returns Result with success status and filename
   */
  public static async saveCurrentFile(currentFileName: string, content: string): Promise<SaveResult> {
    try {
      // If no filename yet, prompt for one
      let fileName = currentFileName;
      if (!fileName) {
        const promptResult = window.prompt('Save as:', 'new_model.ldr');
        if (!promptResult) {
          return { 
            success: false, 
            message: 'Save canceled', 
            filename: '', 
            normalizedPath: '' 
          };
        }
        
        fileName = promptResult;
        
        // Add .ldr extension if not provided
        if (!fileName.toLowerCase().endsWith('.ldr') && !fileName.toLowerCase().endsWith('.dat')) {
          fileName = `${fileName}.ldr`;
        }
      }
      
      await this.saveScene(fileName, content);
      
      // Calculate the normalized path for selection in the dropdown
      const normalizedPath = fileName.includes('/') ? fileName : `scenes/${fileName}`;
      
      return {
        success: true,
        message: `File saved as ${fileName}`,
        filename: fileName,
        normalizedPath
      };
    } catch (error) {
      return {
        success: false,
        message: `Error saving file: ${error instanceof Error ? error.message : String(error)}`,
        filename: currentFileName,
        normalizedPath: ''
      };
    }
  }

  /**
   * Handles saving as a new file, always prompting for a filename
   * @param currentFileName Current filename to suggest as default
   * @param content Content to save
   * @returns Result with success status and filename
   */
  public static async saveAsNewFile(currentFileName: string, content: string): Promise<SaveResult> {
    try {
      // Always prompt for filename with current name as default
      const promptResult = window.prompt('Save as:', currentFileName || 'new_model.ldr');
      if (!promptResult) {
        return {
          success: false,
          message: 'Save canceled',
          filename: currentFileName,
          normalizedPath: ''
        };
      }

      // Add .ldr extension if not provided
      const finalFileName = (!promptResult.toLowerCase().endsWith('.ldr') &&
                         !promptResult.toLowerCase().endsWith('.dat'))
        ? `${promptResult}.ldr`
        : promptResult;

      await this.saveScene(finalFileName, content);

      // Calculate the normalized path for selection in the dropdown
      const normalizedPath = finalFileName.includes('/') ? finalFileName : `scenes/${finalFileName}`;

      return {
        success: true,
        message: `File saved as ${finalFileName}`,
        filename: finalFileName,
        normalizedPath
      };
    } catch (error) {
      return {
        success: false,
        message: `Error saving file: ${error instanceof Error ? error.message : String(error)}`,
        filename: currentFileName,
        normalizedPath: ''
      };
    }
  }

}
