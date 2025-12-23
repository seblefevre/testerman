import React, { useContext, useEffect, useState } from 'react';
import { Box, Typography, TextField, IconButton, Button, Grid, Paper } from '@mui/material';
import { AppContext } from '../context/AppContext';
import DeleteIcon from '@mui/icons-material/Delete';
import AddCircleOutlineIcon from '@mui/icons-material/AddCircleOutline';

interface Parameter {
    name: string;
    default: string;
    type: string;
    description: string;
}

interface MetadataState {
    description: string;
    prerequisites: string;
    api: string;
    parameters: Parameter[];
}

// Helper to reconstruct the XML string from the state object
const buildXmlFromState = (state: MetadataState): string => {
    const paramsXml = state.parameters.map(p => 
        `    <parameter name="${p.name}" default="${p.default}" type="${p.type}"><![CDATA[${p.description}]]></parameter>`
    ).join('\n');

    // A bit of a hack to keep the XML formatting clean
    const paramsContainer = state.parameters.length > 0 
        ? `\n${paramsXml}\n  ` 
        : '';

    return `<metadata version="1.0">
  <description>${state.description}</description>
  <prerequisites>${state.prerequisites}</prerequisites>
  <api>${state.api}</api>
  <parameters>${paramsContainer}</parameters>
</metadata>`;
};

export const MetadataEditor: React.FC = () => {
    const appContext = useContext(AppContext);
    const [localMeta, setLocalMeta] = useState<MetadataState | null>(null);

    // Effect to parse XML when the original metadata from context changes
    useEffect(() => {
        if (appContext?.metadataContent) {
            try {
                const parser = new DOMParser();
                const xmlDoc = parser.parseFromString(appContext.metadataContent, "text/xml");
                
                const description = xmlDoc.getElementsByTagName('description')[0]?.textContent || '';
                const prerequisites = xmlDoc.getElementsByTagName('prerequisites')[0]?.textContent || '';
                const api = xmlDoc.getElementsByTagName('api')[0]?.textContent || '';
                
                const paramNodes = Array.from(xmlDoc.getElementsByTagName('parameter'));
                const parameters: Parameter[] = paramNodes.map(p => ({
                    name: p.getAttribute('name') || '',
                    default: p.getAttribute('default') || '',
                    type: p.getAttribute('type') || '',
                    description: p.textContent || '',
                }));

                setLocalMeta({ description, prerequisites, api, parameters });
            } catch (e) {
                console.error("Failed to parse metadata XML", e);
                setLocalMeta(null);
            }
        } else {
            setLocalMeta(null);
        }
    }, [appContext?.originalMetadata]);

    // Effect to update global context when local metadata state changes
    /*
    useEffect(() => {
        if (!localMeta || !appContext) return;

        const newXmlString = buildXmlFromState(localMeta);
        
        // Avoid unnecessary updates if the content hasn't actually changed
        if (newXmlString !== appContext.metadataContent) {
            appContext.setMetadataContent(newXmlString);
            const isNowDirty = appContext.codeContent !== appContext.originalCode || newXmlString !== appContext.originalMetadata;
            appContext.setIsDirty(isNowDirty);
        }

    }, [localMeta]);
    */


    if (!appContext?.metadataContent || !localMeta) {
        return (
            <Box sx={{ p: 2 }}>
                <Typography variant="body2">No metadata available for this file.</Typography>
            </Box>
        );
    }

    const handleDescriptionChange = (event: React.ChangeEvent<HTMLInputElement>) => {
        setLocalMeta(prev => prev ? { ...prev, description: event.target.value } : null);
    };

    const handleParameterChange = (index: number, field: keyof Parameter, value: string) => {
        setLocalMeta(prev => {
            if (!prev) return null;
            const newParams = [...prev.parameters];
            newParams[index] = { ...newParams[index], [field]: value };
            return { ...prev, parameters: newParams };
        });
    };

    const addParameter = () => {
        setLocalMeta(prev => {
            if (!prev) return null;
            const newParams = [...prev.parameters, { name: 'NEW_PARAM', default: '', type: 'string', description: '' }];
            return { ...prev, parameters: newParams };
        });
    };

    const deleteParameter = (index: number) => {
        setLocalMeta(prev => {
            if (!prev) return null;
            const newParams = prev.parameters.filter((_, i) => i !== index);
            return { ...prev, parameters: newParams };
        });
    };

    const renderRow = (label: string, control: React.ReactNode, index: number) => (
        <Grid container spacing={2} alignItems="center" sx={{ py: 1.5, px: 2, bgcolor: index % 2 ? 'action.hover' : 'transparent' }}>
            <Grid item xs={4}>
                <Typography variant="body2" sx={{ fontWeight: 'bold' }}>{label}</Typography>
            </Grid>
            <Grid item xs={8}>
                {control}
            </Grid>
        </Grid>
    );

    return (
        <Box sx={{ height: '100%', overflowY: 'auto' }}>
            <Box sx={{ p: 2 }}>
                <Typography variant="overline">Description</Typography>
                <TextField
                    variant="outlined"
                    fullWidth
                    multiline
                    rows={4}
                    value={localMeta.description}
                    onChange={handleDescriptionChange}
                />
            </Box>
            <Box sx={{ p: 2 }}>
                <Typography variant="overline">Parameters</Typography>
                <Paper variant="outlined">
                    {localMeta.parameters.map((param, index) => (
                        <Box key={index} sx={{ position: 'relative', '&:hover .delete-button': { opacity: 1 } }}>
                            <Box sx={{ py: 1.5, px: 2, bgcolor: index % 2 ? 'action.hover' : 'transparent' }}>
                                <TextField label="Name" fullWidth variant="standard" value={param.name} onChange={(e) => handleParameterChange(index, 'name', e.target.value)} sx={{ mb: 1.5 }} />
                                <TextField label="Type" fullWidth variant="standard" value={param.type} onChange={(e) => handleParameterChange(index, 'type', e.target.value)} sx={{ mb: 1.5 }} />
                                <TextField label="Default" fullWidth variant="standard" value={param.default} onChange={(e) => handleParameterChange(index, 'default', e.target.value)} sx={{ mb: 1.5 }} />
                                <TextField label="Description" fullWidth multiline rows={2} variant="standard" value={param.description} onChange={(e) => handleParameterChange(index, 'description', e.target.value)} />
                            </Box>
                            <IconButton
                                className="delete-button"
                                onClick={() => deleteParameter(index)}
                                sx={{ position: 'absolute', top: 4, right: 4, opacity: 0, transition: 'opacity 0.2s' }}
                            >
                                <DeleteIcon />
                            </IconButton>
                        </Box>
                    ))}
                    <Button startIcon={<AddCircleOutlineIcon />} onClick={addParameter} sx={{ m: 2 }}>
                        Add Parameter
                    </Button>
                </Paper>
            </Box>
        </Box>
    );
};
