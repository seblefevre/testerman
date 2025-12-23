import React, { createContext, useState, ReactNode } from 'react';

export interface EditorFile {
    path: string;
    // We can add more properties later, like a temporary dirty state per file
}

interface AppContextType {
    // Tab management
    openFiles: EditorFile[];
    activeFile: EditorFile | null;
    openNewFile: (path: string) => void;
    setActiveFile: (path: string | null) => void;
    closeFile: (path: string) => void;
    
    // Content for the active file
    codeContent: string;
    setCodeContent: (content: string) => void;

    originalCode: string;
    setOriginalCode: (content: string) => void;

    metadataContent: string | null;
    setMetadataContent: (content: string | null) => void;

    originalMetadata: string | null;
    setOriginalMetadata: (content: string | null) => void;

    isDirty: boolean;
    setIsDirty: (dirty: boolean) => void;
}

export const AppContext = createContext<AppContextType | undefined>(undefined);

interface AppProviderProps {
    children: ReactNode;
}

export const AppProvider: React.FC<AppProviderProps> = ({ children }) => {
    // Tab management state
    const [openFiles, setOpenFiles] = useState<EditorFile[]>([]);
    const [activeFile, setActiveFileState] = useState<EditorFile | null>(null);

    // Active file content state
    const [codeContent, setCodeContent] = useState<string>('');
    const [originalCode, setOriginalCode] = useState<string>('');
    const [metadataContent, setMetadataContent] = useState<string | null>(null);
    const [originalMetadata, setOriginalMetadata] = useState<string | null>(null);
    const [isDirty, setIsDirty] = useState<boolean>(false);

    const resetContent = () => {
        setIsDirty(false);
        setCodeContent('');
        setOriginalCode('');
        setMetadataContent(null);
        setOriginalMetadata(null);
    };

    const openNewFile = (path: string) => {
        const existingFile = openFiles.find(f => f.path === path);
        if (existingFile) {
            setActiveFileState(existingFile);
        } else {
            const newFile = { path };
            setOpenFiles(prev => [...prev, newFile]);
            setActiveFileState(newFile);
        }
    };

    const setActiveFile = (path: string | null) => {
        if (path === null) {
            setActiveFileState(null);
            resetContent();
            return;
        }
        const file = openFiles.find(f => f.path === path);
        if (file) {
            setActiveFileState(file);
        }
    };

    const closeFile = (path: string) => {
        const fileToCloseIndex = openFiles.findIndex(f => f.path === path);
        if (fileToCloseIndex === -1) return;

        const newOpenFiles = openFiles.filter(f => f.path !== path);
        setOpenFiles(newOpenFiles);

        // If the closed file was the active one, decide which file to activate next
        if (activeFile?.path === path) {
            if (newOpenFiles.length === 0) {
                setActiveFile(null);
            } else {
                // Activate the previous tab, or the first one if the closed one was the first
                const newIndex = Math.max(0, fileToCloseIndex - 1);
                setActiveFile(newOpenFiles[newIndex].path);
            }
        }
    };

    return (
        <AppContext.Provider value={{ 
            openFiles, activeFile, openNewFile, setActiveFile, closeFile,
            codeContent, setCodeContent,
            originalCode, setOriginalCode,
            metadataContent, setMetadataContent,
            originalMetadata, setOriginalMetadata,
            isDirty, setIsDirty
        }}>
            {children}
        </AppContext.Provider>
    );
};
