/// <reference path="./types/xmlrpc.d.ts" />

import express from 'express';
import * as xmlrpc from 'xmlrpc';
// NOTE: zlib is temporarily disabled to debug a compression mismatch issue.
// import zlib from 'zlib';
// import { promisify } from 'util';

const app = express();
const port = process.env.PORT || 3001; // Port for the BFF server

// --- CORS Middleware (Manual) ---
app.use((req, res, next) => {
    res.header('Access-Control-Allow-Origin', '*'); // Allow any origin
    res.header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
    res.header('Access-Control-Allow-Headers', 'Origin, X-Requested-With, Content-Type, Accept');
    next();
});

// Must be before express.json()
app.options('*', (req, res) => {
    res.sendStatus(200);
});

app.use(express.json({ limit: '10mb' })); // Increase limit for potentially large files

// --- XML-RPC Client Setup ---
const xmlrpcClient = xmlrpc.createClient({ host: 'localhost', port: 8080, path: '/RPC2' });

// --- API Endpoints ---

app.get('/', (req, res) => {
  res.send('wtesterman-bff is running!');
});

app.get('/api/fs/list', (req, res) => {
  const path = req.query.path as string || '/';

  xmlrpcClient.methodCall('getDirectoryListing', [path], (error: any, value: any) => {
    if (error) {
      console.error(`XML-RPC Error for path ${path}:`, error);
      res.status(500).json({ error: 'Failed to communicate with Testerman server', details: error });
    } else {
      res.json(value);
    }
  });
});

app.get('/api/fs/read', (req, res) => {
    const path = req.query.path as string;

    if (!path) {
        return res.status(400).json({ error: 'File path is required' });
    }

    // Requesting uncompressed data.
    xmlrpcClient.methodCall('getFile', [path, false], (error: any, value: any) => {
        if (error) {
            console.error(`XML-RPC Error for getFile ${path}:`, error);
            return res.status(500).json({ error: 'Failed to communicate with Testerman server', details: error });
        }

        if (value === null || value === undefined) {
            return res.status(404).json({ error: 'File not found' });
        }
        
        try {
            const fileContent = Buffer.from(value, 'base64').toString('utf-8');

            const startMarker = '# __METADATA__BEGIN__';
            const endMarker = '# __METADATA__END__';

            const startIndex = fileContent.indexOf(startMarker);
            const endIndex = fileContent.indexOf(endMarker);

            if (path.endsWith('.ats') && startIndex !== -1 && endIndex !== -1) {
                const metadataWithMarkers = fileContent.substring(startIndex, endIndex + endMarker.length);
                const metadataLines = metadataWithMarkers.split('\n');
                
                // Remove the markers and the leading '# ' from each line of metadata
                const processedMetadata = metadataLines
                    .slice(1, -1) // Remove begin and end markers
                    .map(line => line.startsWith('# ') ? line.substring(2) : line)
                    .join('\n');

                const code = fileContent.substring(endIndex + endMarker.length).trimStart();
                
                res.json({ metadata: processedMetadata, code: code });

            } else {
                // Not an ATS file with metadata, return full content as code
                res.json({ metadata: null, code: fileContent });
            }
        } catch (e: any) {
            console.error(`File processing error for ${path}:`, e);
            // If something fails, send a valid JSON error response
            res.status(500).json({ error: 'Failed to process file on server', details: e.message });
        }
    });
});

app.post('/api/fs/write', async (req, res) => {
    const { path, code, metadata } = req.body;

    if (!path || code === undefined) {
        return res.status(400).json({ error: 'File path and code are required' });
    }

    try {
        let finalContent = '';
        if (metadata !== null && metadata !== undefined) {
            const startMarker = '# __METADATA__BEGIN__';
            const endMarker = '# __METADATA__END__';
            const metadataLines = metadata.split('\n').map((line: string) => `# ${line}`);
            const metadataBlock = `${startMarker}\n${metadataLines.join('\n')}\n${endMarker}`;
            finalContent = `${metadataBlock}\n\n${code}`;
        } else {
            finalContent = code;
        }

        const username = 'wtesterman';

        // WORKAROUND: The python server always expects a base64 encoded string.
        const encodedContent = Buffer.from(finalContent).toString('base64');

        // Sending uncompressed data, but manually base64 encoded.
        xmlrpcClient.methodCall('putFile', [encodedContent, path, false, username], (error: any, value: any) => {
            if (error) {
                console.error(`XML-RPC Error for putFile ${path}:`, error);
                return res.status(500).json({ error: 'Failed to write file to Testerman server', details: error });
            }
            res.status(200).json({ success: true, data: value });
        });
    } catch (e: any) {
        console.error(`Error processing file content for writing to ${path}:`, e);
        res.status(500).json({ error: 'Failed to process file for writing' });
    }
});


// TODO: Implement WebSocket proxy

app.listen(port, () => {
  console.log(`BFF server listening at http://localhost:${port}`);
});
