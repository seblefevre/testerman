#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for core/ConfigManager.py module.
"""

import os
import pytest
import threading

# Assuming we're in tests/ directory
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from core import ConfigManager


@pytest.fixture(autouse=True)
def reset_config():
    """Reset the config singleton before each test."""
    ConfigManager.reset_instance()
    yield
    ConfigManager.reset_instance()


class TestConfigManagerSingleton:
    """Test ConfigManager singleton pattern."""

    def test_instance_returns_config_manager(self):
        """instance() should return a ConfigManager object."""
        cm = ConfigManager.instance()
        assert isinstance(cm, ConfigManager.ConfigManager)

    def test_instance_returns_same_object(self):
        """instance() should return the same object on multiple calls."""
        cm1 = ConfigManager.instance()
        cm2 = ConfigManager.instance()
        assert cm1 is cm2

    def test_instance_thread_safe(self):
        """instance() should be thread-safe."""
        instances = []
        
        def get_instance():
            instances.append(ConfigManager.instance())
        
        threads = [threading.Thread(target=get_instance) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        # All instances should be the same
        assert all(i is instances[0] for i in instances)


class TestConfigManagerPersistent:
    """Test persistent configuration values."""

    def test_register_string(self):
        """Should register string variables."""
        cm = ConfigManager.instance()
        cm.register('test.string', 'default_value')
        assert cm.get('test.string') == 'default_value'

    def test_register_integer(self):
        """Should register integer variables."""
        cm = ConfigManager.instance()
        cm.register('test.int', 42)
        assert cm.get('test.int') == 42

    def test_register_boolean(self):
        """Should register boolean variables."""
        cm = ConfigManager.instance()
        cm.register('test.bool', True)
        assert cm.get('test.bool') is True

    def test_register_float(self):
        """Should register float variables."""
        cm = ConfigManager.instance()
        cm.register('test.float', 3.14)
        assert cm.get('test.float') == 3.14

    def test_register_unsupported_type_raises(self):
        """Should raise TypeError for unsupported types."""
        cm = ConfigManager.instance()
        with pytest.raises(TypeError):
            cm.register('test.list', [])

    def test_set_user_string(self):
        """Should set user string values."""
        cm = ConfigManager.instance()
        cm.register('test.string', 'default')
        cm.set_user('test.string', 'user_value')
        assert cm.get('test.string') == 'user_value'

    def test_set_user_transforms_to_type(self):
        """Should transform user values to registered type."""
        cm = ConfigManager.instance()
        cm.register('test.int', 42)
        cm.set_user('test.int', '100')  # String input
        assert cm.get('test.int') == 100  # Returns int

    def test_set_user_boolean_true_variants(self):
        """Should recognize various true boolean representations."""
        cm = ConfigManager.instance()
        cm.register('test.bool', False)
        
        for val in ['1', 'true', 'True', 'TRUE', 't', 'T', 'on', 'ON', 'yes', 'YES']:
            ConfigManager.reset_instance()
            cm = ConfigManager.instance()
            cm.register('test.bool', False)
            cm.set_user('test.bool', val)
            assert cm.get('test.bool') is True, f"Failed for value: {val}"

    def test_set_user_boolean_false_variants(self):
        """Should recognize various false boolean representations."""
        cm = ConfigManager.instance()
        cm.register('test.bool', True)
        
        for val in ['0', 'false', 'False', 'FALSE', 'f', 'F', 'off', 'OFF', 'no', 'NO']:
            ConfigManager.reset_instance()
            cm = ConfigManager.instance()
            cm.register('test.bool', True)
            cm.set_user('test.bool', val)
            assert cm.get('test.bool') is False, f"Failed for value: {val}"

    def test_set_user_none_is_ignored(self):
        """Setting None should not change value."""
        cm = ConfigManager.instance()
        cm.register('test.string', 'default')
        cm.set_user('test.string', 'new_value')
        cm.set_user('test.string', None)
        assert cm.get('test.string') == 'new_value'

    def test_set_user_unregistered_key_raises(self):
        """Setting unregistered key should raise KeyException."""
        cm = ConfigManager.instance()
        with pytest.raises(ConfigManager.KeyException):
            cm.set_user('unregistered.key', 'value')

    def test_set_user_auto_register(self):
        """auto_register=True should register unknown keys."""
        cm = ConfigManager.instance()
        cm.set_user('new.key', 'value', autoRegister=True)
        assert cm.get('new.key') == 'value'

    def test_reset_user(self):
        """reset_user should revert to default."""
        cm = ConfigManager.instance()
        cm.register('test.string', 'default')
        cm.set_user('test.string', 'modified')
        assert cm.get('test.string') == 'modified'
        cm.reset_user('test.string')
        assert cm.get('test.string') == 'default'

    def test_set_actual(self):
        """set_actual should override user value."""
        cm = ConfigManager.instance()
        cm.register('test.value', 'default')
        cm.set_user('test.value', 'user_value')
        cm.set_actual('test.value', 'actual_value')
        # Actual value takes precedence
        assert cm.get('test.value') == 'actual_value'

    def test_set_with_transform(self):
        """Should apply transform function when committing a user value."""
        cm = ConfigManager.instance()
        cm.register(
            'test.doubled',
            10,
            xform=lambda x: x * 2
        )
        cm.set_user('test.doubled', 5, autoCommit=True)
        # Transform is applied: 5 * 2 = 10
        assert cm.get('test.doubled') == 10

    def test_get_with_default(self):
        """get() should return defaultValue for missing keys."""
        cm = ConfigManager.instance()
        result = cm.get('nonexistent.key', 'fallback')
        assert result == 'fallback'

    def test_invalid_transformation_raises(self):
        """Invalid value transformation should raise TransformException."""
        cm = ConfigManager.instance()
        cm.register('test.int', 42)
        with pytest.raises(ConfigManager.TransformException):
            cm.set_user('test.int', 'not_a_number')


class TestConfigManagerTransient:
    """Test transient (memory-only) configuration values."""

    def test_set_transient(self):
        """Should set transient values."""
        cm = ConfigManager.instance()
        cm.set_transient('trans.key', 'trans_value')
        assert cm.get_transient('trans.key') == 'trans_value'

    def test_get_transient_nonexistent(self):
        """get_transient should return default for missing keys."""
        cm = ConfigManager.instance()
        result = cm.get_transient('missing.key', 'default')
        assert result == 'default'

    def test_transient_any_type(self):
        """Transient values can be any type."""
        cm = ConfigManager.instance()
        test_obj = {'key': [1, 2, 3]}
        cm.set_transient('trans.obj', test_obj)
        assert cm.get_transient('trans.obj') is test_obj

    def test_transient_independent_from_persistent(self):
        """Transient and persistent values should be separate."""
        cm = ConfigManager.instance()
        cm.register('shared.key', 'persistent_default')
        cm.set_transient('shared.key', 'transient_value')
        # Transient and persistent are separate namespaces
        assert cm.get_transient('shared.key') == 'transient_value'
        assert cm.get('shared.key') == 'persistent_default'


class TestConfigManagerThreadSafety:
    """Test thread safety of configuration operations."""

    def test_concurrent_register_and_get(self):
        """Should handle concurrent register and get operations."""
        cm = ConfigManager.instance()
        results = []
        errors = []

        def register_and_get(key: str, value: int):
            try:
                cm.register(f'test.{key}', value)
                result = cm.get(f'test.{key}')
                results.append(result)
            except Exception as e:
                errors.append(e)

        threads = [
            threading.Thread(target=register_and_get, args=(f'key{i}', i))
            for i in range(10)
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"Errors occurred: {errors}"
        assert len(results) == 10
