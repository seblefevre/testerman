#!/usr/bin/env python3
"""
testermanctl - Testerman Server Administration CLI

Local command-line administration tool for managing Testerman server.
Server administrators use this for operations, configuration, and monitoring.

Usage:
    testermanctl server start
    testermanctl server stop
    testermanctl server status
    testermanctl logs --follow
    testermanctl config show
    testermanctl --version
    testermanctl --help

Configuration:
    /etc/testerman/testerman.conf - Server configuration
    Environment variables - Override config

Module: modernization/python3/cli/testermanctl.py
"""

import sys
import os
import subprocess
import json
import argparse
import signal
import time
from pathlib import Path
from typing import Dict, Optional, Tuple
import configparser


# ============================================================================
# Configuration Management
# ============================================================================

class ServerConfig:
    """Manage Testerman server configuration"""
    
    DEFAULT_PATHS = [
        Path('/etc/testerman/testerman.conf'),
        Path('/usr/local/etc/testerman/testerman.conf'),
        Path(os.path.expanduser('~/.testerman/server.conf')),
    ]
    
    DEFAULT_CONFIG = {
        'server': {
            'host': '0.0.0.0',
            'port': '8080',
            'workers': '4',
        },
        'logging': {
            'level': 'INFO',
            'file': '/var/log/testerman/server.log',
        },
        'paths': {
            'archive_root': '/var/lib/testerman/archives',
            'document_root': '/var/lib/testerman/documents',
        }
    }
    
    def __init__(self, config_file: Optional[Path] = None):
        """Initialize config"""
        self.config = configparser.ConfigParser()
        self.config_file = self._find_config(config_file)
        
        if self.config_file and self.config_file.exists():
            self.config.read(str(self.config_file))
        
        # Merge defaults
        for section, values in self.DEFAULT_CONFIG.items():
            if section not in self.config:
                self.config[section] = {}
            for key, default in values.items():
                if key not in self.config[section]:
                    self.config[section][key] = default
    
    def _find_config(self, explicit_path: Optional[Path]) -> Optional[Path]:
        """Find configuration file"""
        if explicit_path:
            return explicit_path
        
        # Check environment variable
        env_path = os.getenv('TESTERMAN_CONFIG')
        if env_path:
            return Path(env_path)
        
        # Check default paths
        for path in self.DEFAULT_PATHS:
            if path.exists():
                return path
        
        return self.DEFAULT_PATHS[0]
    
    def get(self, section: str, key: str, default=None):
        """Get config value"""
        try:
            return self.config.get(section, key, fallback=default)
        except:
            return default
    
    def display(self):
        """Display configuration"""
        for section in self.config.sections():
            print(f"\n[{section}]")
            for key, value in self.config[section].items():
                print(f"  {key} = {value}")


# ============================================================================
# Server Process Management
# ============================================================================

class ServerManager:
    """Manage Testerman server process"""
    
    PID_FILE = Path('/var/run/testerman/server.pid')
    
    def __init__(self, config: ServerConfig):
        """Initialize manager"""
        self.config = config
        self.pid_file = self.PID_FILE
        self.pid_file.parent.mkdir(parents=True, exist_ok=True)
    
    def start(self, foreground: bool = False) -> Tuple[int, str]:
        """Start server"""
        if self.is_running():
            return 1, "Server is already running (PID: {})".format(self.get_pid())
        
        try:
            # Build command
            cmd = [
                sys.executable,
                '-m', 'testerman.server',  # Main server module
                '--host', self.config.get('server', 'host'),
                '--port', self.config.get('server', 'port'),
                '--workers', self.config.get('server', 'workers'),
                '--log-file', self.config.get('logging', 'file'),
            ]
            
            if foreground:
                cmd.append('--foreground')
            
            # Write PID file on start
            if not foreground:
                # Daemonize
                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    start_new_session=True
                )
                
                # Save PID
                with open(self.pid_file, 'w') as f:
                    f.write(str(process.pid))
                
                time.sleep(1)  # Wait for startup
                
                if self.is_running():
                    return 0, f"Server started (PID: {process.pid})"
                else:
                    return 1, "Server failed to start"
            else:
                # Run in foreground
                process = subprocess.Popen(cmd)
                process.wait()
                return process.returncode, f"Server exited with code {process.returncode}"
        
        except Exception as e:
            return 1, f"Failed to start server: {e}"
    
    def stop(self, force: bool = False) -> Tuple[int, str]:
        """Stop server"""
        pid = self.get_pid()
        
        if not pid:
            return 1, "Server is not running"
        
        try:
            if force:
                os.kill(pid, signal.SIGKILL)
                signal_name = "SIGKILL"
            else:
                os.kill(pid, signal.SIGTERM)
                signal_name = "SIGTERM"
            
            # Wait for process to exit
            for _ in range(10):
                try:
                    os.kill(pid, 0)  # Check if process exists
                    time.sleep(0.5)
                except ProcessLookupError:
                    break
            
            # Remove PID file
            self.pid_file.unlink(missing_ok=True)
            
            return 0, f"Server stopped ({signal_name} sent to PID {pid})"
        
        except ProcessLookupError:
            self.pid_file.unlink(missing_ok=True)
            return 0, "Server not found (already stopped)"
        except Exception as e:
            return 1, f"Failed to stop server: {e}"
    
    def restart(self) -> Tuple[int, str]:
        """Restart server"""
        # Stop
        code, msg = self.stop()
        if code != 0 and "not running" not in msg.lower():
            return code, msg
        
        time.sleep(1)
        
        # Start
        return self.start()
    
    def is_running(self) -> bool:
        """Check if server is running"""
        pid = self.get_pid()
        if not pid:
            return False
        
        try:
            os.kill(pid, 0)  # Check if process exists
            return True
        except ProcessLookupError:
            return False
    
    def get_pid(self) -> Optional[int]:
        """Get server PID"""
        if not self.pid_file.exists():
            return None
        
        try:
            with open(self.pid_file, 'r') as f:
                return int(f.read().strip())
        except:
            return None


# ============================================================================
# Server Monitoring
# ============================================================================

class ServerMonitor:
    """Monitor server status"""
    
    def __init__(self, manager: ServerManager):
        """Initialize monitor"""
        self.manager = manager
    
    def get_status(self) -> Dict:
        """Get server status"""
        pid = self.manager.get_pid()
        is_running = self.manager.is_running()
        
        status = {
            'running': is_running,
            'pid': pid,
        }
        
        if is_running:
            try:
                # Get process stats
                import resource
                
                proc_status = self._get_process_status(pid)
                status.update(proc_status)
            except:
                pass
        
        return status
    
    def _get_process_status(self, pid: int) -> Dict:
        """Get process status"""
        try:
            with open(f'/proc/{pid}/status', 'r') as f:
                lines = f.readlines()
            
            status = {}
            for line in lines:
                if line.startswith('VmRSS:'):
                    memory_kb = int(line.split()[1])
                    status['memory_mb'] = memory_kb / 1024
                elif line.startswith('Threads:'):
                    status['threads'] = int(line.split()[1])
            
            return status
        except:
            return {}
    
    def display_status(self):
        """Display status"""
        status = self.get_status()
        
        print("Server Status")
        if status['running']:
            print(f"  State: RUNNING")
            print(f"  PID: {status.get('pid')}")
            print(f"  Memory: {status.get('memory_mb', '-'):.1f} MB" if 'memory_mb' in status else "  Memory: -")
            print(f"  Threads: {status.get('threads', '-')}")
        else:
            print(f"  State: STOPPED")


# ============================================================================
# Commands
# ============================================================================

class Commands:
    """Command implementations"""
    
    def __init__(self, config: ServerConfig, manager: ServerManager, monitor: ServerMonitor):
        """Initialize commands"""
        self.config = config
        self.manager = manager
        self.monitor = monitor
    
    def cmd_server_start(self, args) -> int:
        """Start server"""
        print("Starting Testerman server...")
        code, msg = self.manager.start(foreground=args.foreground)
        print(msg)
        return code
    
    def cmd_server_stop(self, args) -> int:
        """Stop server"""
        print("Stopping Testerman server...")
        code, msg = self.manager.stop(force=args.force)
        print(msg)
        return code
    
    def cmd_server_restart(self, args) -> int:
        """Restart server"""
        print("Restarting Testerman server...")
        code, msg = self.manager.restart()
        print(msg)
        return code
    
    def cmd_server_status(self, args) -> int:
        """Get server status"""
        self.monitor.display_status()
        return 0
    
    def cmd_status(self, args) -> int:
        """Get full status"""
        self.monitor.display_status()
        
        # Additional info
        print("\nServer Configuration:")
        print(f"  Host: {self.config.get('server', 'host')}")
        print(f"  Port: {self.config.get('server', 'port')}")
        print(f"  Workers: {self.config.get('server', 'workers')}")
        
        print("\nPaths:")
        print(f"  Archive Root: {self.config.get('paths', 'archive_root')}")
        print(f"  Document Root: {self.config.get('paths', 'document_root')}")
        
        return 0
    
    def cmd_logs(self, args) -> int:
        """Display server logs"""
        log_file = Path(self.config.get('logging', 'file'))
        
        if not log_file.exists():
            print(f"Log file not found: {log_file}")
            return 1
        
        try:
            if args.follow:
                # Tail -f
                process = subprocess.Popen(['tail', '-f', str(log_file)])
                process.wait()
            else:
                # Display last lines
                with open(log_file, 'r') as f:
                    lines = f.readlines()
                    for line in lines[-int(args.lines):]:
                        print(line, end='')
            
            return 0
        
        except KeyboardInterrupt:
            print()
            return 130
        except Exception as e:
            print(f"Error reading logs: {e}", file=sys.stderr)
            return 1
    
    def cmd_config_show(self, args) -> int:
        """Display configuration"""
        self.config.display()
        return 0


# ============================================================================
# Main Entry Point
# ============================================================================

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='testermanctl - Testerman server administration',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  testermanctl server start
  testermanctl server stop
  testermanctl server status
  testermanctl logs --follow
  testermanctl status
        """
    )
    
    parser.add_argument('--version', action='version', version='testermanctl 4.0.0')
    parser.add_argument('--config', type=Path, help='Configuration file')
    parser.add_argument('--debug', action='store_true', help='Debug output')
    
    subparsers = parser.add_subparsers(dest='command', help='Command')
    
    # Server commands
    server_parser = subparsers.add_parser('server', help='Server control')
    server_subparsers = server_parser.add_subparsers(dest='server_command')
    
    # server start
    start_parser = server_subparsers.add_parser('start', help='Start server')
    start_parser.add_argument('--foreground', action='store_true', help='Run in foreground')
    
    # server stop
    stop_parser = server_subparsers.add_parser('stop', help='Stop server')
    stop_parser.add_argument('--force', action='store_true', help='Force stop (SIGKILL)')
    
    # server restart
    restart_parser = server_subparsers.add_parser('restart', help='Restart server')
    
    # server status
    server_status_parser = server_subparsers.add_parser('status', help='Server status')
    
    # Status command
    status_parser = subparsers.add_parser('status', help='Full status')
    
    # Logs command
    logs_parser = subparsers.add_parser('logs', help='View server logs')
    logs_parser.add_argument('--follow', '-f', action='store_true', help='Follow logs')
    logs_parser.add_argument('--lines', '-n', default='50', help='Number of lines')
    
    # Config commands
    config_parser = subparsers.add_parser('config', help='Configuration management')
    config_subparsers = config_parser.add_subparsers(dest='config_command')
    
    # config show
    config_show_parser = config_subparsers.add_parser('show', help='Display configuration')
    
    args = parser.parse_args()
    
    # Load configuration
    config = ServerConfig(args.config)
    
    # Create manager and monitor
    manager = ServerManager(config)
    monitor = ServerMonitor(manager)
    
    # Create commands handler
    commands = Commands(config, manager, monitor)
    
    # Dispatch command
    try:
        if args.command == 'server':
            if args.server_command == 'start':
                return commands.cmd_server_start(args)
            elif args.server_command == 'stop':
                return commands.cmd_server_stop(args)
            elif args.server_command == 'restart':
                return commands.cmd_server_restart(args)
            elif args.server_command == 'status':
                return commands.cmd_server_status(args)
            else:
                server_parser.print_help()
                return 0
        
        elif args.command == 'status':
            return commands.cmd_status(args)
        
        elif args.command == 'logs':
            return commands.cmd_logs(args)
        
        elif args.command == 'config':
            if args.config_command == 'show':
                return commands.cmd_config_show(args)
            else:
                config_parser.print_help()
                return 0
        
        else:
            parser.print_help()
            return 0
    
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130
    except Exception as e:
        if args.debug:
            import traceback
            traceback.print_exc()
        else:
            print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
