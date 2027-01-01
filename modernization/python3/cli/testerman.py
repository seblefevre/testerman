#!/usr/bin/env python3
"""
testerman - Testerman Client CLI

Remote command-line client for interacting with Testerman server.
Users use this to submit tests, query results, and monitor execution.

Usage:
    testerman ats run <ats-file>              # Run an ATS file
    testerman ats run <ats-file> -w           # Run and watch job states and logs
    testerman ats run <ats-file> -wl          # Run and watch logs only
    testerman ats run <ats-file> -wj          # Run and watch job events only
    testerman ats info <ats-file>             # Get ATS file info (profile, metadata)
    testerman ats convert <ats-file>          # Convert legacy ATS to Python 3 profile
    testerman job list                        # List jobs
    testerman job status <job-id>             # Get job status
    testerman job logs <job-id> -w            # Follow job logs
    testerman job watch <job-id>              # Watch job state changes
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
import time
import uuid
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any
from urllib.parse import urlencode, urlparse, urljoin, urlunparse


TERMINAL_JOB_EVENTS = frozenset({'job.completed', 'job.failed', 'job.stopped'})
TERMINAL_STATUSES = frozenset({'completed', 'failed', 'stopped'})
LOG_EVENT_TYPES = frozenset({
    'log.message', 'log.debug', 'log.warning', 'log.error',
    'job.completed', 'job.failed', 'job.stopped',
})
JOB_EVENT_TYPES = frozenset({
    'job.queued', 'job.running', 'job.paused', 'job.resumed',
    'job.completed', 'job.failed', 'job.stopped',
})
JOB_AND_LOG_EVENT_TYPES = JOB_EVENT_TYPES | LOG_EVENT_TYPES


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
        self.config_file.parent.mkdir(parents=True, exist_ok=True)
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

    def convert_ats(self, ats_source: str) -> Dict:
        """Convert a legacy ATS source through the server conversion service."""
        import urllib.request
        import urllib.error

        url = self._url('/ats/convert')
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
            raise Exception(f"Failed to convert ATS: {e}")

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
    """Small synchronous WebSocket client for CLI event streams."""

    TERMINAL_JOB_EVENTS = TERMINAL_JOB_EVENTS
    TERMINAL_STATUSES = TERMINAL_STATUSES
    LOG_EVENT_TYPES = LOG_EVENT_TYPES
    JOB_EVENT_TYPES = JOB_EVENT_TYPES
    JOB_AND_LOG_EVENT_TYPES = JOB_AND_LOG_EVENT_TYPES

    def __init__(self, url: str, timeout: int = 30):
        self.url = url
        self.timeout = timeout
        self.socket = None

    def connect(self):
        """Connect using the installed websockets synchronous client."""
        from websockets.sync.client import connect

        try:
            self.socket = connect(
                self.url,
                open_timeout=self.timeout,
                close_timeout=self.timeout,
                ping_interval=None,
            )
        except Exception as e:
            self.socket = None
            raise Exception(f"Failed to connect to WebSocket: {e}")

    def receive_message(self, timeout: float = 1.0) -> Optional[str]:
        """Return the next text message, or None when the stream closes.

        A zero timeout is non-blocking and returns an empty string when no
        message is ready. This lets the CLI drain events queued while it reads
        the current log snapshot.
        """
        if self.socket is None:
            return None
        try:
            message = self.socket.recv(timeout=timeout)
        except TimeoutError:
            return ''
        except Exception:
            return None
        if isinstance(message, bytes):
            return message.decode('utf-8', errors='replace')
        return message

    def close(self):
        """Close the WebSocket connection."""
        if self.socket is not None:
            try:
                self.socket.close()
            except Exception:
                pass
            self.socket = None

    @classmethod
    def events_url(
        cls, server_url: str, job_id: str, event_types: set,
        client_id: str = 'testerman-cli',
    ) -> str:
        """Build a TESTERMAN-EVENTS URL for one job and event category."""
        parsed = urlparse(server_url)
        scheme = {'http': 'ws', 'https': 'wss'}.get(parsed.scheme, parsed.scheme)
        if scheme not in ('ws', 'wss'):
            raise ValueError(f"Unsupported server URL: {server_url}")
        path = parsed.path.rstrip('/') + '/testerman/events/v1'
        query = urlencode({
            'client_id': client_id,
            'job_ids': job_id,
            'event_types': ','.join(sorted(event_types)),
            'history': '0',
        })
        return urlunparse((scheme, parsed.netloc, path, '', query, ''))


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
            data = result.get('data', result)
            logs_only = getattr(args, 'logs_only', False)
            job_events_only = getattr(args, 'job_events_only', False)
            if not getattr(args, 'watch', False):
                # ``-l`` and ``-j`` are meaningful only together with ``-w``.
                _output(data, args.json)
                return 0

            job_id = data.get('job_id') if isinstance(data, dict) else None
            if not job_id:
                raise Exception('Server response did not include a job ID')
            _output(data, args.json)
            if logs_only:
                # Match ``job logs -w``: print the current snapshot, then only
                # new log records. Terminal job events still stop the stream.
                return self._watch_events(
                    job_id,
                    LOG_EVENT_TYPES,
                    self._print_log_event,
                    initial_log_reader=lambda: self.client.get_job_logs(job_id),
                )
            if job_events_only:
                # Do not read or print the log snapshot in this mode.
                return self._watch_events(
                    job_id,
                    JOB_EVENT_TYPES,
                    self._print_job_event,
                    print_terminal=True,
                )

            return self._watch_events(
                job_id,
                JOB_AND_LOG_EVENT_TYPES,
                self._print_job_and_log_event,
                print_terminal=True,
                initial_log_reader=lambda: self.client.get_job_logs(job_id),
            )
        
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
        """Print current logs, optionally following new log events."""
        try:
            job_id = self._resolve_job_id(args.job_id)
            if not getattr(args, 'watch', False):
                self._print_logs(self.client.get_job_logs(job_id))
                return 0

            status = self._job_status(job_id)
            if status in TERMINAL_STATUSES:
                self._print_logs(self.client.get_job_logs(job_id))
                return 0

            # Connect before reading the snapshot. Events published during the
            # REST read are buffered by the WebSocket and handled afterwards.
            return self._watch_events(
                job_id,
                LOG_EVENT_TYPES,
                self._print_log_event,
                initial_log_reader=lambda: self.client.get_job_logs(job_id),
            )
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1

    @staticmethod
    def _print_logs(logs: Optional[str]) -> None:
        """Print a complete log snapshot without adding a blank line."""
        if logs:
            print(logs, end='' if logs.endswith('\n') else '\n', flush=True)

    def _resolve_job_id(self, job_id: str) -> str:
        """Resolve the CLI's ``latest`` alias through the management API."""
        if job_id != 'latest':
            return job_id
        result = self.client.get_job_status(job_id)
        data = result.get('data', result)
        resolved = data.get('job_id')
        if not resolved:
            raise Exception('Unable to resolve latest job ID')
        return resolved

    def _job_status(self, job_id: str) -> Optional[str]:
        """Return the current job state, if available."""
        result = self.client.get_job_status(job_id)
        data = result.get('data', result)
        return data.get('state') or data.get('status')

    @staticmethod
    def _print_log_event(event: Dict[str, Any]) -> None:
        """Print one TE-LOG event without adding another JSON envelope."""
        data = event.get('data', event)
        if isinstance(data, dict) and 'event' in data:
            print(json.dumps(data, ensure_ascii=False, separators=(',', ':')), flush=True)
        elif isinstance(data, dict) and 'message' in data:
            print(data['message'], flush=True)
        else:
            print(json.dumps(data, ensure_ascii=False), flush=True)

    @staticmethod
    def _print_job_event(event: Dict[str, Any]) -> None:
        """Print one job-state event in the CLI's state-watch format."""
        event_type = event.get('type', '')
        status = event_type.removeprefix('job.')
        print(f"{event.get('timestamp', '')} {status}", flush=True)

    @classmethod
    def _print_job_and_log_event(cls, event: Dict[str, Any]) -> None:
        """Print either a job-state event or a log event."""
        if event.get('type', '').startswith('job.'):
            cls._print_job_event(event)
        else:
            cls._print_log_event(event)

    @staticmethod
    def _log_key(value: Any) -> Optional[str]:
        """Return a key only for timestamped JSON log records.

        TE-LOG records have a ``ts`` field, which distinguishes a record in
        the snapshot from a later identical message. Untimestamped messages
        are not deduplicated because identical messages can be legitimate.
        """
        if not isinstance(value, dict) or 'ts' not in value:
            return None
        try:
            return json.dumps(
                value, ensure_ascii=False, sort_keys=True,
                separators=(',', ':'), allow_nan=False,
            )
        except (TypeError, ValueError):
            return None

    @classmethod
    def _current_log_keys(cls, logs: Optional[str]) -> Dict[str, int]:
        """Count timestamped JSON records in the snapshot read before streaming."""
        keys: Dict[str, int] = {}
        if not logs:
            return keys
        for line in logs.splitlines():
            try:
                record = json.loads(line)
            except (json.JSONDecodeError, TypeError):
                continue
            key = cls._log_key(record)
            if key is not None:
                keys[key] = keys.get(key, 0) + 1
        return keys

    @staticmethod
    def _drain_events(ws: WebSocketClient) -> List[str]:
        """Collect events queued while the current log snapshot was read."""
        messages = []
        while True:
            message = ws.receive_message(timeout=0)
            if message is None or not message:
                break
            messages.append(message)
        return messages

    def _watch_events(
        self, job_id: str, event_types: set, printer,
        print_terminal: bool = False, initial_log_reader=None,
    ) -> int:
        """Follow one job's events until a terminal state or Ctrl+C."""
        ws = WebSocketClient(
            WebSocketClient.events_url(
                self.config.get_server_url(), job_id, event_types,
                client_id=f'testerman-cli-{uuid.uuid4().hex}',
            ),
            timeout=self.config.get_timeout(),
        )
        try:
            ws.connect()
            initial_messages = []
            snapshot_keys = {}
            snapshot_end = None
            if initial_log_reader is not None:
                # TE-LOG appends to the file before publishing the event. Take
                # the cutoff before reading so events published during the REST
                # read are not mistaken for records in the snapshot.
                snapshot_end = time.time()
                logs = initial_log_reader()
                self._print_logs(logs)
                initial_messages = self._drain_events(ws)
                snapshot_keys = self._current_log_keys(logs)

            def handle_message(message: str, initializing: bool = False) -> bool:
                """Handle one event; return True when watching should stop."""
                try:
                    event = json.loads(message)
                except json.JSONDecodeError:
                    return False
                if not isinstance(event, dict):
                    return False
                event_type = event.get('type')
                if event_type not in event_types:
                    return False
                event_job_id = event.get('job_id')
                if event_job_id is not None and event_job_id != job_id:
                    return False
                if event_type in TERMINAL_JOB_EVENTS:
                    if print_terminal:
                        printer(event)
                    return True
                if snapshot_keys:
                    event_timestamp = event.get('timestamp')
                    is_snapshot_event = (
                        isinstance(event_timestamp, (int, float))
                        and snapshot_end is not None
                        and event_timestamp <= snapshot_end
                    ) or (initializing and event_timestamp is None)
                    if is_snapshot_event:
                        key = self._log_key(event.get('data', event))
                        if key is not None and snapshot_keys.get(key, 0):
                            snapshot_keys[key] -= 1
                            return False
                printer(event)
                return False

            for message in initial_messages:
                if handle_message(message, initializing=True):
                    return 0

            while True:
                message = ws.receive_message()
                if message is None:
                    return 0
                if not message:
                    # A terminal event can be missed while connecting. Check the
                    # REST status on receive timeouts so watching still ends.
                    try:
                        if self._job_status(job_id) in TERMINAL_STATUSES:
                            return 0
                    except Exception:
                        # The event stream remains authoritative if a status
                        # request is temporarily unavailable.
                        pass
                    continue
                if handle_message(message):
                    return 0
        except KeyboardInterrupt:
            print('\nStream ended.', file=sys.stderr)
            return 130
        finally:
            ws.close()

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
        """Watch job state transitions, not log messages."""
        try:
            job_id = self._resolve_job_id(args.job_id)
            if self._job_status(job_id) in TERMINAL_STATUSES:
                return 0

            return self._watch_events(
                job_id, JOB_EVENT_TYPES, self._print_job_event,
                print_terminal=True,
            )
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    
    def cmd_ats_convert(self, args):
        """Convert a legacy ATS file and write only the converted ATS to stdout."""
        ats_file = Path(args.file)

        if not ats_file.exists():
            print(f"Error: File not found: {ats_file}", file=sys.stderr)
            return 1

        try:
            with open(ats_file, 'r', encoding='utf-8') as f:
                source = f.read()
            result = self.client.convert_ats(source)
        except Exception as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1

        data = result.get('data', result)
        converted = data.get('source') if isinstance(data, dict) else None
        if not isinstance(converted, str):
            print("Error: Server response did not include converted ATS source", file=sys.stderr)
            return 1
        sys.stdout.write(converted)
        return 0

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
    logs_parser.add_argument(
        '-w', '--watch', action='store_true',
        help='Print current logs, then stream new logs until the job stops',
    )
    
    # job watch
    watch_parser = job_subparsers.add_parser('watch', help='Watch job state changes')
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
    run_parser.add_argument(
        '-w', '--watch', action='store_true',
        help='Watch both job state changes and log events until the job stops',
    )
    watch_filter = run_parser.add_mutually_exclusive_group()
    watch_filter.add_argument(
        '-l', '--logs-only', action='store_true',
        help='With -w, show only logs (can be combined as -wl)',
    )
    watch_filter.add_argument(
        '-j', '--job-events-only', action='store_true',
        help='With -w, show only job events (can be combined as -wj)',
    )
    
    # ats info
    info_parser = ats_subparsers.add_parser('info', help='Get ATS file info (profile, metadata)')
    info_parser.add_argument('file', help='ATS file to analyze')
    
    # ats convert
    convert_parser = ats_subparsers.add_parser('convert', help='Convert legacy ATS to Python 3 profile')
    convert_parser.add_argument('file', help='Legacy ATS file to convert')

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
            elif args.ats_command == 'convert':
                return commands.cmd_ats_convert(args)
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
