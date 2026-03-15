"""
Test Executable Version Management System

Manages multiple TE versions (v3, ttcn3, future) and routes execution to the 
appropriate handler based on ATS metadata and version detection.

Module: modernization/python3/core/TestExecutableVersions.py
"""

import re
import importlib.util
from typing import Dict, List, Optional, Any, Type, Callable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path


# ============================================================================
# Version Definitions
# ============================================================================

class TEVersion(Enum):
    """Supported Test Executable versions"""
    V3 = "v3"           # Legacy Python + TTCN3-like APIs
    TTCN3 = "ttcn3"     # Pure TTCN3 (future)
    LEGACY = "legacy"   # Very old format (deprecated)


@dataclass
class VersionInfo:
    """Information about a TE version"""
    name: str
    version: TEVersion
    handler_class: str  # Fully qualified class name
    parser_func: str    # Metadata parser function
    description: str
    supported: bool = True
    deprecation_warning: Optional[str] = None


# ============================================================================
# Version Registry
# ============================================================================

class VersionRegistry:
    """
    Central registry for supported TE versions.
    
    Manages:
    - Version metadata and capabilities
    - Handler mapping
    - Version auto-detection rules
    - Version compatibility checks
    """
    
    def __init__(self):
        """Initialize version registry with built-in versions"""
        self.versions: Dict[str, VersionInfo] = {}
        self.handlers: Dict[str, Type] = {}
        self.parsers: Dict[str, Callable] = {}
        self.detection_rules: List[tuple] = []
        
        # Register built-in versions
        self._register_builtin_versions()
    
    def _register_builtin_versions(self):
        """Register standard TE versions"""
        
        # v3: Legacy Python + TTCN3-like API
        self.register_version(
            name="v3",
            version=TEVersion.V3,
            handler_class="core.TestExecutableHandler.v3Handler",
            parser_func="core.TestExecutableMetadata.parse_v3_metadata",
            description="Legacy Python with TTCN3-like APIs (Python3 ported)",
            detection_rules=[
                (r'class\s+\w+\s*\(\s*TestCase\s*\):', 'python_testcase'),
                (r'from\s+TestermanTTCN3\s+import', 'ttcn3_like_import'),
            ]
        )
        
        # ttcn3: Pure TTCN3 (future)
        self.register_version(
            name="ttcn3",
            version=TEVersion.TTCN3,
            handler_class="core.TestExecutableHandler.ttcn3Handler",
            parser_func="core.TestExecutableMetadata.parse_ttcn3_metadata",
            description="Pure TTCN3 syntax (future support)",
            detection_rules=[
                (r'^\s*module\s+\w+\s*{', 'ttcn3_module'),
                (r'^\s*testcase\s+\w+', 'ttcn3_testcase'),
            ]
        )
        
        # legacy: Very old format (deprecated)
        self.register_version(
            name="legacy",
            version=TEVersion.LEGACY,
            handler_class="core.TestExecutableHandler.legacyHandler",
            parser_func="core.TestExecutableMetadata.parse_legacy_metadata",
            description="Deprecated legacy format",
            supported=False,
            deprecation_warning="Legacy format is deprecated. Please migrate to v3.",
            detection_rules=[
                (r'^\s*#.*\|.*\|.*', 'legacy_pipe_format'),
            ]
        )
    
    def register_version(
        self,
        name: str,
        version: TEVersion,
        handler_class: str,
        parser_func: str,
        description: str,
        supported: bool = True,
        deprecation_warning: Optional[str] = None,
        detection_rules: Optional[List[tuple]] = None,
    ):
        """
        Register a new TE version
        
        Args:
            name: Version identifier (e.g., "v3", "ttcn3")
            version: TEVersion enum
            handler_class: Fully qualified handler class name
            parser_func: Fully qualified metadata parser function
            description: Human-readable description
            supported: Whether this version is actively supported
            deprecation_warning: Warning if version is deprecated
            detection_rules: List of (regex_pattern, rule_name) for auto-detection
        """
        info = VersionInfo(
            name=name,
            version=version,
            handler_class=handler_class,
            parser_func=parser_func,
            description=description,
            supported=supported,
            deprecation_warning=deprecation_warning,
        )
        
        self.versions[name] = info
        
        if detection_rules:
            for pattern, rule_name in detection_rules:
                self.detection_rules.append((name, pattern, rule_name))
    
    def get_version(self, name: str) -> Optional[VersionInfo]:
        """Get version info by name"""
        return self.versions.get(name)
    
    def list_versions(self, supported_only: bool = False) -> List[VersionInfo]:
        """List all registered versions"""
        versions = list(self.versions.values())
        if supported_only:
            versions = [v for v in versions if v.supported]
        return versions
    
    def detect_version(self, ats_content: str) -> Optional[str]:
        """
        Auto-detect TE version from ATS content
        
        Returns version name or None if detection fails
        """
        content_lines = ats_content.split('\n')
        
        # Check each detection rule
        scores: Dict[str, int] = {}
        
        for version_name, pattern, rule_name in self.detection_rules:
            regex = re.compile(pattern, re.MULTILINE)
            matches = regex.findall(ats_content)
            if matches:
                scores[version_name] = scores.get(version_name, 0) + len(matches)
        
        if not scores:
            return None
        
        # Return highest-scoring version
        best_version = max(scores.items(), key=lambda x: x[1])[0]
        return best_version
    
    def detect_version_from_metadata(
        self,
        metadata: Dict[str, Any]
    ) -> Optional[str]:
        """Detect version from parsed metadata"""
        if 'version' in metadata:
            version_str = metadata['version'].lower()
            if version_str in self.versions:
                return version_str
        
        return None
    
    def is_supported(self, version_name: str) -> bool:
        """Check if version is supported"""
        info = self.get_version(version_name)
        return info and info.supported
    
    def get_deprecation_warning(self, version_name: str) -> Optional[str]:
        """Get deprecation warning if any"""
        info = self.get_version(version_name)
        return info and info.deprecation_warning


# ============================================================================
# Version Loader
# ============================================================================

class VersionLoader:
    """
    Loads TE handlers for specific versions.
    
    Handles dynamic module loading and handler instantiation.
    """
    
    def __init__(self, registry: VersionRegistry):
        self.registry = registry
        self.loaded_handlers: Dict[str, Type] = {}
    
    def load_handler(self, version_name: str) -> Optional[Type]:
        """
        Load handler class for a specific version
        
        Args:
            version_name: Version identifier (e.g., "v3")
        
        Returns:
            Handler class or None if loading fails
        """
        if version_name in self.loaded_handlers:
            return self.loaded_handlers[version_name]
        
        version_info = self.registry.get_version(version_name)
        if not version_info:
            return None
        
        # Parse fully qualified class name
        module_path, class_name = version_info.handler_class.rsplit('.', 1)
        
        try:
            # Dynamic import
            module = importlib.import_module(module_path)
            handler_class = getattr(module, class_name)
            
            self.loaded_handlers[version_name] = handler_class
            return handler_class
            
        except (ImportError, AttributeError) as e:
            print(f"Failed to load handler for {version_name}: {e}")
            return None
    
    def load_parser(self, version_name: str) -> Optional[Callable]:
        """
        Load metadata parser for a specific version
        
        Args:
            version_name: Version identifier
        
        Returns:
            Parser function or None if loading fails
        """
        version_info = self.registry.get_version(version_name)
        if not version_info:
            return None
        
        # Parse fully qualified function name
        module_path, func_name = version_info.parser_func.rsplit('.', 1)
        
        try:
            # Dynamic import
            module = importlib.import_module(module_path)
            parser_func = getattr(module, func_name)
            
            return parser_func
            
        except (ImportError, AttributeError) as e:
            print(f"Failed to load parser for {version_name}: {e}")
            return None
    
    def get_handler_instance(
        self,
        version_name: str,
        **kwargs
    ) -> Optional[object]:
        """
        Get an instance of the handler for a version
        
        Args:
            version_name: Version identifier
            **kwargs: Arguments to pass to handler constructor
        
        Returns:
            Handler instance or None if loading fails
        """
        handler_class = self.load_handler(version_name)
        if not handler_class:
            return None
        
        try:
            return handler_class(**kwargs)
        except Exception as e:
            print(f"Failed to instantiate handler for {version_name}: {e}")
            return None


# ============================================================================
# Version Manager (Main API)
# ============================================================================

class VersionManager:
    """
    High-level API for version management.
    
    Provides unified interface for:
    - Version detection
    - Handler loading and execution
    - Version compatibility checks
    - Migration support
    """
    
    def __init__(self):
        self.registry = VersionRegistry()
        self.loader = VersionLoader(self.registry)
    
    def detect_ats_version(self, ats_content: str) -> Optional[str]:
        """Detect ATS version from content"""
        return self.registry.detect_version(ats_content)
    
    def get_version_info(self, version_name: str) -> Optional[VersionInfo]:
        """Get information about a version"""
        return self.registry.get_version(version_name)
    
    def list_supported_versions(self) -> List[str]:
        """List all supported version names"""
        return [
            v.name for v in self.registry.list_versions(supported_only=True)
        ]
    
    def is_version_supported(self, version_name: str) -> bool:
        """Check if a version is supported"""
        return self.registry.is_supported(version_name)
    
    def get_handler(self, version_name: str, **kwargs) -> Optional[object]:
        """Get handler instance for a version"""
        return self.loader.get_handler_instance(version_name, **kwargs)
    
    def validate_ats_file(
        self,
        ats_path: str
    ) -> Dict[str, Any]:
        """
        Validate an ATS file
        
        Returns:
            {
                'valid': bool,
                'version': str,
                'errors': [str],
                'warnings': [str],
            }
        """
        try:
            with open(ats_path, 'r') as f:
                content = f.read()
        except IOError as e:
            return {
                'valid': False,
                'version': None,
                'errors': [f"Cannot read file: {e}"],
                'warnings': [],
            }
        
        detected_version = self.detect_ats_version(content)
        
        result = {
            'valid': True,
            'version': detected_version,
            'errors': [],
            'warnings': [],
        }
        
        if not detected_version:
            result['valid'] = False
            result['errors'].append("Could not detect ATS version")
            return result
        
        if not self.is_version_supported(detected_version):
            result['valid'] = False
            warning = self.registry.get_deprecation_warning(detected_version)
            if warning:
                result['warnings'].append(warning)
            result['errors'].append(f"Version {detected_version} not supported")
            return result
        
        return result


# ============================================================================
# Module Export
# ============================================================================

# Global version manager instance
_global_version_manager = None


def get_version_manager() -> VersionManager:
    """Get global version manager instance"""
    global _global_version_manager
    if _global_version_manager is None:
        _global_version_manager = VersionManager()
    return _global_version_manager


__all__ = [
    'TEVersion',
    'VersionInfo',
    'VersionRegistry',
    'VersionLoader',
    'VersionManager',
    'get_version_manager',
]
