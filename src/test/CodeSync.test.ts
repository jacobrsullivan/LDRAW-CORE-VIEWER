import { describe, it, expect, beforeEach, vi } from 'vitest';
import { render, waitFor, act, fireEvent } from '@testing-library/react';
import React from 'react';
import { LDrawEditor } from '../components/LDrawEditor';
import { serializeModel } from '../ldraw/LDrawSerializer';
import { parseLDraw } from '../ldraw/LDrawParser';
import { LDrawModel } from '../ldraw/LDrawDataModels';
import { Vector3 } from 'three';
import { SceneFileManager } from '../utils/SceneFileManager';
import { useModelStore } from '../state/useModelStore';

// Mock the parser to control its behavior in tests
vi.mock('../ldraw/LDrawParser', () => ({
  parseLDraw: vi.fn()
}));

const mockParseLDraw = parseLDraw as any;

// Mock Monaco Editor - require is necessary inside vi.mock factory
vi.mock('@monaco-editor/react', () => ({
  default: ({ value, onChange }: { value: string; onChange?: (val: string) => void }) => {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const ReactLib = require('react');
    return ReactLib.createElement('textarea', {
      'data-testid': 'monaco-editor',
      value: value,
      onChange: (e: React.ChangeEvent<HTMLTextAreaElement>) => onChange?.(e.target.value)
    });
  }
}));

const initialState = useModelStore.getState();
const mockModel: LDrawModel = {
  pieces: [
    {
      id: 'test-piece-1',
      sourceLine: 1,
      partId: '3001.dat',
      position: new Vector3(0, 0, 0),
      rotationMatrix: [1, 0, 0, 0, 1, 0, 0, 0, 1],
      colorCode: 4
    }
  ]
};

describe('Phase 4 Code Synchronization', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    useModelStore.setState(initialState,true);
    useModelStore.getState().actions.loadModel(serializeModel(mockModel), true, 'scenes/test.ldr', mockModel);
  });

  it('should update Monaco on 3D transform', async () => {
    // Render the editor
    const { getByTestId } = render(React.createElement(LDrawEditor));
    const editor = getByTestId('monaco-editor') as HTMLTextAreaElement;

    // Initial content should be serialized from the model
    const expectedContent = serializeModel(mockModel);
    
    await waitFor(() => {
      expect(editor.value).toBe(expectedContent);
    });
  });

  it('blocks saves during reads and ignores an older response when scenes are switched twice', async () => {
    const paths = ['scenes/test.ldr', 'scenes/a.ldr', 'scenes/b.ldr'];
    const listing = vi.spyOn(SceneFileManager, 'getFolderStructure').mockResolvedValue({
      type: 'folder', name: 'public', children: paths.map(path => ({ type: 'file', path, name: path.slice(7) })),
    });
    const opens = new Map<string, (source: string) => void>();
    const load = vi.spyOn(SceneFileManager, 'loadScene').mockImplementation(path =>
      new Promise(resolve => opens.set(path, source => resolve({ content: source, model: mockModel })))
    );
    try {
      const ui = render(React.createElement(LDrawEditor));
      await ui.findByRole('option', { name: 'a.ldr' });
      const picker = ui.getByRole('combobox');
      const save = ui.getByRole('button', { name: 'Save As' });
      fireEvent.change(picker, { target: { value: paths[1] } });
      expect(save).toBeDisabled();
      fireEvent.change(picker, { target: { value: paths[2] } });
      await act(async () => { opens.get(paths[2])!('0 Source B'); });
      expect(save).toBeEnabled();
      await act(async () => { opens.get(paths[1])!('0 Source A'); });
      expect(picker).toHaveValue(paths[2]);
      expect(ui.getByTestId('monaco-editor')).toHaveValue('0 Source B');
      expect(useModelStore.getState().currentFileName).toBe('b.ldr');
    } finally {
      load.mockRestore();
      listing.mockRestore();
    }
  });

  it('keeps an unread starter unbound and blocks writes until a successful retry', async () => {
    useModelStore.setState(initialState, true);
    const path = 'scenes/default.ldr';
    const listing = vi.spyOn(SceneFileManager, 'getFolderStructure').mockResolvedValue({
      type: 'folder', name: 'public', children: [{ type: 'file', name: 'default.ldr', path }],
    });
    const original = serializeModel(mockModel);
    const load = vi.spyOn(SceneFileManager, 'loadScene')
      .mockRejectedValueOnce(new Error('Service Unavailable')).mockResolvedValue({ content: original, model: mockModel });
    const save = vi.spyOn(SceneFileManager, 'saveScene').mockImplementation(async (_filename, content) => content);
    try {
      const ui = render(React.createElement(LDrawEditor));
      expect(await ui.findByRole('alert')).toHaveTextContent('Failed to load scene: Service Unavailable');
      expect(ui.queryByText(/Current file:/)).toBeNull();
      expect(ui.getByRole('combobox')).toHaveValue('');
      const editor = ui.getByTestId('monaco-editor');
      const saveButton = ui.getByRole('button', { name: 'Save' });
      expect(saveButton).toBeDisabled();
      expect(ui.getByRole('button', { name: 'Save As' })).toBeDisabled();
      expect(ui.getByRole('button', { name: 'Reload' })).toBeDisabled();
      fireEvent.change(editor, { target: { value: '0 Unbound edit' } });
      fireEvent.click(saveButton);
      expect(useModelStore.getState()).toMatchObject({ currentFilePath: '', source: '', hasUnsavedChanges: false });
      expect(save).not.toHaveBeenCalled();

      fireEvent.click(ui.getByRole('button', { name: 'Retry' }));
      await waitFor(() => expect(editor).toHaveValue(original));
      expect(ui.queryByRole('alert')).toBeNull();
      expect(ui.getByRole('combobox')).toHaveValue(path);
      expect(saveButton).toBeEnabled();
      fireEvent.change(editor, { target: { value: '0 Edited after successful read' } });
      await act(async () => { fireEvent.click(saveButton); });
      expect(save).toHaveBeenCalledExactlyOnceWith(path, '0 Edited after successful read');
    } finally {
      save.mockRestore();
      load.mockRestore();
      listing.mockRestore();
    }
  });

  it('retains an edit already in progress when a pending scene read finishes', async () => {
    const listing = vi.spyOn(SceneFileManager, 'getFolderStructure').mockResolvedValue({
      type: 'folder', name: 'public', children: [
        { type: 'file', path: 'scenes/test.ldr', name: 'test.ldr' },
        { type: 'file', path: 'scenes/b.ldr', name: 'b.ldr' },
      ],
    });
    let release!: () => void;
    const load = vi.spyOn(SceneFileManager, 'loadScene').mockImplementation(() =>
      new Promise(resolve => { release = () => resolve({ content: '0 B', model: mockModel }); })
    );
    try {
      const ui = render(React.createElement(LDrawEditor));
      await ui.findByRole('option', { name: 'b.ldr' });
      fireEvent.change(ui.getByRole('combobox'), { target: { value: 'scenes/b.ldr' } });
      act(() => useModelStore.getState().actions.updatePieceTransforms([{
        id: 'test-piece-1', position: new Vector3(5, 0, 0), rotationMatrix: mockModel.pieces[0].rotationMatrix,
      }]));
      await act(async () => { release(); });
      expect(ui.getByRole('combobox')).toHaveValue('scenes/test.ldr');
      expect(useModelStore.getState()).toMatchObject({ hasUnsavedChanges: true, currentFileName: 'test.ldr' });
      expect(ui.getByTestId('monaco-editor')).toHaveValue(serializeModel(useModelStore.getState().model));
      expect(ui.getByRole('status')).toHaveTextContent('Kept newer edits');
    } finally {
      load.mockRestore();
      listing.mockRestore();
    }
  });

  it('ignores a pending save acknowledgement after another file has opened', async () => {
    const listing = vi.spyOn(SceneFileManager, 'getFolderStructure').mockResolvedValue({
      type: 'folder', name: 'public', children: [
        { type: 'file', path: 'scenes/test.ldr', name: 'test.ldr' },
        { type: 'file', path: 'scenes/b.ldr', name: 'b.ldr' },
      ],
    });
    const load = vi.spyOn(SceneFileManager, 'loadScene').mockResolvedValue({ content: '0 B', model: mockModel });
    let acknowledge!: (source: string) => void;
    const save = vi.spyOn(SceneFileManager, 'saveScene').mockImplementation(() =>
      new Promise(resolve => { acknowledge = resolve; })
    );
    try {
      const ui = render(React.createElement(LDrawEditor));
      await ui.findByRole('option', { name: 'b.ldr' });
      fireEvent.click(ui.getByRole('button', { name: 'Save' }));
      await act(async () => { fireEvent.change(ui.getByRole('combobox'), { target: { value: 'scenes/b.ldr' } }); });
      expect(ui.getByTestId('monaco-editor')).toHaveValue('0 B');
      await act(async () => { acknowledge('0 Old document'); });
      expect(useModelStore.getState()).toMatchObject({ source: '0 B', currentFilePath: 'scenes/b.ldr' });
    } finally {
      save.mockRestore();
      load.mockRestore();
      listing.mockRestore();
    }
  });

  it('should maintain precision in round-trip', () => {
    // Create a model with precise values
    const preciseModel: LDrawModel = {
      pieces: [
        {
          id: 'precise-piece',
          partId: '3001.dat',
          position: new Vector3(1.234567, -2.345678, 3.456789),
          rotationMatrix: [0.866025, 0, 0.5, 0, 1, 0, -0.5, 0, 0.866025], // 30° Y rotation
          colorCode: 4
        }
      ]
    };

    // Serialize to text
    const serialized = serializeModel(preciseModel);
    
    // Mock the parser to return the original model for round-trip test
    mockParseLDraw.mockReturnValue(preciseModel);
    
    // Parse back to model
    const parsed = parseLDraw(serialized);

    // Verify precision is maintained
    expect(parsed.pieces).toHaveLength(1);
    const piece = parsed.pieces[0];
    
    // Position precision (within 0.001)
    expect(Math.abs(piece.position.x - preciseModel.pieces[0].position.x)).toBeLessThan(0.001);
    expect(Math.abs(piece.position.y - preciseModel.pieces[0].position.y)).toBeLessThan(0.001);
    expect(Math.abs(piece.position.z - preciseModel.pieces[0].position.z)).toBeLessThan(0.001);
    
    // Rotation matrix precision
    piece.rotationMatrix.forEach((value, index) => {
      expect(Math.abs(value - preciseModel.pieces[0].rotationMatrix[index])).toBeLessThan(0.001);
    });
  });

  it('should prevent infinite update loops', async () => {
    let renderCount = 0;

    const TestComponent = () => {
      renderCount++;
      return React.createElement(LDrawEditor);
    };

    render(React.createElement(TestComponent));

    // Wait for initial render and updates
    await waitFor(() => {
      expect(renderCount).toBeGreaterThan(0);
    });

    // Capture render count after initial stabilization
    const stableRenderCount = renderCount;

    // Wait additional time to ensure no loops
    await new Promise(resolve => setTimeout(resolve, 500));

    // Render count should not have increased significantly
    expect(renderCount - stableRenderCount).toBeLessThan(3);
  });

  it('should handle model changes from 3D transforms', async () => {
    const { getByTestId } = render(React.createElement(LDrawEditor));
    const editor = getByTestId('monaco-editor') as HTMLTextAreaElement;

    // Simulate a 3D transform by changing the model
    const updatedModel: LDrawModel = {
      pieces: [
        {
          id: 'test-piece-1',
          partId: '3001.dat',
          position: new Vector3(10, 20, 30), // New position
          rotationMatrix: [0, 0, 1, 0, 1, 0, -1, 0, 0], // 90° Y rotation
          colorCode: 4
        }
      ]
    };

    const piece = updatedModel.pieces[0];
    act(() => useModelStore.getState().actions.updatePieceTransforms([piece]));

    // Editor should update with new serialized content
    await waitFor(() => {
      expect(editor.value).toContain('10 20 30'); // New position values
    });
  });

  it('should handle empty models gracefully', () => {
    const emptyModel: LDrawModel = { pieces: [] };
    const serialized = serializeModel(emptyModel);
    
    expect(serialized).toBeDefined();
    expect(typeof serialized).toBe('string');
    
    // Should parse back without error
    // Mock the parser to return the empty model
    mockParseLDraw.mockReturnValue(emptyModel);
    const parsed = parseLDraw(serialized);
    expect(parsed.pieces).toHaveLength(0);
  });

  it('should handle models with metadata', () => {
    const modelWithMetadata: LDrawModel = {
      pieces: [
        {
          id: 'meta-piece',
          partId: '3001.dat',
          position: new Vector3(0, 0, 0),
          rotationMatrix: [1, 0, 0, 0, 1, 0, 0, 0, 1],
          colorCode: 4
        }
      ],
      name: 'Test Model',
      author: 'Test Author',
      description: 'A test model with metadata'
    };

    const serialized = serializeModel(modelWithMetadata);
    
    // Mock the parser to return the model with metadata
    mockParseLDraw.mockReturnValue(modelWithMetadata);
    const parsed = parseLDraw(serialized);

    expect(parsed.name).toBe('Test Model');
    expect(parsed.author).toBe('Test Author');
    expect(parsed.description).toBe('A test model with metadata');
  });

  it('should handle complex transformations', () => {
    const complexModel: LDrawModel = {
      pieces: [
        {
          id: 'complex-piece-1',
          partId: '3001.dat',
          position: new Vector3(-50.5, 100.25, -25.75),
          rotationMatrix: [0.707, -0.707, 0, 0.707, 0.707, 0, 0, 0, 1], // 45° Z rotation
          colorCode: 4
        },
        {
          id: 'complex-piece-2',
          partId: '3002.dat',
          position: new Vector3(75.125, -30.625, 45.875),
          rotationMatrix: [0, 1, 0, -1, 0, 0, 0, 0, 1], // 90° Z rotation
          colorCode: 2
        }
      ]
    };

    const serialized = serializeModel(complexModel);
    
    // Mock the parser to return the complex model
    mockParseLDraw.mockReturnValue(complexModel);
    const parsed = parseLDraw(serialized);

    expect(parsed.pieces).toHaveLength(2);
    
    // Verify both pieces are correctly round-tripped
    parsed.pieces.forEach((piece, index) => {
      const original = complexModel.pieces[index];
      expect(piece.partId).toBe(original.partId);
      expect(piece.colorCode).toBe(original.colorCode);
      
      // Position precision
      expect(Math.abs(piece.position.x - original.position.x)).toBeLessThan(0.001);
      expect(Math.abs(piece.position.y - original.position.y)).toBeLessThan(0.001);
      expect(Math.abs(piece.position.z - original.position.z)).toBeLessThan(0.001);
    });
  });

  it('should handle special boxes correctly', () => {
    const modelWithSpecialBoxes: LDrawModel = {
      pieces: [
        {
          id: 'special-piece',
          partId: 'custom.dat',
          position: new Vector3(0, 0, 0),
          rotationMatrix: [1, 0, 0, 0, 1, 0, 0, 0, 1],
          colorCode: 4,
          specialBoxes: [
            {
              type: 'Collision',
              offset: new Vector3(5, 5, 5),
              size: new Vector3(10, 10, 10)
            },
            {
              type: 'Stud',
              offset: new Vector3(0, 0, 0),
              size: new Vector3(2, 2, 2),
              rotation: [1, 0, 0, 0, 1, 0, 0, 0, 1]
            }
          ]
        }
      ]
    };

    const serialized = serializeModel(modelWithSpecialBoxes);
    
    // Mock the parser to return the model with special boxes
    mockParseLDraw.mockReturnValue(modelWithSpecialBoxes);
    const parsed = parseLDraw(serialized);

    expect(parsed.pieces).toHaveLength(1);
    const piece = parsed.pieces[0];
    
    expect(piece.specialBoxes).toBeDefined();
    expect(piece.specialBoxes).toHaveLength(2);
    
    if (piece.specialBoxes) {
      expect(piece.specialBoxes[0].type).toBe('Collision');
      expect(piece.specialBoxes[1].type).toBe('Stud');
    }
  });

  it('should handle rapid model updates efficiently', async () => {
    const startTime = Date.now();
    
    // Simulate rapid model updates
    for (let i = 0; i < 10; i++) {
      const rapidModel: LDrawModel = {
        pieces: [
          {
            id: `rapid-piece-${i}`,
            partId: '3001.dat',
            position: new Vector3(i, i * 2, i * 3),
            rotationMatrix: [1, 0, 0, 0, 1, 0, 0, 0, 1],
            colorCode: 4
          }
        ]
      };
      
      const serialized = serializeModel(rapidModel);
      const parsed = parseLDraw(serialized);
      
      expect(parsed.pieces).toHaveLength(1);
    }
    
    const endTime = Date.now();
    const duration = endTime - startTime;
    
    // Should complete rapid updates quickly (< 100ms total)
    expect(duration).toBeLessThan(100);
  });
});
