#!/usr/bin/env python3
"""
testerman - Testerman Client CLI

Remote command-line client for interacting with Testerman server.
Users use this to submit tests, query results, and monitor execution.

Usage:
    testerman ats run <ats-file>              # Run an ATS file
    testerman ats info <ats-file>             # Get ATS file info (profile, metadata)
    testerman job list                        # List jobs
    testerman job status <job-id>             # Get job status
    testerman job watch <job-id>              # Watch job execution
    testerman job cancel <job-id>             # Cancel a job
    testerman server status                   # Get server status
    testerman config show                     # Show configuration
    testerman --version                       # Show version
    testerman --help                          # Show help

Configuration:
    ~/.testerman/config - Client configuration
    ~/.testerman/credentials - API tokens

Module: modernization/python3/cli/testerman.py
"""

import sys
import os
import json
import argparse
import configparser
import socket
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any
from urllib.parse import urlparse, urljoin


def _output(data: Any, use_json: bool, sort_keys: bool = False) -> None:
    """Print data as raw JSON (--json) or human-readable YAML (default).

    Falls back to indented JSON if PyYAML is not installed.
    """
    if use_json:
        print(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=sort_keys))
    else:
        try:
            import yaml
            print(yaml.dump(data, default_flow_style=False, allow_unicode=True,
                            sort_keys=sort_keys).rstrip())
        except ImportError:
            print(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=sort_keys))


# ============================================================================
# Configuration Management
# ============================================================================

class ConfigManager:
    """Manage testerman client configuration"""
    
    DEFAULT_CONFIG = {
        'server': {
            'url': 'http://localhost:8080',
            'timeout': '30',
            'api_version': 'v1',
        },
        'client': {
            'output_format': 'table',
            'log_level': 'info',
            'verbosity': '1',
        }
    }
    
    def __init__(self):
        """Initialize config manager"""
        self.config_dir = Path.home() / '.testerman'
        self.config_file = self.config_dir / 'config'
        self.config = configparser.ConfigParser()
        self.load()
    
    def load(self):
        """Load configuration from file"""
        if self.config_file.exists():
            self.config.read(str(self.config_file))
        else:
            # Use defaults
            for section, values in self.DEFAULT_CONFIG.items():
                self.config[section] = values
            self.save()
    
    def save(self):
        """Save configuration to file"""
        self.config_dir.mkdir(parents=True, exist_ok=True)
        with open(self.config_file, 'w') as f:
            self.config.write(f)
    
    def get(self, section: str, key: str, default=None):
        """Get configuration value"""
        try:
            return self.config.get(section, key, fallback=default)
        except:
            return default
    
    def set(self, section: str, key: str, value: str):
        """Set configuration value"""
        if section not in self.config:
            self.config[section] = {}
        self.config[section][key] = value
    
    def get_server_url(self) -> str:
        """Get server URL"""
        return self.get('server', 'url', 'http://localhost:8080')
    
    def get_timeout(self) -> int:
        """Get request timeout"""
        return int(self.get('client', 'timeout', '30'))
    
    def get_output_format(self) -> str:
        """Get output format"""
        return self.get('client', 'output_format', 'table')


# ============================================================================
# API Client
# ============================================================================

class ApiClient:
    """REST API client for Testerman server"""
    
    def __init__(self, base_url: str, timeout: int = 30):
        """Initialize API client"""
        self.base_url = base_url.rstrip('/')
        self.timeout = timeout
    
    def _url(self, endpoint: str) -> str:
        """Build full URL"""
        return f"{self.base_url}/testerman/run/v1{endpoint}"
    
    def submit_job(self, ats_source: str, name: str = None, 
                   parameters: Dict = None, selected_groups: List[str] = None,
                   ats_profile: str = None) -> Dict:
        """Submit a test job"""
        import urllib.request
        import urllib.error
        import uuid
        
        url = self._url('/jobs/schedule-ats')
        # Generate unique job ID
        job_id = str(uuid.uuid4())[:8]
        
        data = {
            'source': ats_source,
            'job_id': name or job_id,
            'username': 'cli',
            'groups': selected_groups or []
        }
        if parameters:
            data['session'] = [
                {'key': key, 'value': value}
                for key, value in parameters.items()
            ]
        if ats_profile:
            data['ats_profile'] = ats_profile
        
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(data).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST'
            )
            
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                return json.loads(response.read().decode('utf-8'))
        
        except urllib.error.HTTPError as e:
            try:
                error_data = json.loads(e.read().decode('utf-8'))
            except (ValueError, UnicodeDecodeError):
                error_data = {}
            detail = error_data.get('detail', error_data.get('message', str(e)))
            raise Exception(f"Server error: {detail}")
        except Exception as e:
            raise Exception(f"Failed to submit job: {e}")
    
    def list_jobs(self, status: str = None, limit: int = 20) -> List[Dict]:
        """List jobs"""
        import urllib.request
        import urllib.parse
        
        params = {'limit': str(limit)}
        if status:
            params['status'] = status
        
        query_string = urllib.parse.urlencode(params)
        url = f"{self._url('/jobs')}?{query_string}"
        
        try:
            with urllib.request.urlopen(url, timeout=self.timeout) as response:
                response_data = json.loads(response.read().decode('utf-8'))
                # Handle nested 'data' structure from REST API
                if 'data' in response_data and isinstance(response_data['data'], dict):
                    return response_data['data'].get('jobs', [])
                return response_data.get('jobs', [])
        except Exception as e:
            raise Exception(f"Failed to list jobs: {e}")
    
    def get_job_status(self, job_id: str) -> Dict:
        """Get job status"""
        import urllib.request
        
        url = self._url(f'/jobs/{job_id}')
        
        try:
            with urllib.request.urlopen(url, timeout=self.timeout) as response:
                return json.loads(response.read().decode('utf-8'))
        except Exception as e:
            raise Exception(f"Failed to get job status: {e}")
    
    def get_job_logs(self, job_id: str) -> str:
        """Get complete job logs"""
        import urllib.request
        
        url = self._url(f'/jobs/{job_id}/log')
        
        try:
            with urllib.request.urlopen(url, timeout=self.timeout) as response:
                response_data = json.loads(response.read().decode('utf-8'))
                # Handle nested 'data' structure from REST API
                if 'data' in response_data and isinstance(response_data['data'], dict):
                    return response_data['data'].get('log', '')
                return response_data.get('log', '')
        except Exception as e:
            raise Exception(f"Failed to get job logs: {e}")
    
    def cancel_job(self, job_id: str) -> Dict:
        """Cancel a job"""
        import urllib.request
        
        url = self._url(f'/jobs/{job_id}/cancel')
        
        try:
            req = urllib.request.Request(url, method='POST')
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                return json.loads(response.read().decode('utf-8'))
        except Exception as e:
            raise Exception(f"Failed to cancel job: {e}")
    
    def get_server_status(self) -> Dict:
        """Get server status"""
        import urllib.request
        
        url = self._url('/status')
        
        try:
            with urllib.request.urlopen(url, timeout=self.timeout) as response:
                return json.loads(response.read().decode('utf-8'))
        except Exception as e:
            raise Exception(f"Failed to get server status: {e}")
    
    def get_server_config(self, key: str = None) -> Dict:
        """Get server configuration"""
        import urllib.request
        
        if key:
            url = self._url(f'/config/{key}')
        else:
            url = self._url('/config')
        
        try:
            with urllib.request.urlopen(url, timeout=self.timeout) as response:
                return json.loads(response.read().decode('utf-8'))
        except Exception as e:
            raise Exception(f"Failed to get server config: {e}")
    
    def set_server_config(self, key: str, value: str) -> Dict:
        """Set server configuration"""
        import urllib.request
        
        url = self._url(f'/config/{key}')
        data = {'value': value}
        
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(data).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='PUT'
            )
            
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                return json.loads(response.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            error_data = json.loads(e.read().decode('utf-8'))
            raise Exception(f"Server error: {error_data.get('message', str(e))}")
        except Exception as e:
            raise Exception(f"Failed to set server config: {e}")
    
    def build_te(self, ats_source: str, ats_name: str, output_file: str,
                 ats_profile: str = None) -> Dict:
        """Build a Test Executable from ATS source"""
        import urllib.request
        import base64
        
        url = self._url('/jobs/build-te')
        
        data = {
            'source': ats_source,
            'job_id': ats_name,  # Server expects job_id, not name
        }
        if ats_profile:
            data['ats_profile'] = ats_profile
        
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(data).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST'
            )
            
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                response_data = json.loads(response.read().decode('utf-8'))
                
                # Handle nested 'data' structure from REST API
                if 'data' in response_data and isinstance(response_data['data'], dict):
                    data_section = response_data['data']
                    egg_content = data_section.get('egg_file')
                else:
                    egg_content = response_data.get('egg_file')
                
                # Egg file might be base64 encoded
                if egg_content:
                    if isinstance(egg_content, str):
                        # Assume base64 encoded
                        try:
                            egg_bytes = base64.b64decode(egg_content)
                        except:
                            egg_bytes = egg_content.encode('utf-8')
                    else:
                        egg_bytes = egg_content
                    
                    # Write egg file
                    with open(output_file, 'wb') as f:
                        f.write(egg_bytes)
                
                return response_data
        
        except urllib.error.HTTPError as e:
            try:
                error_data = json.loads(e.read().decode('utf-8'))
            except (ValueError, UnicodeDecodeError):
                error_data = {}
            detail = error_data.get('detail', error_data.get('message', str(e)))
            raise Exception(f"Server error: {detail}")
        except Exception as e:
            raise Exception(f"Failed to build TE: {e}")

    def ats_info(self, ats_source: str) -> Dict:
        """Get ATS file info (version, metadata) from server"""
        import urllib.request

        url = self._url('/jobs/info')
        data = {'source': ats_source}

        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(data).encode('utf-8'),
                headers={'Content-Type': 'application/json'},
                method='POST'
            )
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                return json.loads(response.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            try:
                error_data = json.loads(e.read().decode('utf-8'))
            except (ValueError, UnicodeDecodeError):
                error_data = {}
            detail = error_data.get('detail', error_data.get('message', str(e)))
            raise Exception(f"Server error: {detail}")
        except Exception as e:
            raise Exception(f"Failed to get ATS info: {e}")


# ============================================================================
# WebSocket Client
# ============================================================================

class WebSocketClient:
    """Simple WebSocket client for streaming logs"""
    
    def __init__(self, url: str, timeout: int = 30):
        """Initialize WebSocket client"""
        self.url = url
        self.timeout = timeout
        self.socket = None
    
    def connect(self):
        """Connect to WebSocket"""
        parsed = urlparse(self.url)
        
        # Handle ws:// vs http://
        if self.url.startswith('ws://'):
            port = parsed.port or 80
            is_secure = False
        elif self.url.startswith('wss://'):
            port = parsed.port or 443
            is_secure = True
        else:
            raise Exception("Invalid WebSocket URL")
        
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.settimeout(self.timeout)
            self.socket.connect((parsed.hostname, port))
            
            # Send WebSocket handshake
            path = parsed.path or '/'
            if parsed.query:
                path += f'?{parsed.query}'
            
            handshake = (
                f"GET {path} HTTP/1.1\r\n"
                f"Host: {parsed.hostname}:{port}\r\n"
                f"Upgrade: websocket\r\n"
                f"Connection: Upgrade\r\n"
                f"Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==\r\n"
                f"Sec-WebSocket-Version: 13\r\n"
                f"\r\n"
            )
            
            self.socket.sendall(handshake.encode('utf-8'))
            
            # Read response
            response = b''
            while b'\r\n\r\n' not in response:
                chunk = self.socket.recv(1024)
                if not chunk:
                    raise Exception("Connection closed during handshake")
                response += chunk
        
        except Exception as e:
            if self.socket:
                self.socket.close()
            raise Exception(f"Failed to connect to WebSocket: {e}")
    
    def receive_message(self) -> Optional[str]:
        """Receive a message from WebSocket"""
        try:
            if not self.socket:
                return None
            
            # Simple frame parsing (simplified for text messages)
            frame = b''
            
            # Read frame header
            header = self.socket.recv(2)
            if not header or len(header) < 2:
                return None
            
            opcode = header[0] & 0x0f
            has_mask = (header[1] & 0x80) != 0
            payload_len = header[1] & 0x7f
            
            # Read extended payload length if needed
            if payload_len == 126:
                ext_len = self.socket.recv(2)
                payload_len = (ext_len[0] << 8) | ext_len[1]
            elif payload_len == 127:
                ext_len = self.socket.recv(8)
                payload_len = 0
                for i in range(8):
                    payload_len = (payload_len << 8) | ext_len[i]
            
            # Read mask if present
            if has_mask:
                mask = self.socket.recv(4)
            
            # Read payload
            payload = b''
            while len(payload) < payload_len:
                chunk = self.socket.recv(min(1024, payload_len - len(payload)))
                if not chunk:
                    break
                payload += chunk
            
            # Unmask if needed
            if has_mask:
                unmasked = bytearray(payload)
                for i in range(len(unmasked)):
                    unmasked[i] ^= mask[i % 4]
                payload = bytes(unmasked)
            
            # Return as text
            return payload.decode('utf-8', errors='replace')
        
        except socket.timeout:
            return None
        except Exception as e:
            return None
    
    def close(self):
        """Close WebSocket connection"""
        if self.socket:
            try:
                self.socket.close()
            except:
                pass


# ============================================================================
# Output Formatters
# ============================================================================

class OutputFormatter:
    """Format output for different formats"""
    
    @staticmethod
    def format_table(headers: List[str], rows: List[List[str]]) -> str:
        """Format as ASCII table"""
        if not rows:
            return "No results."
        
        # Calculate column widths
        widths = [len(h) for h in headers]
        for row in rows:
            for i, cell in enumerate(row):
                widths[i] = max(widths[i], len(str(cell)))
        
        # Build table
        lines = []
        
        # Header
        header_cells = [h.ljust(w) for h, w in zip(headers, widths)]
        lines.append('  '.join(header_cells))
        lines.append('─' * (sum(widths) + len(headers) * 2 - 2))
        
        # Rows
        for row in rows:
            row_cells = [str(cell).ljust(w) for cell, w in zip(row, widths)]
            lines.append('  '.join(row_cells))
        
        return '\n'.join(lines)
    
    @staticmethod
    def format_json(data: Any) -> str:
        """Format as JSON"""
        return json.dumps(data, indent=2)


# ============================================================================
# Commands
# ============================================================================

class Commands:
    """Command implementations"""
    
    def __init__(self, client: ApiClient, config: ConfigManager):
        """Initialize commands"""
        self.client = client
        self.config = config
    
    def cmd_ats_run(self, args):
        """Run an ATS file (submit as job)"""
        ats_file = Path(args.file)
        
        if not ats_file.exists():
            print(f"Error: File not found: {ats_file}", file=sys.stderr)
            return 1
        
        # Read ATS source
        with open(ats_file, 'r') as f:
            source = f.read()
        
        # Parse parameters
        parameters = {}
        if args.param:
            for param in args.param:
                if '=' not in param:
                    print(f"Error: Invalid parameter format: {param}", file=sys.stderr)
                    return 1
                key, value = param.split('=', 1)
                parameters[key] = value
        
        try:
            result = self.client.submit_job(
                source,
                name=args.name or ats_file.stem,
                parameters=parameters,
                selected_groups=args.groups.split(',') if args.groups else None,
                ats_profile=args.ats_profile
            )
            _output(result.get('data', result), args.json)
            return 0
        
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    
    def cmd_job_list(self, args):
        """List jobs"""
        try:
            jobs = self.client.list_jobs(
                status=args.status,
                limit=int(args.limit)
            )
            _output(jobs, args.json)
            return 0
        
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    
    def cmd_job_status(self, args):
        """Get job status"""
        try:
            result = self.client.get_job_status(args.job_id)
            _output(result.get('data', result), args.json)
            return 0
        
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    
    def cmd_job_logs(self, args):
        """Get job logs"""
        try:
            logs = self.client.get_job_logs(args.job_id)
            print(logs)
            return 0
        
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    
    def cmd_job_cancel(self, args):
        """Cancel a job"""
        try:
            result = self.client.cancel_job(args.job_id)
            _output(result.get('data', result), args.json)
            return 0
        
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    
    def cmd_job_watch(self, args):
        """Watch job logs in real-time via WebSocket"""
        # Convert server URL to WebSocket
        server_url = self.config.get_server_url()
        if server_url.startswith('http://'):
            ws_url = server_url.replace('http://', 'ws://', 1)
        elif server_url.startswith('https://'):
            ws_url = server_url.replace('https://', 'wss://', 1)
        else:
            ws_url = f"ws://{server_url}"
        
        ws_url = f"{ws_url.rstrip('/')}/ws?client_id=testerman-cli&job_ids={args.job_id}&history=0"
        
        try:
            ws = WebSocketClient(ws_url, timeout=self.config.get_timeout())
            print(f"Connecting to job logs stream...")
            ws.connect()
            
            print(f"Watching job {args.job_id} (Ctrl+C to stop):")
            print("─" * 60)
            
            try:
                while True:
                    message = ws.receive_message()
                    if message is None:
                        break
                    
                    # Try to parse as JSON
                    try:
                        data = json.loads(message)
                        if 'line' in data:
                            print(data['line'], end='')
                        else:
                            print(message)
                    except:
                        print(message, end='')
                    
                    sys.stdout.flush()
            
            except KeyboardInterrupt:
                print("\nStream ended.", file=sys.stderr)
            
            finally:
                ws.close()
            
            return 0
        
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    
    def cmd_ats_info(self, args):
        """Get ATS file info (profile, metadata) from server"""
        ats_file = Path(args.file)

        if not ats_file.exists():
            print(f"Error: File not found: {ats_file}", file=sys.stderr)
            return 1

        with open(ats_file, 'r') as f:
            source = f.read()

        try:
            result = self.client.ats_info(source)
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1

        data = result.get('data', result)
        metadata = data.get('metadata', data)
        if isinstance(metadata, dict) and data.get('ats_profile'):
            metadata = dict(metadata)
            metadata.setdefault('ats_profile', data['ats_profile'])
        _output(metadata, args.json, sort_keys=True)
        return 0
    
    def cmd_ats_build_te(self, args):
        """Build Test Executable from ATS file"""
        ats_file = Path(args.file)
        
        if not ats_file.exists():
            print(f"Error: File not found: {ats_file}", file=sys.stderr)
            return 1
        
        # Read ATS source
        with open(ats_file, 'r') as f:
            source = f.read()
        
        # Determine output file
        output_file = args.output if args.output else f"{ats_file.stem}.egg"
        output_path = Path(output_file).resolve()
        
        try:
            print(f"Building Test Executable from: {ats_file}")
            print(f"Output file: {output_path}")
            
            # Call client to build TE using the ATS profile metadata or override
            result = self.client.build_te(
                ats_source=source,
                ats_name=ats_file.stem,
                output_file=str(output_path),
                ats_profile=args.ats_profile
            )
            
            # Check if file was created
            if output_path.exists():
                file_size = output_path.stat().st_size
                print(f"✓ Test Executable built successfully")
                print(f"  File: {output_path}")
                print(f"  Size: {file_size} bytes")
                return 0
            else:
                print(f"Error: Output file was not created", file=sys.stderr)
                return 1
        
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    
    def cmd_config_show(self, args):
        """Display configuration"""
        _output({
            'server_url': self.config.get_server_url(),
            'timeout': self.config.get_timeout(),
            'output_format': self.config.get_output_format(),
        }, args.json)
        return 0
    
    def cmd_config_set(self, args):
        """Set configuration value"""
        section, key = args.key.split('.', 1) if '.' in args.key else ('client', args.key)
        
        self.config.set(section, key, args.value)
        self.config.save()
        
        print(f"Configuration updated: {args.key} = {args.value}")
        return 0
    
    def cmd_server_status(self, args):
        """Get server status"""
        try:
            result = self.client.get_server_status()
            _output(result.get('data', result), args.json)
            return 0
        
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    
    def cmd_server_config(self, config_args, use_json=False):
        """Manage server configuration"""
        if not config_args or config_args[0] == 'help':
            print("Usage: testerman server config [show|get|set]")
            print()
            print("Subcommands:")
            print("  show                 Show all server configuration")
            print("  get <key>            Get specific configuration value")
            print("  set <key> <value>    Set configuration value")
            return 0
        
        subcommand = config_args[0]
        
        if subcommand == 'show':
            return self.cmd_server_config_show(use_json=use_json)
        elif subcommand == 'get':
            if len(config_args) < 2:
                print("Error: 'get' requires a key argument", file=sys.stderr)
                return 1
            return self.cmd_server_config_get(config_args[1], use_json=use_json)
        elif subcommand == 'set':
            if len(config_args) < 3:
                print("Error: 'set' requires key and value arguments", file=sys.stderr)
                return 1
            return self.cmd_server_config_set(config_args[1], ' '.join(config_args[2:]))
        else:
            print(f"Error: Unknown subcommand '{subcommand}'", file=sys.stderr)
            return 1
    
    def cmd_server_config_show(self, use_json=False):
        """Show all server configuration"""
        try:
            result = self.client.get_server_config()
            _output(result.get('data', result), use_json)
            return 0
        
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    
    def cmd_server_config_get(self, key: str, use_json=False):
        """Get specific configuration value"""
        try:
            result = self.client.get_server_config(key)
            _output(result.get('data', result), use_json)
            return 0
        
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    
    def cmd_server_config_set(self, key: str, value: str):
        """Set configuration value"""
        try:
            result = self.client.set_server_config(key, value)
            
            if 'error' in result and result['error']:
                print(f"Error: {result.get('message', 'Unknown error')}", file=sys.stderr)
                return 1
            
            print(f"Successfully set {key} = {value}")
            return 0
        
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1


# ============================================================================
# Main Entry Point
# ============================================================================

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='Testerman client CLI - Submit and manage test jobs',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  testerman job submit tests/my_test.py --name "Smoke Test"
  testerman job list --status running
  testerman job status job_001
  testerman job logs job_001
  testerman server status
        """
    )
    
    parser.add_argument('--version', action='version', version='testerman 3.0.0')
    parser.add_argument('--config', help='Configuration file')
    parser.add_argument('--server', help='Server URL')
    parser.add_argument('--json', action='store_true', help='Output raw JSON instead of formatted YAML (can appear anywhere in the command)')
    
    subparsers = parser.add_subparsers(dest='command', help='Command')
    
    # Job commands
    job_parser = subparsers.add_parser('job', help='Job operations')
    job_subparsers = job_parser.add_subparsers(dest='job_command')
    
    # job list
    list_parser = job_subparsers.add_parser('list', help='List jobs')
    list_parser.add_argument('--status', choices=['waiting', 'running', 'completed', 'error'], help='Filter by status')
    list_parser.add_argument('--limit', default='20', help='Limit results')
    
    # job status
    status_parser = job_subparsers.add_parser('status', help='Get job status')
    status_parser.add_argument('job_id', help='Job ID, or latest for the most recently submitted job')
    
    # job logs
    logs_parser = job_subparsers.add_parser('logs', help='Get job logs')
    logs_parser.add_argument('job_id', help='Job ID, or latest for the most recently submitted job')
    
    # job watch
    watch_parser = job_subparsers.add_parser('watch', help='Watch job execution')
    watch_parser.add_argument('job_id', help='Job ID, or latest for the most recently submitted job')
    
    # job cancel
    cancel_parser = job_subparsers.add_parser('cancel', help='Cancel a job')
    cancel_parser.add_argument('job_id', help='Job ID, or latest for the most recently submitted job')
    
    # ATS commands
    ats_parser = subparsers.add_parser('ats', help='ATS file operations')
    ats_subparsers = ats_parser.add_subparsers(dest='ats_command')
    
    # ats run
    run_parser = ats_subparsers.add_parser('run', help='Run an ATS file (submit as job)')
    run_parser.add_argument('file', help='ATS file to run')
    run_parser.add_argument('--name', help='Job name')
    run_parser.add_argument('--param', action='append', default=[], help='Parameters (KEY=VALUE)')
    run_parser.add_argument('--groups', help='Selected groups (comma-separated)')
    run_parser.add_argument('--ats-profile', help='ATS source profile (overrides ATS metadata)')
    
    # ats info
    info_parser = ats_subparsers.add_parser('info', help='Get ATS file info (profile, metadata)')
    info_parser.add_argument('file', help='ATS file to analyze')
    
    # ats build-te
    build_te_parser = ats_subparsers.add_parser('build-te', help='Build Test Executable from ATS file')
    build_te_parser.add_argument('file', help='ATS file to build')
    build_te_parser.add_argument('-o', '--output', help='Output egg file (default: <ats-file>.egg)')
    build_te_parser.add_argument('--ats-profile', help='ATS source profile (overrides ATS metadata)')
    
    # Config commands
    config_parser = subparsers.add_parser('config', help='Configuration management')
    config_subparsers = config_parser.add_subparsers(dest='config_command')
    
    # config show
    config_show_parser = config_subparsers.add_parser('show', help='Display configuration')
    
    # config set
    config_set_parser = config_subparsers.add_parser('set', help='Set configuration value')
    config_set_parser.add_argument('key', help='Configuration key (e.g., server.url)')
    config_set_parser.add_argument('value', help='Configuration value')
    
    # Server commands
    server_parser = subparsers.add_parser('server', help='Server operations')
    server_subparsers = server_parser.add_subparsers(dest='server_command')
    
    # server status
    server_status_parser = server_subparsers.add_parser('status', help='Get server status')
    
    # server config
    server_config_parser = server_subparsers.add_parser('config', help='Manage server configuration')
    server_config_parser.add_argument('config_args', nargs='*', help='Config subcommand and arguments')
    
    args, unknown_args = parser.parse_known_args()
    # --json is allowed after any subcommand (e.g. testerman ats info file --json)
    if '--json' in unknown_args:
        args.json = True
        unknown_args.remove('--json')
    if unknown_args:
        parser.error(f"Unrecognized arguments: {' '.join(unknown_args)}")
    
    # Load configuration
    config = ConfigManager()
    
    # Override with command-line options
    if args.server:
        config.set('server', 'url', args.server)
    
    # Create API client
    client = ApiClient(
        config.get_server_url(),
        timeout=config.get_timeout()
    )
    
    # Create commands handler
    commands = Commands(client, config)
    
    # Dispatch command
    try:
        if args.command == 'job':
            if args.job_command == 'list':
                return commands.cmd_job_list(args)
            elif args.job_command == 'status':
                return commands.cmd_job_status(args)
            elif args.job_command == 'logs':
                return commands.cmd_job_logs(args)
            elif args.job_command == 'watch':
                return commands.cmd_job_watch(args)
            elif args.job_command == 'cancel':
                return commands.cmd_job_cancel(args)
            else:
                job_parser.print_help()
                return 0
        
        elif args.command == 'ats':
            if args.ats_command == 'run':
                return commands.cmd_ats_run(args)
            elif args.ats_command == 'info':
                return commands.cmd_ats_info(args)
            elif args.ats_command == 'build-te':
                return commands.cmd_ats_build_te(args)
            else:
                ats_parser.print_help()
                return 0
        
        elif args.command == 'config':
            if args.config_command == 'show':
                return commands.cmd_config_show(args)
            elif args.config_command == 'set':
                return commands.cmd_config_set(args)
            else:
                config_parser.print_help()
                return 0
        
        elif args.command == 'server':
            if args.server_command == 'status':
                return commands.cmd_server_status(args)
            elif args.server_command == 'config':
                return commands.cmd_server_config(args.config_args, use_json=args.json)
            else:
                server_parser.print_help()
                return 0
        
        else:
            parser.print_help()
            return 0
    
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
