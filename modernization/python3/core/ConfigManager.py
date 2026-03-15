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
ConfigManager - Python 3 port.

A basic configuration (key/value) manager with persistent and transient storage.
Uses singleton pattern for application-wide access.
"""

import copy
import threading
from typing import Any, Callable, Dict, Optional, Union


# Exceptions

class KeyException(Exception):
    """Raised when an unregistered key is accessed."""
    pass


class TransformException(Exception):
    """Raised when value transformation fails."""
    pass


# ConfigManager Singleton

_config_instance: Optional['ConfigManager'] = None
_config_lock = threading.RLock()


class ConfigManager:
    """
    Configuration manager for persistent and transient variables.
    
    Persistent variables are registered with a default value and optional
    transformation function. They support user-provided values (persisted)
    and actual values (transient, computed).
    
    Transient variables are memory-only and require no registration.
    
    Thread-safe via internal mutex.
    """

    def __init__(self) -> None:
        """Initialize the configuration manager."""
        self._mutex = threading.RLock()
        self._persistent: Dict[str, Dict[str, Any]] = {}
        self._transient: Dict[str, Any] = {}

    # Persistent value management

    @staticmethod
    def _to_bool(v: Any) -> bool:
        """Convert value to boolean."""
        if isinstance(v, (bool, int)):
            return bool(v)
        if isinstance(v, str):
            return v.lower() in ['1', 'true', 't', 'on', 'yes']
        return False

    def register(
        self,
        key: str,
        default: Any,
        dynamic: bool = False,
        xform: Optional[Callable[[Any], Any]] = None
    ) -> None:
        """
        Register a new persistent variable.
        
        Args:
            key: Configuration key name.
            default: Default value (determines type).
            dynamic: Whether changes require restart (False) or take effect immediately.
            xform: Optional transformation function applied to actual values.
        
        Raises:
            Exception: If default value type is unsupported.
        """
        # Determine type and user transformation
        if isinstance(default, str):
            user_xform = str
            fmt = "string"
        elif isinstance(default, bool):
            user_xform = self._to_bool
            fmt = "boolean"
        elif isinstance(default, int):
            user_xform = int
            fmt = "integer"
        elif isinstance(default, float):
            user_xform = float
            fmt = "float"
        else:
            raise TypeError(
                f"Unsupported type for persistent variable {key}: {type(default)}"
            )

        self._mutex.acquire()
        try:
            self._persistent[key] = {
                'default': default,
                'user_xform': user_xform,
                'actual_xform': xform or (lambda x: x),
                'dynamic': dynamic,
                'format': fmt,
                'user_value': None,
                'actual_value': None,
            }
        finally:
            self._mutex.release()

    def set_user(
        self,
        key: str,
        value: Any,
        autoCommit: bool = False,
        autoRegister: bool = False
    ) -> None:
        """
        Set a user-provided value for a persistent variable.
        
        Args:
            key: Configuration key.
            value: New value (None does nothing).
            autoCommit: Whether to immediately make the value actual.
            autoRegister: Whether to register unregistered keys automatically.
        
        Raises:
            KeyException: If key not registered and autoRegister is False.
            TransformException: If value cannot be transformed to the correct type.
        """
        if value is None:
            return

        self._mutex.acquire()
        try:
            if key not in self._persistent and autoRegister:
                self.register(key, value)

            if key not in self._persistent:
                raise KeyException(f"Configuration key '{key}' not registered")

            spec = self._persistent[key]
            try:
                transformed = spec['user_xform'](value)
            except (ValueError, TypeError) as e:
                raise TransformException(
                    f"Cannot transform value {value!r} for key {key}: {e}"
                )

            spec['user_value'] = transformed

            # Auto-commit for static variables on first user-set
            if autoCommit and spec['actual_value'] is None:
                try:
                    spec['actual_value'] = spec['actual_xform'](transformed)
                except Exception as e:
                    raise TransformException(f"Transform failed for {key}: {e}")
        finally:
            self._mutex.release()

    def reset_user(self, key: str) -> None:
        """Reset a user-provided value, reverting to default."""
        self._mutex.acquire()
        try:
            if key in self._persistent:
                self._persistent[key]['user_value'] = None
        finally:
            self._mutex.release()

    def set_actual(self, key: str, value: Any) -> None:
        """
        Set the actual (computed) value for a persistent variable.
        No type constraints; for internal use.
        
        Args:
            key: Configuration key.
            value: New actual value.
        """
        self._mutex.acquire()
        try:
            if key in self._persistent:
                self._persistent[key]['actual_value'] = value
        finally:
            self._mutex.release()

    def get(self, key: str, defaultValue: Any = None) -> Any:
        """
        Get the value of a persistent or transient variable.
        Returns actual value if set, otherwise user value, otherwise default.
        
        Args:
            key: Configuration key.
            defaultValue: Fallback if key not found.
            
        Returns:
            The configuration value or defaultValue if not found.
        """
        self._mutex.acquire()
        try:
            # Check persistent first
            if key in self._persistent:
                spec = self._persistent[key]
                if spec['actual_value'] is not None:
                    return spec['actual_value']
                if spec['user_value'] is not None:
                    return spec['user_value']
                return spec['default']
            
            # Check transient
            if key in self._transient:
                return self._transient[key]
            
            # Return fallback
            return defaultValue
        finally:
            self._mutex.release()

    # Transient value management

    def set_transient(self, key: str, value: Any) -> None:
        """Set a transient (memory-only) variable."""
        self._mutex.acquire()
        try:
            self._transient[key] = value
        finally:
            self._mutex.release()

    def get_transient(self, key: str, defaultValue: Any = None) -> Any:
        """Get a transient variable."""
        self._mutex.acquire()
        try:
            return self._transient.get(key, defaultValue)
        finally:
            self._mutex.release()
    
    def exists(self, key: str) -> bool:
        """
        Check if a configuration key is registered.
        
        Args:
            key: Configuration key.
            
        Returns:
            True if key is registered (persistent or transient), False otherwise.
        """
        self._mutex.acquire()
        try:
            return key in self._persistent or key in self._transient
        finally:
            self._mutex.release()
    
    def set(self, key: str, value: Any) -> None:
        """
        Set a configuration value (convenience method).
        
        For persistent variables, sets the actual value.
        For unregistered keys, creates as transient.
        
        Args:
            key: Configuration key.
            value: Value to set.
        """
        self._mutex.acquire()
        try:
            if key in self._persistent:
                # Set actual value for persistent variable
                self._persistent[key]['actual_value'] = value
            else:
                # Treat as transient
                self._transient[key] = value
        finally:
            self._mutex.release()
    
    @property
    def _config(self) -> Dict[str, Any]:
        """
        Get all configuration (both persistent and transient).
        
        Returns:
            Dictionary of all configuration key/value pairs.
        """
        self._mutex.acquire()
        try:
            result = {}
            # Add persistent variables
            for key, spec in self._persistent.items():
                if spec['actual_value'] is not None:
                    result[key] = spec['actual_value']
                elif spec['user_value'] is not None:
                    result[key] = spec['user_value']
                else:
                    result[key] = spec['default']
            # Add transient variables
            result.update(self._transient)
            return result
        finally:
            self._mutex.release()


# Singleton accessor

def instance() -> ConfigManager:
    """Get or create the global ConfigManager instance."""
    global _config_instance
    if _config_instance is None:
        _config_lock.acquire()
        try:
            if _config_instance is None:
                _config_instance = ConfigManager()
        finally:
            _config_lock.release()
    return _config_instance


def reset_instance() -> None:
    """Reset the singleton (for testing)."""
    global _config_instance
    _config_instance = None
