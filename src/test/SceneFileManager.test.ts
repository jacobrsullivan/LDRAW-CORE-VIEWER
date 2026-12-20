import { vi, describe, it, expect, beforeEach, afterEach } from 'vitest';
import { SceneFileManager } from '../utils/SceneFileManager';
import { parseLDraw } from '../ldraw/LDrawParser';

// Mock the fetch API
const mockFetch = vi.fn();
global.fetch = mockFetch;

// Mock the parseLDraw function
vi.mock('../ldraw/LDrawParser', () => ({
  parseLDraw: vi.fn(content => ({
    name: 'Test Model',
    pieces: [],
    metadata: { source: content }
  }))
}));

describe('SceneFileManager', () => {
  beforeEach(() => {
    // Reset mocks before each test
    vi.clearAllMocks();
    mockFetch.mockClear();
    window.localStorage.clear();
  });

  afterEach(() => {
    vi.resetAllMocks();
    window.localStorage.clear();
  });

  describe('getAvailableScenes', () => {
    it('should return scenes from folder structure', async () => {
      // Setup mock response for fetch - now returns folder structure
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          type: 'folder',
          name: 'public',
          children: [
            {
              type: 'folder',
              name: 'scenes',
              children: [
                { type: 'file', name: 'file1.ldr', path: 'scenes/file1.ldr' },
                { type: 'file', name: 'file2.ldr', path: 'scenes/file2.ldr' },
                { type: 'file', name: 'file3.ldr', path: 'scenes/file3.ldr' }
              ]
            }
          ]
        })
      });

      const result = await SceneFileManager.getAvailableScenes();

      // Should have 3 files
      expect(result.length).toBe(3);

      // Check that paths are correct
      const filenames = result.map(scene => scene.filename);
      expect(filenames).toContain('scenes/file1.ldr');
      expect(filenames).toContain('scenes/file2.ldr');
      expect(filenames).toContain('scenes/file3.ldr');

      // Check display names
      const displayNames = result.map(scene => scene.displayName);
      expect(displayNames).toContain('file1.ldr');
      expect(displayNames).toContain('file2.ldr');
      expect(displayNames).toContain('file3.ldr');

      // Verify fetch was called with the correct URL
      expect(mockFetch).toHaveBeenCalledWith(expect.stringContaining('/api/scenes'));
    });

    it('should handle API errors gracefully', async () => {
      // Mock a failed API response
      mockFetch.mockResolvedValueOnce({
        ok: false,
        statusText: 'Internal Server Error'
      });

      const result = await SceneFileManager.getAvailableScenes();

      // Should return an empty array on failure
      expect(result).toEqual([]);
    });
  });

  describe('loadScene', () => {
    it('should load a scene with the correct path', async () => {
      const testContent = '0 Test Model\n1 4 0 0 0 1 0 0 0 1 0 0 0 1 3001.dat';

      // Setup mock response for fetch
      mockFetch.mockResolvedValueOnce({
        ok: true,
        text: async () => testContent
      });

      const result = await SceneFileManager.loadScene('test_file.ldr');

      // Check that the file content was returned
      expect(result.content).toBe(testContent);

      // Check that the parser was called with the content
      expect(parseLDraw).toHaveBeenCalledWith(testContent);

      // Verify fetch was called with the correct URL for a file without path
      expect(mockFetch).toHaveBeenCalledWith(expect.stringContaining('scenes/test_file.ldr'));
    });

    it('encodes URL delimiters in the actual scene filename', async () => {
      mockFetch.mockResolvedValueOnce({ ok: true, text: async () => '' });
      await SceneFileManager.loadScene('scenes/test #2? 50%.dat');
      expect(mockFetch).toHaveBeenCalledWith(expect.stringContaining('/scenes/test%20%232%3F%2050%25.dat'));
    });

    it('should handle files with full paths', async () => {
      const testContent = '0 Test Model\n1 4 0 0 0 1 0 0 0 1 0 0 0 1 3001.dat';

      // Setup mock response for fetch
      mockFetch.mockResolvedValueOnce({
        ok: true,
        text: async () => testContent
      });

      await SceneFileManager.loadScene('scenes/test_file.ldr');

      // Verify fetch was called with the full path URL
      expect(mockFetch).toHaveBeenCalledWith(expect.stringContaining('scenes/test_file.ldr'));
    });

    it('should throw an error when loading fails', async () => {
      // Mock a failed fetch response
      mockFetch.mockResolvedValueOnce({
        ok: false,
        statusText: 'Not Found'
      });

      // The call should throw an error
      await expect(SceneFileManager.loadScene('nonexistent.ldr')).rejects.toThrow('Failed to load scene: Not Found');
    });
  });

  describe('loadDefaultScene', () => {
    it('should load the default scene', async () => {
      const testContent = '0 Default Model\n1 4 0 0 0 1 0 0 0 1 0 0 0 1 3001.dat';

      // Setup mock response for fetch
      mockFetch.mockResolvedValueOnce({
        ok: true,
        text: async () => testContent
      });

      const result = await SceneFileManager.loadDefaultScene();

      // Check that the file content was returned
      expect(result.content).toBe(testContent);

      // Verify fetch was called with default.ldr
      expect(mockFetch).toHaveBeenCalledWith(expect.stringContaining('scenes/default.ldr'));
    });

    it('rejects a failed default read so the editor cannot bind generated text to the unread file', async () => {
      mockFetch.mockResolvedValueOnce({
        ok: false,
        statusText: 'Not Found'
      });

      await expect(SceneFileManager.loadDefaultScene()).rejects.toThrow('Failed to load scene: Not Found');
    });
  });

  describe('saveScene', () => {
    it('renames only the first Name metadata record and preserves literal filename characters', async () => {
      const source = '0 comment 0 Name: leave-me.ldr\r\n0 Name: old.ldr\n0 FILE part.ldr\n0 Name: part.ldr';
      mockFetch.mockResolvedValueOnce({ ok: true });
      const result = await SceneFileManager.saveScene('copy-$&.dat', source);
      expect(result).toBe(source.replace('old.ldr', () => 'copy-$&.dat'));
      expect(JSON.parse(mockFetch.mock.calls[0][1].body).content).toBe(result);
    });

    it('should save a file with the correct path and content', async () => {
      const content = '0 Test Model\n0 Name: old_name.ldr\n1 4 0 0 0 1 0 0 0 1 0 0 0 1 3001.dat';

      // Setup mock response for fetch
      mockFetch.mockResolvedValueOnce({
        ok: true
      });

      await SceneFileManager.saveScene('new_file.ldr', content);

      // Check that fetch was called with the correct URL and data
      expect(mockFetch).toHaveBeenCalledWith('/api/save', expect.objectContaining({
        method: 'POST',
        body: expect.any(String)
      }));

      // Parse the JSON body to check its content
      const bodyJson = JSON.parse(mockFetch.mock.calls[0][1].body);

      // Verify the filename is correct
      expect(bodyJson.filename).toBe('scenes/new_file.ldr');

      // Verify the content has updated Name field
      expect(bodyJson.content).toContain('0 Name: new_file.ldr');
    });

    it('should use full path when provided', async () => {
      const content = '0 Test Model\n0 Name: old_name.ldr\n1 4 0 0 0 1 0 0 0 1 0 0 0 1 3001.dat';

      // Setup mock response for fetch
      mockFetch.mockResolvedValueOnce({
        ok: true
      });

      await SceneFileManager.saveScene('custom/path/file.ldr', content);

      // Parse the JSON body
      const bodyJson = JSON.parse(mockFetch.mock.calls[0][1].body);

      // Verify the full path is preserved
      expect(bodyJson.filename).toBe('custom/path/file.ldr');

      // Verify the Name field only has the filename, not the path
      expect(bodyJson.content).toContain('0 Name: file.ldr');
    });

    it('should throw an error when save fails', async () => {
      // Mock a failed fetch response
      mockFetch.mockResolvedValueOnce({
        ok: false,
        statusText: 'Server Error'
      });

      // The call should throw an error
      await expect(SceneFileManager.saveScene('file.ldr', 'content')).rejects.toThrow('Failed to save file: Server Error');
    });
  });

  describe('createNewScene', () => {
    it('should create a new scene with the given filename', () => {
      const result = SceneFileManager.createNewScene('my_scene');

      // Should add .ldr extension if not provided
      expect(result.content).toContain('0 Name: my_scene.ldr');

      // Should create basic template content
      expect(result.content).toContain('0 New Model');
      expect(result.content).toContain('0 Author: LDraw User');

      // Should parse the content into a model
      expect(result.model).toBeDefined();
    });

    it('should keep the extension if already provided', () => {
      const result = SceneFileManager.createNewScene('my_scene.ldr');

      // Should not duplicate the extension
      expect(result.content).toContain('0 Name: my_scene.ldr');
      expect(result.content).not.toContain('0 Name: my_scene.ldr.ldr');
    });
  });

  describe('browser storage fallback (Vercel mode)', () => {
    it('persists saved scenes in localStorage when /api/save reports storage: browser and reloads them cleanly', async () => {
      const content = '0 Saved In Browser\n0 Name: starter.ldr\n1 4 0 0 0 1 0 0 0 1 0 0 0 1 3001.dat\n0 STEP';
      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({ success: true, filename: 'scenes/browser_car.ldr', storage: 'browser' }),
      });

      const saved = await SceneFileManager.saveScene('browser_car.ldr', content);
      expect(saved).toContain('0 Name: browser_car.ldr');
      expect(saved).toContain('0 STEP');

      mockFetch.mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          type: 'folder',
          name: 'public',
          children: [
            {
              type: 'folder',
              name: 'scenes',
              children: [{ type: 'file', name: 'default.ldr', path: 'scenes/default.ldr' }],
            },
          ],
        }),
      });

      const scenes = await SceneFileManager.getAvailableScenes();
      expect(scenes.map((s) => s.filename)).toContain('scenes/browser_car.ldr');

      const reloaded = await SceneFileManager.loadScene('scenes/browser_car.ldr');
      expect(reloaded.content).toBe(saved);
    });
  });
});
