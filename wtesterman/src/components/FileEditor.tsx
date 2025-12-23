import React, { useState, useEffect, useContext } from 'react';
import { Box, CircularProgress, Typography } from '@mui/material';
import Editor from '@monaco-editor/react';
import { AppContext } from '../context/AppContext';
import path from 'path-browserify';

const BFF_URL = 'http://localhost:3001';

interface FileData {
    code: string;
    metadata: string | null;
}

export const FileEditor: React.FC = () => {
    const [loading, setLoading] = useState<boolean>(false);
    const [error, setError] = useState<string | null>(null);
    const appContext = useContext(AppContext);

    useEffect(() => {
        if (appContext?.activeFile) {
            const fetchFileContent = async () => {
                setLoading(true);
                setError(null);
                try {
                    const response = await fetch(`${BFF_URL}/api/fs/read?path=${encodeURIComponent(appContext.activeFile!.path)}`);
                    if (!response.ok) {
                        throw new Error(`HTTP error! status: ${response.status}`);
                    }
                    const data: FileData = await response.json();
                    appContext.setOriginalCode(data.code);
                    appContext.setCodeContent(data.code);
                    appContext.setOriginalMetadata(data.metadata);
                    appContext.setMetadataContent(data.metadata);
                    appContext.setIsDirty(false);
                } catch (e: any) {
                    setError(`Failed to fetch file content: ${e.message}`);
                } finally {
                    setLoading(false);
                }
            };
            fetchFileContent();
        }
    }, [appContext?.activeFile]);

    const handleEditorChange = (value: string | undefined) => {
        const newCode = value || '';
        appContext?.setCodeContent(newCode);
        // For now, only the code is editable.
        const isDirty = newCode !== appContext?.originalCode;
        appContext?.setIsDirty(isDirty);
    };

    const getLanguage = (filePath: string | null): string => {
        if (!filePath) return 'plaintext';
        const extension = path.extname(filePath).toLowerCase();
        switch (extension) {
            case '.py':
            case '.ats': // Treat .ats as python for now
                return 'python';
            case '.log':
            case '.txt':
                return 'plaintext';
            case '.json':
                return 'json';
            case '.xml':
                return 'xml';
            case '.html':
                return 'html';
            case '.css':
                return 'css';
            case '.js':
                return 'javascript';
            case '.ts':
                return 'typescript';
            default:
                return 'plaintext';
        }
    };

    if (!appContext?.activeFile) {
        return (
            <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'center', height: '100%' }}>
                <Typography>Select a file from the browser to view it.</Typography>
            </Box>
        );
    }

    if (loading) {
        return <CircularProgress />;
    }
    
    if (error) {
        return <Typography color="error">{error}</Typography>;
    }

    return (
        <Editor
            height="100%"
            language={getLanguage(appContext.activeFile.path)}
            value={appContext.codeContent}
            onChange={handleEditorChange}
            theme="vs-dark"
            options={{
                selectOnLineNumbers: true,
            }}
        />
    );
};
