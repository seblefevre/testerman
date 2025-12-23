import React, { useContext, useState } from 'react';
import { Box, AppBar, Toolbar, Typography, CssBaseline, Drawer, Button, Snackbar, Alert, ThemeProvider, createTheme, IconButton } from '@mui/material';
import { FileBrowser } from './components/FileBrowser';
import { FileEditor } from './components/FileEditor';
import { AppProvider, AppContext } from './context/AppContext';
import { MetadataEditor } from './components/MetadataViewer';
import { EditorTabs } from './components/EditorTabs';
import InfoIcon from '@mui/icons-material/Info';

const drawerWidth = 300;
const rightDrawerWidth = 400;
const BFF_URL = 'http://localhost:3001';

// Create a dark theme instance
const darkTheme = createTheme({
  palette: {
    mode: 'dark',
    primary: {
      main: '#90caf9',
    },
    secondary: {
      main: '#f48fb1',
    },
    background: {
      default: '#1e1e1e',
      paper: '#252526',
    },
  },
});

function AppContent() {
  const appContext = useContext(AppContext);
  const [snackbar, setSnackbar] = useState<{ open: boolean, message: string, severity: 'success' | 'error' } | null>(null);
  const [metadataOpen, setMetadataOpen] = useState(true);

  const handleSave = async () => {
    if (!appContext || !appContext.activeFile || !appContext.isDirty) {
      return;
    }

    try {
      const response = await fetch(`${BFF_URL}/api/fs/write`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          path: appContext.activeFile.path,
          code: appContext.codeContent,
          metadata: appContext.metadataContent,
        }),
      });

      if (!response.ok) {
        const errorData = await response.json();
        throw new Error(errorData.error || 'Failed to save file');
      }

      appContext.setOriginalCode(appContext.codeContent);
      appContext.setOriginalMetadata(appContext.metadataContent);
      appContext.setIsDirty(false);
      setSnackbar({ open: true, message: 'File saved successfully!', severity: 'success' });

    } catch (e: any) {
      setSnackbar({ open: true, message: `Save failed: ${e.message}`, severity: 'error' });
    }
  };

  const handleCloseSnackbar = () => {
    setSnackbar(null);
  };

  const toggleMetadataDrawer = () => {
    setMetadataOpen(!metadataOpen);
  };

  return (
    <Box sx={{ display: 'flex', height: '100vh' }}>
      <CssBaseline />
      <AppBar 
        position="fixed" 
        sx={{ 
          zIndex: (theme) => theme.zIndex.drawer + 1,
          bgcolor: '#3c3c3c' 
        }}
      >
        <Toolbar>
          <Typography variant="h6" noWrap component="div" sx={{ flexGrow: 1 }}>
            WTesterman
          </Typography>
          <Button 
            variant="contained" 
            color="primary"
            disabled={!appContext?.isDirty}
            onClick={handleSave}
            sx={{ mr: 2 }}
          >
            Save
          </Button>
          <IconButton
            color="inherit"
            aria-label="toggle metadata"
            onClick={toggleMetadataDrawer}
            disabled={!appContext?.metadataContent}
          >
            <InfoIcon />
          </IconButton>
        </Toolbar>
      </AppBar>
      <Drawer
        variant="permanent"
        sx={{
          width: drawerWidth,
          flexShrink: 0,
          [`& .MuiDrawer-paper`]: { width: drawerWidth, boxSizing: 'border-box', position: 'relative' },
        }}
      >
        <Toolbar />
        <Box sx={{ overflow: 'auto' }}>
          <FileBrowser />
        </Box>
      </Drawer>
      <Box component="main" sx={{ flexGrow: 1, display: 'flex', flexDirection: 'column', height: '100vh', overflow: 'hidden' }}>
        <Toolbar />
        <EditorTabs />
        <Box sx={{ flexGrow: 1, position: 'relative' }}>
          <FileEditor />
        </Box>
      </Box>
      <Drawer
        variant="persistent"
        anchor="right"
        open={metadataOpen && !!appContext?.metadataContent}
        sx={{
          width: rightDrawerWidth,
          flexShrink: 0,
          [`& .MuiDrawer-paper`]: { width: rightDrawerWidth, boxSizing: 'border-box', position: 'relative' },
        }}
      >
        <Toolbar />
        <MetadataEditor />
      </Drawer>
      {snackbar && (
        <Snackbar open={snackbar.open} autoHideDuration={6000} onClose={handleCloseSnackbar}>
          <Alert onClose={handleCloseSnackbar} severity={snackbar.severity} sx={{ width: '100%' }}>
            {snackbar.message}
          </Alert>
        </Snackbar>
      )}
    </Box>
  );
}


function App() {
  return (
    <ThemeProvider theme={darkTheme}>
      <AppProvider>
        <AppContent />
      </AppProvider>
    </ThemeProvider>
  );
}

export default App;

