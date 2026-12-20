import React, { useCallback, useEffect, useLayoutEffect, useState, useRef } from 'react';
import MonacoEditor from '@monaco-editor/react';
import type * as Monaco from 'monaco-editor';
import { useModelStore, useModel, useActions, useSelection, useHasUnsavedChanges, useCurrentFileName } from '../state/useModelStore';
import { SceneFileManager, FolderStructure } from '../utils/SceneFileManager';
import { trackViewerEvent } from '../utils/analytics';
import { ConfirmationModal } from './modals/ConfirmationModal';
import { FileNameModal } from './modals/FileNameModal';

export const LDrawEditor: React.FC = () => {
  const model = useModel();
  const selection = useSelection();
  const actions = useActions();

  // Editor state hooks
  const hasUnsavedChanges = useHasUnsavedChanges();
  const currentFileName = useCurrentFileName();

  const source = useModelStore(state => state.source);
  const currentPath = useModelStore(state => state.currentFilePath);
  const needsParse = useModelStore(state => state.needsParse);
  const editorRef = useRef<Monaco.editor.IStandaloneCodeEditor | null>(null);
  const decorationsRef = useRef<string[]>([]);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  // Scene file management state
  const [folderStructure, setFolderStructure] = useState<FolderStructure>({ type: 'folder', name: 'public', children: [] });
  const requestedScene = useModelStore(state => state.pendingScenePath);
  const [loadNotice, setLoadNotice] = useState('');
  const [failedInitialPath, setFailedInitialPath] = useState<string | null>(null);
  const readSequence = useRef(0);
  const readRevision = useRef(0);
  const writing = useRef(false);
  const listSequence = useRef(0);
  const [parseError, setParseError] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);

  // Modal state for improved UX
  const [confirmationModal, setConfirmationModal] = useState<{
    isOpen: boolean;
    title: string;
    message: string;
    onSave: () => void;
    onDontSave: () => void;
    onCancel?: () => void;
  }>({
    isOpen: false,
    title: '',
    message: '',
    onSave: () => {},
    onDontSave: () => {}
  });

  // Helper function to render folder structure as flat optgroups
  const renderFolderOptions = (node: FolderStructure, parentPath: string = ''): React.ReactNode[] => {
    const options: React.ReactNode[] = [];

    if (!node.children) return options;

    // First, collect all files at this level
    const filesAtThisLevel: FolderStructure[] = [];
    const foldersAtThisLevel: FolderStructure[] = [];

    for (const child of node.children) {
      if (child.type === 'file') {
        filesAtThisLevel.push(child);
      } else if (child.type === 'folder') {
        foldersAtThisLevel.push(child);
      }
    }

    // Add files at root level (no optgroup)
    if (parentPath === '' && filesAtThisLevel.length > 0) {
      for (const file of filesAtThisLevel) {
        if (file.path) {
          options.push(
            <option key={file.path} value={file.path}>
              {file.name}
            </option>
          );
        }
      }
    }

    // Add folders as separate optgroups (flat, not nested)
    for (const folder of foldersAtThisLevel) {
      if (folder.children) {
        const folderLabel = parentPath ? `${parentPath}/${folder.name}` : folder.name;

        // Collect all files in this folder
        const filesInFolder = folder.children.filter(child => child.type === 'file');

        if (filesInFolder.length > 0) {
          options.push(
            <optgroup key={`${parentPath}/${folder.name}`} label={folderLabel}>
              {filesInFolder.map(file =>
                file.path ? (
                  <option key={file.path} value={file.path}>
                    {file.name}
                  </option>
                ) : null
              )}
            </optgroup>
          );
        }

        // Recursively handle subfolders as separate optgroups
        const subfolders = folder.children.filter(child => child.type === 'folder');
        for (const subfolder of subfolders) {
          if (subfolder.children) {
            const subOptions = renderFolderOptions(
              { type: 'folder', name: 'temp', children: [subfolder] },
              parentPath ? `${parentPath}/${folder.name}` : folder.name
            );
            options.push(...subOptions);
          }
        }
      }
    }

    return options;
  };

  const [fileNameModal, setFileNameModal] = useState<{
    isOpen: boolean;
    title: string;
    defaultValue: string;
    onConfirm: (fileName: string) => void;
  }>({
    isOpen: false,
    title: '',
    defaultValue: '',
    onConfirm: () => {}
  });

  // Selection highlighting effect
  useEffect(() => {
    if (!editorRef.current) return;

    const editor = editorRef.current;
    const monaco = (window as { monaco?: typeof Monaco }).monaco;

    if (!monaco) return;

    // Calculate which lines to highlight based on selection
    const linesToHighlight = model.pieces.flatMap(piece =>
      selection.has(piece.id) && piece.sourceLine !== undefined ? [piece.sourceLine] : []
    );

    // Create decorations for highlighted lines
    const newDecorations = linesToHighlight.map(lineNumber => ({
      range: new monaco.Range(lineNumber, 1, lineNumber, 1),
      options: {
        isWholeLine: true,
        className: 'selected-piece-line',
        marginClassName: 'selected-piece-margin'
      }
    }));

    // Apply decorations and store reference
    decorationsRef.current = editor.deltaDecorations(decorationsRef.current, newDecorations);

    console.log(`Updated editor highlighting for ${linesToHighlight.length} selected pieces`);
  }, [selection, model]);

  const loadScene = useCallback(async (path: string, starter = false) => {
    const request = ++readSequence.current;
    readRevision.current = useModelStore.getState().sourceRevision;
    actions.setPendingScene(path);
    setLoadNotice('');
    try {
      const file = await (starter ? SceneFileManager.loadDefaultScene() : SceneFileManager.loadScene(path));
      if (request !== readSequence.current) return;
      // An edit that finishes after a read begins still belongs to the open file.
      const current = useModelStore.getState();
      if (current.sourceRevision !== readRevision.current) {
        setLoadNotice(`Kept newer edits in ${current.currentFileName}. Select the other scene again to switch.`);
        return;
      }
      // A full buffer reset clears Undo and decorations even for identical text.
      // Keeping the model attached also lets pending Monaco highlights finish.
      editorRef.current?.getModel()?.setValue(file.content);
      decorationsRef.current = [];
      // Publish filename, original source, model and clean state in one store update.
      actions.loadModel(file.content, true, path, file.model);
      trackViewerEvent('scene_load', {
        scene_name: path,
        piece_count: String(file.model?.pieces?.length ?? 0),
        action_label: starter ? 'starter_boot' : 'scene_select',
      });
      setFailedInitialPath(null);
      setParseError(null);
    } catch (error) {
      if (request === readSequence.current) {
        if (!useModelStore.getState().currentFilePath) setFailedInitialPath(path);
        const reason = error instanceof Error ? error.message : String(error);
        setParseError(reason.startsWith('Failed to load scene:') ? reason : `Failed to load scene: ${reason}`);
      }
    } finally {
      if (request === readSequence.current) {
        actions.setPendingScene(null);
      }
    }
  }, [actions]);

  const refreshScenesList = useCallback(async () => {
    const request = ++listSequence.current;
    const structure = await SceneFileManager.getFolderStructure();
    if (request === listSequence.current) setFolderStructure(structure);
  }, []);

  useEffect(() => {
    const state = useModelStore.getState();
    if (!state.currentFilePath && !state.source && !state.model.pieces.length) {
      void loadScene('scenes/default.ldr', true);
    }
    void refreshScenesList();
    return () => {
      readSequence.current++;
      listSequence.current++;
      actions.setPendingScene(null);
    };
  }, [actions, loadScene, refreshScenesList]);

  useEffect(() => {
    if (!needsParse) return;
    const timer = window.setTimeout(() => {
      try {
        actions.parseEditedSource();
        setParseError(null);
      } catch (error) {
        setParseError(error instanceof Error ? error.message : String(error));
      }
    }, 2000);
    return () => window.clearTimeout(timer);
  }, [source, needsParse, actions]);

  const saveDocument = async (filename: string): Promise<boolean> => {
    if (failedInitialPath || useModelStore.getState().pendingScenePath !== null || writing.current) return false;
    const { source: content, sourceRevision } = useModelStore.getState();
    const request = readSequence.current;
    writing.current = true;
    setIsSaving(true);
    try {
      const savedContent = await SceneFileManager.saveScene(filename, content);
      if (readSequence.current !== request) return false;
      const path = filename.includes('/') ? filename : `scenes/${filename}`;
      setLoadNotice('');
      const unchanged = actions.finishSave(path, sourceRevision, savedContent);
      trackViewerEvent('scene_save', {
        scene_name: path,
        piece_count: String(useModelStore.getState().model?.pieces?.length ?? 0),
        action_label: 'save_scene',
      });
      void refreshScenesList();
      return unchanged;
    } catch (error) {
      if (request === readSequence.current) {
        alert(`Error saving file: ${error instanceof Error ? error.message : String(error)}`);
      }
      return false;
    } finally {
      writing.current = false;
      setIsSaving(false);
    }
  };

  const closeConfirmation = () => setConfirmationModal(prev => ({ ...prev, isOpen: false }));
  const handleSceneSelect = (path: string) => {
    if (!path) return;
    const state = useModelStore.getState();
    if (!state.hasUnsavedChanges || (state.pendingScenePath !== null && state.sourceRevision === readRevision.current)) {
      void loadScene(path);
      return;
    }
    setConfirmationModal({
      isOpen: true,
      title: 'Unsaved Changes',
      message: 'You have unsaved changes. Would you like to save before loading a different file?',
      onSave: async () => {
        closeConfirmation();
        if (await saveDocument(state.currentFilePath || state.currentFileName)) await loadScene(path);
      },
      onDontSave: () => { closeConfirmation(); void loadScene(path); },
      onCancel: closeConfirmation,
    });
  };

  const handleEditorChange = (value: string | undefined, event?: Monaco.editor.IModelContentChangedEvent) => {
    if (value !== undefined && !event?.isFlush && !failedInitialPath && useModelStore.getState().pendingScenePath === null) {
      actions.editSource(value);
    }
  };

  const filenameInvoker = useRef<HTMLButtonElement | null>(null);
  const cannotSave = isSaving || requestedScene !== null || failedInitialPath !== null;
  useLayoutEffect(() => {
    if (!fileNameModal.isOpen && !cannotSave && filenameInvoker.current) {
      if (document.activeElement === document.body) filenameInvoker.current.focus();
      filenameInvoker.current = null;
    }
  }, [fileNameModal.isOpen, cannotSave]);

  const handleSaveAs = (event: React.MouseEvent<HTMLButtonElement>) => {
    if (failedInitialPath || useModelStore.getState().pendingScenePath !== null || writing.current) return;
    filenameInvoker.current = event.currentTarget;
    setFileNameModal({
      isOpen: true, title: 'Save As', defaultValue: currentFileName || 'new_model.ldr',
      onConfirm: async filename => {
        setFileNameModal(prev => ({ ...prev, isOpen: false }));
        await saveDocument(/\.(ldr|dat)$/i.test(filename) ? filename : `${filename}.ldr`);
      },
    });
  };

  const handleSave = (event: React.MouseEvent<HTMLButtonElement>) => currentPath || currentFileName
    ? void saveDocument(currentPath || currentFileName)
    : handleSaveAs(event);
  const handleReloadCurrentFile = () => { if (currentPath) void loadScene(currentPath); };
  const handleImportClick = () => {
    if (cannotSave) return;
    fileInputRef.current?.click();
  };
  const handleImportFileChange = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    event.target.value = '';
    if (!file) return;
    try {
      const content = await file.text();
      const registered = SceneFileManager.registerImportedBrowserScene(file.name, content);
      trackViewerEvent('scene_import', {
        scene_name: registered.path,
        action_label: 'import_local_file',
      });
      await refreshScenesList();
      handleSceneSelect(registered.path);
    } catch (error) {
      setParseError(`Failed to import file: ${error instanceof Error ? error.message : String(error)}`);
    }
  };
  const handleDownloadCurrentFile = () => {
    if (cannotSave || !source) return;
    const downloadName = currentFileName || 'model.ldr';
    trackViewerEvent('scene_download', {
      scene_name: downloadName,
      piece_count: String(model?.pieces?.length ?? 0),
      action_label: 'download_ldr',
    });
    const blob = new Blob([source], { type: 'text/plain;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = downloadName;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };
  const selectedScene = requestedScene ?? currentPath;

  return (
    <div className="editor-container" style={{ display: 'flex', flexDirection: 'column', height: '100%', overflow: 'auto' }}>
      {/* Editor toolbar with scene management */}
      <div className="editor-toolbar" style={{
        padding: '8px',
        backgroundColor: '#f0f0f0',
        borderBottom: '1px solid #ddd',
        display: 'flex',
        gap: '8px'
      }}>
        <select
          value={selectedScene}
          onChange={(e) => handleSceneSelect(e.target.value)}
          style={{ flex: 1 }}
        >
          <option value="">Select a scene...</option>
          {renderFolderOptions(folderStructure)}
        </select>

        <button
          onClick={handleSave}
          disabled={cannotSave}
          style={{
            opacity: cannotSave ? 0.6 : 1,
            cursor: cannotSave ? 'not-allowed' : 'pointer'
          }}
        >
          {isSaving ? 'Saving...' : 'Save'}
        </button>

        <button
          onClick={handleSaveAs}
          disabled={cannotSave}
          style={{
            opacity: cannotSave ? 0.6 : 1,
            cursor: cannotSave ? 'not-allowed' : 'pointer'
          }}
        >
          Save As
        </button>

        <button
          onClick={handleReloadCurrentFile}
          disabled={cannotSave || !currentPath}
          style={{
            opacity: (!currentFileName || !selectedScene) ? 0.6 : 1,
            cursor: (!currentFileName || !selectedScene) ? 'not-allowed' : 'pointer'
          }}
        >
          Reload
        </button>

        <button
          onClick={handleImportClick}
          disabled={cannotSave}
          title="Import local .ldr or .dat file"
          style={{
            opacity: cannotSave ? 0.6 : 1,
            cursor: cannotSave ? 'not-allowed' : 'pointer'
          }}
        >
          Import
        </button>

        <button
          onClick={handleDownloadCurrentFile}
          disabled={cannotSave || !source}
          title="Download current LDraw file"
          style={{
            opacity: (cannotSave || !source) ? 0.6 : 1,
            cursor: (cannotSave || !source) ? 'not-allowed' : 'pointer'
          }}
        >
          Download
        </button>

        <input
          ref={fileInputRef}
          type="file"
          accept=".ldr,.dat,.txt"
          onChange={(e) => void handleImportFileChange(e)}
          style={{ display: 'none' }}
        />
      </div>

      {/* Current file name display */}
      {currentFileName && (
        <div style={{
          padding: '4px 8px',
          backgroundColor: '#e0e0e0',
          fontSize: '12px',
          borderBottom: '1px solid #ddd'
        }}>
          Current file: {currentFileName} {hasUnsavedChanges ? '*' : ''}
        </div>
      )}

      {loadNotice && <div role="status">{loadNotice}</div>}

      {/* Parse error display */}
      {parseError && (
        <div role="alert" style={{
          padding: '8px',
          backgroundColor: '#ffeeee',
          color: '#cc0000',
          borderBottom: '1px solid #ffcccc'
        }}>
          {failedInitialPath ? `${parseError} (${failedInitialPath}) ` : `Parse error: ${parseError}`}
          {failedInitialPath && (
            <button onClick={() => void loadScene(failedInitialPath)} disabled={requestedScene !== null}>
              Retry
            </button>
          )}
        </div>
      )}

      {/* Monaco editor with LDraw syntax highlighting */}
      <div style={{ flex: 1 }}>
        <MonacoEditor
          height="100%"
          defaultLanguage="ldraw"
          value={source}
          onChange={handleEditorChange}
          onMount={(editor) => {
            editorRef.current = editor;
            console.log('Monaco editor mounted for selection highlighting');
          }}
          options={{
            minimap: { enabled: false },
            scrollBeyondLastLine: false,
            automaticLayout: true,
            fontSize: 14,
            renderLineHighlight: 'all',
            lineNumbers: 'on',
            quickSuggestions: false,
            suggestOnTriggerCharacters: false,
            wordBasedSuggestions: "off",
            wordWrap: 'off',
            wordWrapColumn: 1000,
            stopRenderingLineAfter: -1,
            readOnly: requestedScene !== null || failedInitialPath !== null,
          }}
          beforeMount={(monaco) => {
            // Register LDraw language for syntax highlighting
            if (!monaco.languages.getLanguages().some(({ id }) => id === 'ldraw')) {
              monaco.languages.register({ id: 'ldraw' });
              monaco.languages.setMonarchTokensProvider('ldraw', {
                tokenizer: {
                  root: [
                    [/^0/, 'meta'],
                    [/^1/, 'keyword'],
                    [/^[2-5]/, 'number'],
                    [/\/\/.*$/, 'comment'],
                  ]
                }
              });

              monaco.editor.defineTheme('ldrawTheme', {
                base: 'vs',
                inherit: true,
                rules: [
                  { token: 'meta', foreground: '008800' },
                  { token: 'keyword', foreground: '0000ff' },
                  { token: 'number', foreground: '098658' },
                  { token: 'comment', foreground: '008000' }
                ],
                colors: {}
              });

              monaco.editor.setTheme('ldrawTheme');
            }
          }}
        />
      </div>

      {/* Modal components for improved UX */}
      <ConfirmationModal
        isOpen={confirmationModal.isOpen}
        title={confirmationModal.title}
        message={confirmationModal.message}
        onSave={confirmationModal.onSave}
        onDontSave={confirmationModal.onDontSave}
        onCancel={confirmationModal.onCancel || (() => setConfirmationModal(prev => ({ ...prev, isOpen: false })))}
      />

      <FileNameModal
        isOpen={fileNameModal.isOpen}
        title={fileNameModal.title}
        defaultValue={fileNameModal.defaultValue}
        placeholder="Enter filename (e.g., my_model.ldr)"
        onConfirm={fileNameModal.onConfirm}
        onCancel={() => setFileNameModal(prev => ({ ...prev, isOpen: false }))}
      />
    </div>
  );
};
