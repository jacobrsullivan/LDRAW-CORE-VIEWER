import { create } from 'zustand';
import { Vector3 } from 'three';
import { LDrawModel, LDrawPiece, RotationMatrix } from '../ldraw/LDrawDataModels';
import { patchPieceTransforms } from '../ldraw/LDrawSerializer';
import { parseLDraw } from '../ldraw/LDrawParser';
import { positionsEqual, transformsEqual } from '../three/LDrawTransforms';

export interface TransformUpdate {
  id: string;
  position: Vector3;
  rotationMatrix: RotationMatrix;
}

interface ModelStoreState {
  model: LDrawModel;
  source: string;
  sourceRevision: number;
  needsParse: boolean;
  currentFilePath: string;
  pendingScenePath: string | null;
  selectedIds: Set<string>;
  mousePosition: { x: number, y: number, z: number } | null;
  isNewFileLoaded: boolean;

  // Editor state
  hasUnsavedChanges: boolean;
  currentFileName: string;

  actions: AppActions;
}

interface AppActions {
    loadModel: (ldrawText: string, isNewFile?: boolean, path?: string, model?: LDrawModel) => void;
    setPendingScene: (path: string | null) => void;
    editSource: (source: string) => void;
    parseEditedSource: () => void;
    finishSave: (path: string, revision: number, savedSource: string) => boolean;
    setSelection: (ids: string[]) => void;
    toggleSelection: (id: string) => void;
    addToSelection: (ids: string[]) => void;
    clearSelection: () => void;
    updatePieceTransforms: (updates: TransformUpdate[]) => void;
    setMousePosition: (pos: { x: number, y: number, z: number } | null) => void;
    clearNewFileFlag: () => void;

    // Editor actions
    setHasUnsavedChanges: (hasChanges: boolean) => void;
    setCurrentFileName: (fileName: string) => void;
}

const initialModel: LDrawModel = { pieces: [] };

export const useModelStore = create<ModelStoreState>((set, get) => ({
  model: initialModel,
  source: '',
  sourceRevision: 0,
  needsParse: false,
  currentFilePath: '',
  pendingScenePath: null,
  selectedIds: new Set(),
  mousePosition: null,
  isNewFileLoaded: false,

  // Editor state initial values
  hasUnsavedChanges: false,
  currentFileName: '',

  actions: {
    loadModel: (ldrawText, isNewFile = false, path, parsedModel) => {
      try {
        const newModel = parsedModel ?? parseLDraw(ldrawText);
        set({
          model: newModel,
          source: ldrawText,
          sourceRevision: get().sourceRevision + 1,
          needsParse: false,
          ...(path === undefined ? {} : {
            currentFilePath: path, currentFileName: path.slice(path.lastIndexOf('/') + 1),
            hasUnsavedChanges: false,
          }),
          selectedIds: new Set(), // Clear selection on new load
          isNewFileLoaded: isNewFile, // Set flag for camera repositioning
        });
      } catch (error) {
        console.error("LDraw Parsing Error:", error);
      }
    },

    setPendingScene: (pendingScenePath) => set({ pendingScenePath }),

    editSource: (source) => set(state => state.source === source ? state : {
      source, sourceRevision: state.sourceRevision + 1, hasUnsavedChanges: true, needsParse: true,
    }),

    parseEditedSource: () => {
      const state = get();
      if (state.needsParse) {
        set({ model: parseLDraw(state.source), needsParse: false, selectedIds: new Set(), isNewFileLoaded: false });
      }
    },

    finishSave: (path, revision, savedSource) => {
      const state = get();
      const current = state.sourceRevision === revision;
      set({
        currentFileName: path.slice(path.lastIndexOf('/') + 1),
        currentFilePath: path,
        ...(current ? { source: savedSource, hasUnsavedChanges: false } : {}),
      });
      return current;
    },

    setSelection: (ids) => {
      set({ selectedIds: new Set(ids) });
    },

    toggleSelection: (id) => {
      set((state) => {
        const newSelection = new Set(state.selectedIds);
        if (newSelection.has(id)) {
          newSelection.delete(id);
        } else {
          newSelection.add(id);
        }
        return { selectedIds: newSelection };
      });
    },

    addToSelection: (ids) => {
      set((state) => {
        const newSelection = new Set(state.selectedIds);
        ids.forEach(id => newSelection.add(id));
        return { selectedIds: newSelection };
      });
    },

    clearSelection: () => {
      set({ selectedIds: new Set() });
    },

    updatePieceTransforms: (updates) => {
      const updatesMap = new Map(updates.map(u => [u.id, u]));

      set(state => {
        // IDs and line locations belong to the parsed version. A gesture from an
        // older viewport must never overwrite a pending editor change.
        if (state.needsParse) return state;
        const changed: LDrawPiece[] = [];
        const newPieces = state.model.pieces.map(piece => {
          const update = updatesMap.get(piece.id);
          if (!update || (positionsEqual(piece.position, update.position, 1e-9) &&
                          transformsEqual(piece.rotationMatrix, update.rotationMatrix, 1e-9))) {
            return piece;
          }
          const updated = {
            ...piece,
            position: update.position.clone(),
            rotationMatrix: [...update.rotationMatrix] as RotationMatrix,
          };
          changed.push(updated);
          return updated;
        });

        return changed.length > 0
          ? { model: { ...state.model, pieces: newPieces }, hasUnsavedChanges: true,
              source: patchPieceTransforms(state.source, changed), sourceRevision: state.sourceRevision + 1 }
          : state;
      });
    },

    setMousePosition: (pos) => {
      set({ mousePosition: pos });
    },

    clearNewFileFlag: () => {
      set({ isNewFileLoaded: false });
    },

    // Editor actions
    setHasUnsavedChanges: (hasChanges) => {
      set({ hasUnsavedChanges: hasChanges });
    },

    setCurrentFileName: (fileName) => {
      set({ currentFileName: fileName });
    },
  }
}));

// Helper hooks for optimized consumption in React
export const useModel = () => useModelStore((state) => state.model);
// Granular hook for components that only care about the pieces array
export const usePieces = () => useModelStore((state) => state.model.pieces);
export const useSelection = () => useModelStore((state) => state.selectedIds);
export const useMousePosition = () => useModelStore((state) => state.mousePosition);
export const useIsNewFileLoaded = () => useModelStore((state) => state.isNewFileLoaded);
// Editor state hooks
export const useHasUnsavedChanges = () => useModelStore((state) => state.hasUnsavedChanges);
export const useCurrentFileName = () => useModelStore((state) => state.currentFileName);
// Accessing actions separately prevents re-renders when the model changes
export const useActions = () => useModelStore((state) => state.actions);

export const useSceneLoading = () => useModelStore(state => state.pendingScenePath !== null);
