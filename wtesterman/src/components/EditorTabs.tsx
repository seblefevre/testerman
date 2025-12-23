import React, { useContext } from 'react';
import { Box, Tabs, Tab, IconButton } from '@mui/material';
import { AppContext } from '../context/AppContext';
import CloseIcon from '@mui/icons-material/Close';
import path from 'path-browserify';

export const EditorTabs: React.FC = () => {
    const appContext = useContext(AppContext);

    const handleTabChange = (event: React.SyntheticEvent, newValue: string) => {
        appContext?.setActiveFile(newValue);
    };

    const handleCloseTab = (event: React.MouseEvent, filePath: string) => {
        event.stopPropagation(); // Prevent the tab from being selected
        appContext?.closeFile(filePath);
    };

    return (
        <Box sx={{ borderBottom: 1, borderColor: 'divider', bgcolor: '#2d2d2d' }}>
            <Tabs
                value={appContext?.activeFile?.path || false}
                onChange={handleTabChange}
                variant="scrollable"
                scrollButtons="auto"
                aria-label="open file tabs"
            >
                {appContext?.openFiles.map((file) => (
                    <Tab
                        key={file.path}
                        value={file.path}
                        sx={{ textTransform: 'none', '& .Mui-selected': { opacity: 1 } }}
                        label={
                            <Box sx={{ display: 'flex', alignItems: 'center' }}>
                                <Typography sx={{ mr: 1, fontSize: '0.875rem' }}>
                                    {path.basename(file.path)}
                                </Typography>
                                <IconButton
                                    size="small"
                                    onClick={(e) => handleCloseTab(e, file.path)}
                                    sx={{
                                        opacity: 0.7,
                                        '&:hover': {
                                            opacity: 1,
                                            bgcolor: 'rgba(255, 255, 255, 0.1)'
                                        }
                                    }}
                                >
                                    <CloseIcon sx={{ fontSize: '1rem' }} />
                                </IconButton>
                            </Box>
                        }
                    />
                ))}
            </Tabs>
        </Box>
    );
};
