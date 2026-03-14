#!/usr/bin/env python3
# -*- coding: utf-8 -*-
##
# This file is part of Testerman, a test automation system.
# Copyright (c) 2008,2009,2010 Sebastien Lefevre and other contributors
#
# This program is free software; you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free Software
# Foundation; either version 2 of the License, or (at your option) any later
# version.
# This program is distributed in the hope that it will be useful, but WITHOUT
# ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE.  See the GNU General Public License for more
# details.
##

"""
CounterManager - Python 3 port.

A simple thread-safe counter manager for tracking metrics and identifiers.
"""

import threading
from typing import Dict, Optional


class CounterManager:
    """
    A thread-safe manager for named counters.
    
    Provides atomic increment, decrement, and value retrieval operations
    suitable for tracking metrics, job IDs, and other counters.
    """

    def __init__(self) -> None:
        """Initialize the counter manager."""
        self._counters: Dict[str, int] = {}
        self._lock = threading.RLock()

    def increment(self, counter_name: str, delta: int = 1) -> int:
        """
        Increment a counter by delta.
        
        Args:
            counter_name: Name of the counter.
            delta: Amount to increment (default 1).
            
        Returns:
            int: The new counter value after increment.
        """
        self._lock.acquire()
        try:
            if counter_name not in self._counters:
                self._counters[counter_name] = 0
            self._counters[counter_name] += delta
            return self._counters[counter_name]
        finally:
            self._lock.release()

    def decrement(self, counter_name: str, delta: int = 1) -> int:
        """
        Decrement a counter by delta.
        
        Args:
            counter_name: Name of the counter.
            delta: Amount to decrement (default 1).
            
        Returns:
            int: The new counter value after decrement.
        """
        return self.increment(counter_name, -delta)

    def set(self, counter_name: str, value: int) -> None:
        """
        Set a counter to a specific value.
        
        Args:
            counter_name: Name of the counter.
            value: Value to set.
        """
        self._lock.acquire()
        try:
            self._counters[counter_name] = value
        finally:
            self._lock.release()

    def get(self, counter_name: str, defaultValue: int = 0) -> int:
        """
        Get the current value of a counter.
        
        Args:
            counter_name: Name of the counter.
            defaultValue: Value to return if counter doesn't exist.
            
        Returns:
            int: The counter value or defaultValue if not found.
        """
        self._lock.acquire()
        try:
            return self._counters.get(counter_name, defaultValue)
        finally:
            self._lock.release()

    def reset(self, counter_name: str) -> None:
        """
        Reset a counter to zero.
        
        Args:
            counter_name: Name of the counter.
        """
        self.set(counter_name, 0)

    def clear(self) -> None:
        """Clear all counters."""
        self._lock.acquire()
        try:
            self._counters.clear()
        finally:
            self._lock.release()

    def get_all(self) -> Dict[str, int]:
        """
        Get a snapshot of all counters.
        
        Returns:
            dict: A copy of all current counter values.
        """
        self._lock.acquire()
        try:
            return dict(self._counters)
        finally:
            self._lock.release()


# Singleton instance
_counter_manager: Optional[CounterManager] = None
_counter_lock = threading.RLock()


def instance() -> CounterManager:
    """Get or create the global CounterManager instance."""
    global _counter_manager
    if _counter_manager is None:
        _counter_lock.acquire()
        try:
            if _counter_manager is None:
                _counter_manager = CounterManager()
        finally:
            _counter_lock.release()
    return _counter_manager
