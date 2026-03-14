#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Integration tests for core modules.
Tests interaction between ConfigManager, CounterManager, Tools, and Versions.
"""

import os
import sys
import tempfile
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from core import ConfigManager, CounterManager, Tools, Versions


class TestCoreIntegration:
    """Integration tests for core modules."""

    def test_config_and_counter_together(self):
        """ConfigManager and CounterManager should work together."""
        cm = ConfigManager.instance()
        counter = CounterManager.instance()
        
        # Register a config that tracks counter increments
        cm.register('tracking.enabled', True)
        
        # Use counter
        for i in range(5):
            counter.increment('test.count')
        
        # Verify
        assert cm.get('tracking.enabled') is True
        assert counter.get('test.count') == 5

    def test_tools_with_timestamps_in_config(self):
        """Tools timestamp formatting should work with ConfigManager."""
        cm = ConfigManager.instance()
        cm.register('log.timestamp', 1672531200.0)
        
        timestamp = cm.get('log.timestamp')
        formatted = Tools.formatTimestamp(timestamp)
        
        assert 'log.timestamp' != formatted
        assert isinstance(formatted, str)
        assert '20230101' in formatted

    def test_versions_with_config(self):
        """Versions should be retrievable and storable in config."""
        cm = ConfigManager.instance()
        
        server_ver = Versions.getServerVersion()
        cm.set_transient('server.version', server_ver)
        
        retrieved = cm.get_transient('server.version')
        assert retrieved == server_ver

    def test_concurrent_config_and_counter(self):
        """Concurrent access to ConfigManager and CounterManager."""
        cm = ConfigManager.instance()
        counter = CounterManager.instance()
        
        cm.register('concurrent.test', True)
        errors = []

        def worker(worker_id):
            try:
                for i in range(100):
                    # Alternate operations
                    if i % 2 == 0:
                        counter.increment('worker.ops')
                    else:
                        _ = cm.get('concurrent.test')
            except Exception as e:
                errors.append(e)

        threads = [
            threading.Thread(target=worker, args=(i,))
            for i in range(5)
        ]
        
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        assert counter.get('worker.ops') >= 250  # At least half of 500 total ops

    def test_file_operations_with_tools(self):
        """Test Tools file operations with real files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            # Create a test file
            test_file = os.path.join(tmpdir, 'test.txt')
            with open(test_file, 'w') as f:
                f.write('test content')
            
            # Verify it exists
            assert Tools.fileExists(test_file) is True
            
            # Verify a nonexistent file
            missing = os.path.join(tmpdir, 'missing.txt')
            assert Tools.fileExists(missing) is False

    def test_config_persistence_semantics(self):
        """Test ConfigManager persistence semantics."""
        cm = ConfigManager.instance()
        
        # Register and set user value
        cm.register('persist.test', 'default')
        cm.set_user('persist.test', 'user_value')
        
        # User value should be returned
        assert cm.get('persist.test') == 'user_value'
        
        # Set actual value
        cm.set_actual('persist.test', 'actual_value')
        
        # Actual should take precedence
        assert cm.get('persist.test') == 'actual_value'
        
        # Reset user
        cm.reset_user('persist.test')
        
        # Actual should still be returned (actual takes precedence)
        assert cm.get('persist.test') == 'actual_value'

    def test_counter_increments_with_formatted_labels(self):
        """Use Tools.formatTable with CounterManager data."""
        counter = CounterManager.instance()
        
        # Simulate job counters
        counter.increment('jobs.completed', 42)
        counter.increment('jobs.failed', 3)
        counter.increment('jobs.pending', 5)
        
        # Get all and format as table
        all_counters = counter.get_all()
        rows = [{'counter': k, 'value': v} for k, v in all_counters.items()]
        
        headers = ['counter', ('value', 'Count')]
        table = Tools.formatTable(headers=headers, rows=rows)
        
        assert 'jobs.completed' in table
        assert '42' in table
        assert 'jobs.failed' in table

    def test_version_consistency(self):
        """All version functions should return non-empty strings."""
        version_getters = [
            Versions.getServerVersion,
            Versions.getAgentControllerVersion,
            Versions.getXcVersion,
            Versions.getWsVersion,
            Versions.getIlVersion,
            Versions.getXaVersion,
            Versions.getRestApiVersion,
            Versions.getGrpcApiVersion,
            Versions.getWebSocketApiVersion,
        ]
        
        for getter in version_getters:
            version = getter()
            assert isinstance(version, str)
            assert len(version) > 0
            assert version != ''


class TestCoreRobustness:
    """Test robustness and edge cases."""

    def test_config_get_with_nonexistent_key(self):
        """Getting nonexistent key should return default."""
        cm = ConfigManager.instance()
        
        result = cm.get('nonexistent.key.xyz', 'default_value')
        assert result == 'default_value'

    def test_counter_negative_values(self):
        """Counters should handle negative values."""
        counter = CounterManager.instance()
        
        counter.set('test.negative', -10)
        counter.increment('test.negative', 5)
        
        assert counter.get('test.negative') == -5

    def test_format_empty_table(self):
        """Formatting empty table should not crash."""
        table = Tools.formatTable(headers=[], rows=[])
        assert isinstance(table, str)

    def test_format_table_with_large_numbers(self):
        """formatTable should handle large numbers."""
        headers = ['name', 'size']
        rows = [
            {'name': 'large_file', 'size': 999999999999},
        ]
        table = Tools.formatTable(headers=headers, rows=rows)
        assert 'large_file' in table
        assert '999999999999' in table
