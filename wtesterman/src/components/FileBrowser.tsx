import React, { useState, useEffect, useContext } from 'react';
import { List, ListItem, ListItemButton, ListItemIcon, ListItemText, Typography, CircularProgress, Box } from '@mui/material';
import { Folder, InsertDriveFile, ArrowUpward } from '@mui/icons-material';
import path from 'path-browserify';
import { AppContext } from '../context/AppContext';

// Define the structure of a file/dir entry from the BFF
interface FileEntry {
    name: string;
    type: 'directory' | 'ats' | 'py' | 'log' | 'campaign' | string; // Add other types as needed
}

const BFF_URL = 'http://localhost:3001';

export const FileBrowser: React.FC = () => {
    const [currentPath, setCurrentPath] = useState<string>('/');
    const [entries, setEntries] = useState<FileEntry[]>([]);
    const [loading, setLoading] = useState<boolean>(false);
    const [error, setError] = useState<string | null>(null);
    const appContext = useContext(AppContext);

    useEffect(() => {
        const fetchDirectory = async () => {
            setLoading(true);
            setError(null);
            try {
                const response = await fetch(`${BFF_URL}/api/fs/list?path=${encodeURIComponent(currentPath)}`);
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                const data: FileEntry[] = await response.json();
                
                // Sort entries: directories first, then files, all alphabetically
                data.sort((a, b) => {
                    if (a.type === 'directory' && b.type !== 'directory') return -1;
                    if (a.type !== 'directory' && b.type === 'directory') return 1;
                    return a.name.localeCompare(b.name);
                });

                setEntries(data);
            } catch (e: any) {
                setError(`Failed to fetch directory listing: ${e.message}`);
            } finally {
                setLoading(false);
            }
        };

        fetchDirectory();
    }, [currentPath]);

    const handleItemClick = (entry: FileEntry) => {
        const newPath = path.join(currentPath, entry.name);
        if (entry.type === 'directory') {
            setCurrentPath(newPath);
        } else {
            appContext?.openNewFile(newPath);
        }
    };

    const handleNavigateUp = () => {
        if (currentPath !== '/') {
            const parentPath = path.dirname(currentPath);
            setCurrentPath(parentPath);
        }
    };

    const getIcon = (type: string) => {
        switch (type) {
            case 'directory':
                return <Folder />;
            case 'ats':
            case 'campaign':
            case 'py':
            case 'log':
                return <InsertDriveFile />;
            default:
                return <InsertDriveFile />;
        }
    }

    if (loading) {
        return <CircularProgress />;
    }

    if (error) {
        return <Typography color="error">{error}</Typography>;
    }

    return (
        <Box>
            <Typography variant="overline" gutterBottom sx={{ p: 2, display: 'block' }}>Remote Repository</Typography>
            <List dense={true}>
                {currentPath !== '/' && (
                    <ListItem disablePadding>
                        <ListItemButton onClick={handleNavigateUp} sx={{ py: 0.25 }}>
                            <ListItemIcon sx={{ minWidth: '32px' }}>
                                <ArrowUpward sx={{ fontSize: '1.1rem' }} />
                            </ListItemIcon>
                            <ListItemText primaryTypographyProps={{ sx: { fontSize: '0.875rem' } }} primary=".." />
                        </ListItemButton>
                    </ListItem>
                )}
                {entries.map((entry) => (
                    <ListItem key={entry.name} disablePadding>
                        <ListItemButton onClick={() => handleItemClick(entry)} sx={{ py: 0.25 }}>
                            <ListItemIcon sx={{ minWidth: '32px' }}>
                                {getIcon(entry.type)}
                            </ListItemIcon>
                            <ListItemText primaryTypographyProps={{ sx: { fontSize: '0.875rem' } }} primary={entry.name} />
                        </ListItemButton>
                    </ListItem>
                ))}
            </List>
        </Box>
    );
};
