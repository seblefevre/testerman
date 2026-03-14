#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for CounterManager.
"""

import os
import pytest
import threading

import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from core import CounterManager


@pytest.fixture(autouse=True)
def reset_counter_manager():
    """Reset counter manager singleton before each test."""
    CounterManager.reset_instance = lambda: None
    # Force a fresh instance by deleting the module attribute
    if hasattr(CounterManager, '_counter_manager'):
        CounterManager._counter_manager = None
    yield


class TestCounterManager:
    """Test CounterManager functionality."""

    def test_increment_default(self):
        """Increment should add 1 by default."""
        cm = CounterManager.instance()
        result = cm.increment('test.counter')
        assert result == 1

    def test_increment_with_delta(self):
        """Increment should add the specified delta."""
        cm = CounterManager.instance()
        result = cm.increment('test.counter', 5)
        assert result == 5

    def test_increment_multiple_times(self):
        """Multiple increments should accumulate."""
        cm = CounterManager.instance()
        cm.increment('test.counter', 1)
        cm.increment('test.counter', 2)
        result = cm.increment('test.counter', 3)
        assert result == 6

    def test_decrement_default(self):
        """Decrement should subtract 1 by default."""
        cm = CounterManager.instance()
        cm.increment('test.counter', 10)
        result = cm.decrement('test.counter')
        assert result == 9

    def test_decrement_with_delta(self):
        """Decrement should subtract the specified delta."""
        cm = CounterManager.instance()
        cm.increment('test.counter', 10)
        result = cm.decrement('test.counter', 3)
        assert result == 7

    def test_set_value(self):
        """set() should set counter to specific value."""
        cm = CounterManager.instance()
        cm.set('test.counter', 42)
        assert cm.get('test.counter') == 42

    def test_get_default_value(self):
        """get() should return default for nonexistent counter."""
        cm = CounterManager.instance()
        result = cm.get('nonexistent.counter', 99)
        assert result == 99

    def test_get_existing_counter(self):
        """get() should return correct counter value."""
        cm = CounterManager.instance()
        cm.increment('test.counter', 5)
        result = cm.get('test.counter')
        assert result == 5

    def test_reset_counter(self):
        """reset() should set counter to zero."""
        cm = CounterManager.instance()
        cm.increment('test.counter', 10)
        cm.reset('test.counter')
        assert cm.get('test.counter') == 0

    def test_clear_all(self):
        """clear() should remove all counters."""
        cm = CounterManager.instance()
        cm.increment('counter1', 5)
        cm.increment('counter2', 10)
        cm.clear()
        assert cm.get('counter1') == 0
        assert cm.get('counter2') == 0

    def test_get_all(self):
        """get_all() should return snapshot of all counters."""
        cm = CounterManager.instance()
        cm.increment('counter1', 5)
        cm.increment('counter2', 10)
        cm.increment('counter3', 15)
        
        all_counters = cm.get_all()
        assert all_counters['counter1'] == 5
        assert all_counters['counter2'] == 10
        assert all_counters['counter3'] == 15

    def test_get_all_returns_copy(self):
        """get_all() should return a copy, not reference."""
        cm = CounterManager.instance()
        cm.increment('test.counter', 5)
        
        all_counters = cm.get_all()
        all_counters['test.counter'] = 999
        
        # Original should be unchanged
        assert cm.get('test.counter') == 5

    def test_multiple_counters(self):
        """Should handle multiple independent counters."""
        cm = CounterManager.instance()
        cm.increment('counter_a', 10)
        cm.increment('counter_b', 20)
        cm.increment('counter_c', 30)
        
        assert cm.get('counter_a') == 10
        assert cm.get('counter_b') == 20
        assert cm.get('counter_c') == 30


class TestCounterManagerSingleton:
    """Test singleton pattern."""

    def test_instance_returns_same_object(self):
        """instance() should return same object on multiple calls."""
        cm1 = CounterManager.instance()
        cm2 = CounterManager.instance()
        assert cm1 is cm2


class TestCounterManagerThreadSafety:
    """Test thread safety."""

    def test_concurrent_increments(self):
        """Concurrent increments should be atomic."""
        cm = CounterManager.instance()
        counter_name = 'concurrent.test'
        num_threads = 10
        increments_per_thread = 100

        def increment_many():
            for _ in range(increments_per_thread):
                cm.increment(counter_name)

        threads = [
            threading.Thread(target=increment_many)
            for _ in range(num_threads)
        ]
        
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        # Should have exactly num_threads * increments_per_thread
        expected = num_threads * increments_per_thread
        assert cm.get(counter_name) == expected

    def test_concurrent_mixed_operations(self):
        """Mixed operations should maintain consistency."""
        cm = CounterManager.instance()
        counter_name = 'mixed.test'
        
        errors = []

        def mixed_ops():
            try:
                for _ in range(50):
                    cm.increment(counter_name)
                    cm.decrement(counter_name)
                    cm.get(counter_name)
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=mixed_ops) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0
        # After 50 increments and 50 decrements per thread, should be 0
        assert cm.get(counter_name) == 0
