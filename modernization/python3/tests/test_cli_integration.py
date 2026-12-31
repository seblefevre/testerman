#!/usr/bin/env python3
"""
Integration tests for testerman and testermanctl CLI tools

Tests both client and server-side CLI commands with mock implementations.

Module: modernization/python3/tests/test_cli_integration.py
"""

import sys
import os
import unittest
import tempfile
import json
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock


class TestClientCLI(unittest.TestCase):
    """Test client CLI (testerman) commands"""
    
    def setUp(self):
        """Set up test fixtures"""
        # Import here to avoid issues
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from cli.testerman import ConfigManager, ApiClient, OutputFormatter
        
        self.ConfigManager = ConfigManager
        self.ApiClient = ApiClient
        self.OutputFormatter = OutputFormatter
    
    def test_config_manager_defaults(self):
        """Test ConfigManager loads defaults"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = Path(tmpdir) / 'config'
            
            # Create without file existing
            config = self.ConfigManager()
            config.config_file = config_file
            
            # Should have defaults
            self.assertIsNotNone(config.get('server', 'url'))
            self.assertIsNotNone(config.get('client', 'output_format'))
    
    def test_config_manager_get_server_url(self):
        """Test getting server URL"""
        config = self.ConfigManager()
        url = config.get_server_url()
        
        self.assertIsInstance(url, str)
        self.assertTrue(url.startswith('http'))
    
    def test_config_manager_get_timeout(self):
        """Test getting timeout"""
        config = self.ConfigManager()
        timeout = config.get_timeout()
        
        self.assertIsInstance(timeout, int)
        self.assertGreater(timeout, 0)
    
    def test_output_formatter_table(self):
        """Test table formatting"""
        headers = ['ID', 'Name', 'Status']
        rows = [
            ['1', 'Test1', 'PASS'],
            ['2', 'Test2', 'FAIL'],
        ]
        
        output = self.OutputFormatter.format_table(headers, rows)
        
        self.assertIn('ID', output)
        self.assertIn('Name', output)
        self.assertIn('Status', output)
        self.assertIn('Test1', output)
        self.assertIn('Test2', output)
    
    def test_output_formatter_json(self):
        """Test JSON formatting"""
        data = {'id': '1', 'name': 'Test'}
        output = self.OutputFormatter.format_json(data)
        
        # Should be valid JSON
        parsed = json.loads(output)
        self.assertEqual(parsed['id'], '1')
        self.assertEqual(parsed['name'], 'Test')
    
    def test_api_client_initialization(self):
        """Test ApiClient initialization"""
        client = self.ApiClient('http://localhost:8080', timeout=30)
        
        self.assertEqual(client.base_url, 'http://localhost:8080')
        self.assertEqual(client.timeout, 30)
    
    def test_api_client_url_building(self):
        """Test URL building"""
        client = self.ApiClient('http://localhost:8080')
        url = client._url('/jobs')
        
        self.assertEqual(url, 'http://localhost:8080/testerman/run/v1/jobs')
    
    @patch('urllib.request.urlopen')
    def test_api_client_list_jobs(self, mock_urlopen):
        """Test listing jobs"""
        mock_response = Mock()
        mock_response.read.return_value = json.dumps({
            'jobs': [
                {'id': '1', 'name': 'Test1', 'status': 'completed'},
            ]
        }).encode('utf-8')
        mock_urlopen.return_value.__enter__.return_value = mock_response
        
        client = self.ApiClient('http://localhost:8080')
        jobs = client.list_jobs()
        
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]['id'], '1')
    
    @patch('urllib.request.urlopen')
    def test_api_client_get_server_status(self, mock_urlopen):
        """Test getting server status"""
        mock_response = Mock()
        mock_response.read.return_value = json.dumps({
            'active': True,
            'framework_version': '4.0.0',
            'statistics': {
                'total_tests': 100,
                'passed': 95,
                'failed': 5,
            }
        }).encode('utf-8')
        mock_urlopen.return_value.__enter__.return_value = mock_response
        
        client = self.ApiClient('http://localhost:8080')
        status = client.get_server_status()
        
        self.assertTrue(status['active'])
        self.assertEqual(status['framework_version'], '4.0.0')
        self.assertEqual(status['statistics']['passed'], 95)


class TestServerCLI(unittest.TestCase):
    """Test server CLI (testermanctl) commands"""
    
    def setUp(self):
        """Set up test fixtures"""
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from cli.testermanctl import ServerConfig, ServerManager, ServerMonitor
        
        self.ServerConfig = ServerConfig
        self.ServerManager = ServerManager
        self.ServerMonitor = ServerMonitor
    
    def test_server_config_defaults(self):
        """Test ServerConfig loads defaults"""
        config = self.ServerConfig()
        
        self.assertIsNotNone(config.get('server', 'host'))
        self.assertIsNotNone(config.get('server', 'port'))
        self.assertIsNotNone(config.get('logging', 'level'))
    
    def test_server_config_get(self):
        """Test config value retrieval"""
        config = self.ServerConfig()
        
        host = config.get('server', 'host')
        self.assertIsNotNone(host)
        
        # Non-existent key returns None
        value = config.get('server', 'nonexistent')
        self.assertIsNone(value)
    
    def test_server_manager_initialization(self):
        """Test ServerManager initialization"""
        config = self.ServerConfig()
        manager = self.ServerManager(config)
        
        self.assertIsNotNone(manager.config)
        self.assertIsNotNone(manager.pid_file)
    
    @patch('os.path.exists')
    def test_server_manager_is_running(self, mock_exists):
        """Test checking if server is running"""
        config = self.ServerConfig()
        manager = self.ServerManager(config)
        
        # PID file doesn't exist
        mock_exists.return_value = False
        self.assertFalse(manager.is_running())
    
    def test_server_monitor_initialization(self):
        """Test ServerMonitor initialization"""
        config = self.ServerConfig()
        manager = self.ServerManager(config)
        monitor = self.ServerMonitor(manager)
        
        self.assertIsNotNone(monitor.manager)


class TestWebSocketClient(unittest.TestCase):
    """Test WebSocket client"""
    
    def setUp(self):
        """Set up test fixtures"""
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from cli.testerman import WebSocketClient
        
        self.WebSocketClient = WebSocketClient
    
    def test_websocket_client_initialization(self):
        """Test WebSocketClient initialization"""
        ws = self.WebSocketClient('ws://localhost:8080/logs')
        
        self.assertEqual(ws.url, 'ws://localhost:8080/logs')
        self.assertEqual(ws.timeout, 30)


class TestCommandLineInterface(unittest.TestCase):
    """Test command-line interface parsing"""
    
    def setUp(self):
        """Set up test fixtures"""
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from cli.testerman import main as testerman_main
        from cli.testermanctl import main as testermanctl_main
        
        self.testerman_main = testerman_main
        self.testermanctl_main = testermanctl_main
    
    @patch('sys.argv', ['testerman', '--version'])
    def test_testerman_version(self):
        """Test testerman --version"""
        # This will raise SystemExit due to argparse
        with self.assertRaises(SystemExit):
            self.testerman_main()
    
    @patch('sys.argv', ['testermanctl', '--version'])
    def test_testermanctl_version(self):
        """Test testermanctl --version"""
        # This will raise SystemExit due to argparse
        with self.assertRaises(SystemExit):
            self.testermanctl_main()


class TestErrorHandling(unittest.TestCase):
    """Test error handling in CLI tools"""
    
    def setUp(self):
        """Set up test fixtures"""
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from cli.testerman import ApiClient, Commands, ConfigManager
        
        self.ApiClient = ApiClient
        self.Commands = Commands
        self.ConfigManager = ConfigManager
    
    @patch('urllib.request.urlopen')
    def test_api_client_handles_connection_error(self, mock_urlopen):
        """Test ApiClient handles connection errors"""
        mock_urlopen.side_effect = Exception("Connection refused")
        
        client = self.ApiClient('http://localhost:8080')
        
        with self.assertRaises(Exception):
            client.list_jobs()
    
    @patch('urllib.request.urlopen')
    def test_api_client_handles_timeout(self, mock_urlopen):
        """Test ApiClient handles timeouts"""
        import socket
        mock_urlopen.side_effect = socket.timeout("Request timeout")
        
        client = self.ApiClient('http://localhost:8080', timeout=1)
        
        with self.assertRaises(Exception):
            client.get_server_status()


class TestConfigurationPersistence(unittest.TestCase):
    """Test configuration file persistence"""
    
    def setUp(self):
        """Set up test fixtures"""
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from cli.testerman import ConfigManager
        
        self.ConfigManager = ConfigManager
    
    def test_config_save_and_load(self):
        """Test saving and loading configuration"""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_file = Path(tmpdir) / 'testerman' / 'config'
            
            # Create config with custom values
            config = self.ConfigManager()
            config.config_file = config_file
            config.set('server', 'url', 'http://custom:9000')
            config.save()
            
            # Verify file was created
            self.assertTrue(config_file.exists())
            
            # Load in new instance
            config2 = self.ConfigManager()
            config2.config_file = config_file
            config2.load()
            
            self.assertEqual(config2.get('server', 'url'), 'http://custom:9000')


if __name__ == '__main__':
    # Run tests
    unittest.main(verbosity=2)
