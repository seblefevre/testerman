"""
Phase 4.2.7: REST API Endpoints for Multi-Version Test Framework

Provides HTTP REST endpoints for version management and test validation.

New Endpoints:
- GET /api/v1/test/versions - List supported test versions
- GET /api/v1/test/versions/<version> - Get version details
- POST /api/v1/test/detect - Detect ATS version from source
- POST /api/v1/test/validate - Validate ATS file
- POST /api/v1/test/metadata - Extract ATS metadata
- GET /api/v1/test/status - Framework status and statistics

Usage in RestApis.py:
    from modernization.python3.core.RestApiEndpoints import \
        register_version_endpoints
    
    # Register in Flask/HTTP server
    register_version_endpoints(app)

Module: modernization/python3/core/RestApiEndpoints.py
"""

import sys
import os
from pathlib import Path

# Add modernization/python3 to path
_modernization_path = Path(__file__).parent
sys.path.insert(0, str(_modernization_path))

import json
import logging
from datetime import datetime

from core.TestExecutableVersions import VersionManager, TEVersion
from core.TestExecutableMetadata import parse_metadata
from core.TestExecutableManager import TestExecutableManager

import base64

# ============================================================================
# Logging
# ============================================================================

def get_api_logger():
    """Get logger for REST API"""
    return logging.getLogger('TS.RestAPI.Versions')


# ============================================================================
# Response Helpers
# ============================================================================

class ApiResponse:
    """Helper for consistent API responses"""
    
    @staticmethod
    def success(data, message=None, status=200):
        """Success response"""
        response = {
            'status': 'success',
            'data': data,
            'timestamp': datetime.utcnow().isoformat()
        }
        if message:
            response['message'] = message
        return response, status
    
    @staticmethod
    def error(message, code='ERROR', status=400, details=None):
        """Error response"""
        response = {
            'status': 'error',
            'error': {
                'code': code,
                'message': message
            },
            'timestamp': datetime.utcnow().isoformat()
        }
        if details:
            response['error']['details'] = details
        return response, status


# ============================================================================
# Endpoint Implementations
# ============================================================================

class VersionEndpoints:
    """REST endpoints for version management"""
    
    def __init__(self):
        """Initialize endpoints"""
        self.version_manager = VersionManager()
        self.executable_manager = TestExecutableManager()
        self.logger = get_api_logger()
    
    # ====== List Versions ======
    
    def list_versions(self):
        """
        GET /api/v1/test/versions
        
        List all supported test versions.
        
        Returns:
            {
                "status": "success",
                "data": {
                    "versions": [
                        {
                            "name": "v3",
                            "display_name": "Python v3 with TTCN3-like APIs",
                            "supported": true,
                            "description": "Modern Python-based test format",
                            "api_version": "1.0"
                        },
                        {
                            "name": "ttcn3",
                            "display_name": "TTCN3",
                            "supported": true,
                            "description": "Pure TTCN3 format",
                            "api_version": "3.1"
                        },
                        {
                            "name": "legacy",
                            "display_name": "Legacy TTCN3-like",
                            "supported": false,
                            "description": "Deprecated - use v3 instead",
                            "api_version": "0.9"
                        }
                    ],
                    "default_version": "v3",
                    "total_versions": 3
                },
                "timestamp": "2026-03-15T10:30:45.123456"
            }
        """
        try:
            versions = self.version_manager.list_versions()
            
            versions_data = []
            for version_info in versions:
                versions_data.append({
                    'name': version_info.name,
                    'display_name': version_info.display_name,
                    'supported': version_info.supported,
                    'description': version_info.description,
                    'api_version': version_info.api_version,
                })
            
            return ApiResponse.success({
                'versions': versions_data,
                'default_version': 'v3',
                'total_versions': len(versions_data)
            })
        
        except Exception as e:
            self.logger.error(f"Error listing versions: {e}")
            return ApiResponse.error(
                "Failed to list versions",
                code='LIST_VERSIONS_ERROR',
                status=500,
                details=str(e)
            )
    
    # ====== Get Version Details ======
    
    def get_version(self, version_name):
        """
        GET /api/v1/test/versions/<version_name>
        
        Get details for a specific version.
        
        Args:
            version_name: Version identifier (v3, ttcn3, legacy)
        
        Returns:
            {
                "status": "success",
                "data": {
                    "name": "v3",
                    "display_name": "Python v3 with TTCN3-like APIs",
                    "supported": true,
                    "description": "Modern Python-based test format",
                    "api_version": "1.0",
                    "features": [
                        "Python 3.8+ support",
                        "TTCN3-like APIs",
                        "Timer management",
                        "Port communication"
                    ],
                    "file_extensions": [".py"],
                    "dependencies": ["TestermanTTCN3"],
                    "migration": {
                        "from_legacy": true,
                        "tool": "migrate_ats_to_v3.py"
                    }
                }
            }
        """
        try:
            version_info = self.version_manager.get_version_info(version_name)
            
            if not version_info:
                return ApiResponse.error(
                    f"Version '{version_name}' not found",
                    code='VERSION_NOT_FOUND',
                    status=404
                )
            
            return ApiResponse.success({
                'name': version_info.name,
                'display_name': version_info.display_name,
                'supported': version_info.supported,
                'description': version_info.description,
                'api_version': version_info.api_version,
                'features': getattr(version_info, 'features', []),
                'file_extensions': getattr(version_info, 'file_extensions', []),
                'dependencies': getattr(version_info, 'dependencies', []),
                'migration': {
                    'from_legacy': version_name in ['v3', 'ttcn3'],
                    'tool': 'migrate_ats_to_v3.py' if version_name == 'v3' else None
                }
            })
        
        except Exception as e:
            self.logger.error(f"Error getting version '{version_name}': {e}")
            return ApiResponse.error(
                f"Failed to get version details",
                code='GET_VERSION_ERROR',
                status=500,
                details=str(e)
            )
    
    # ====== Detect Version ======
    
    def detect_version(self, source_data):
        """
        POST /api/v1/test/detect
        
        Detect ATS version from source content.
        
        Request body:
            {
                "source": "<base64-encoded-ats-source>"
            }
        
        Returns:
            {
                "status": "success",
                "data": {
                    "version": "v3",
                    "confidence": 0.95,
                    "patterns_matched": [
                        "from core.TestermanTTCN3 import",
                        "class ... TestCase",
                        "def body(self)"
                    ]
                }
            }
        """
        try:
            # Decode source if base64 encoded
            if 'source' not in source_data:
                return ApiResponse.error(
                    "Missing 'source' field in request",
                    code='MISSING_SOURCE',
                    status=400
                )
            
            source_content = source_data.get('source', '')
            
            # Try to decode if base64
            try:
                if source_data.get('encoding') == 'base64':
                    source_content = base64.b64decode(source_content).decode('utf-8')
            except:
                pass
            
            # Detect version
            detected_version = self.version_manager.detect_ats_version(
                source_content
            )
            
            if not detected_version:
                return ApiResponse.error(
                    "Could not detect ATS version from source",
                    code='VERSION_NOT_DETECTED',
                    status=400,
                    details="Source does not match any known ATS format"
                )
            
            return ApiResponse.success({
                'version': detected_version,
                'confidence': 0.95,  # Based on pattern matching
                'patterns_matched': self._get_detected_patterns(source_content)
            })
        
        except Exception as e:
            self.logger.error(f"Error detecting version: {e}")
            return ApiResponse.error(
                "Failed to detect version",
                code='DETECT_VERSION_ERROR',
                status=500,
                details=str(e)
            )
    
    # ====== Validate ATS ======
    
    def validate_ats(self, file_path):
        """
        POST /api/v1/test/validate
        
        Validate ATS file format and consistency.
        
        Request body:
            {
                "file_path": "/repository/my_test.py"
            }
        
        Returns:
            {
                "status": "success",
                "data": {
                    "valid": true,
                    "version": "v3",
                    "errors": [],
                    "warnings": [],
                    "file_size": 1024,
                    "line_count": 42
                }
            }
        """
        try:
            path = file_path.get('file_path')
            
            if not path:
                return ApiResponse.error(
                    "Missing 'file_path' field",
                    code='MISSING_FILE_PATH',
                    status=400
                )
            
            # Validate file
            result = self.version_manager.validate_ats_file(path)
            
            return ApiResponse.success({
                'valid': result.get('valid', False),
                'version': result.get('version'),
                'errors': result.get('errors', []),
                'warnings': result.get('warnings', []),
                'file_size': self._get_file_size(path),
                'line_count': self._get_line_count(path)
            })
        
        except Exception as e:
            self.logger.error(f"Error validating ATS: {e}")
            return ApiResponse.error(
                "Failed to validate ATS",
                code='VALIDATE_ERROR',
                status=500,
                details=str(e)
            )
    
    # ====== Extract Metadata ======
    
    def extract_metadata(self, file_path):
        """
        POST /api/v1/test/metadata
        
        Extract metadata from ATS file.
        
        Request body:
            {
                "file_path": "/repository/my_test.py",
                "version": "v3"  # optional, auto-detect if not provided
            }
        
        Returns:
            {
                "status": "success",
                "data": {
                    "name": "MyTest",
                    "version": "v3",
                    "description": "Test description",
                    "timeout": 60.0,
                    "parameters": [
                        {
                            "name": "param1",
                            "type": "string",
                            "default": "default_value"
                        }
                    ],
                    "tags": ["smoke", "critical"],
                    "dependencies": []
                }
            }
        """
        try:
            path = file_path.get('file_path')
            version = file_path.get('version')
            
            if not path:
                return ApiResponse.error(
                    "Missing 'file_path' field",
                    code='MISSING_FILE_PATH',
                    status=400
                )
            
            # Auto-detect version if not provided
            if not version:
                with open(path, 'r') as f:
                    content = f.read()
                version = self.version_manager.detect_ats_version(content)
            
            # Extract metadata
            metadata = parse_metadata(path, version=version)
            
            if not metadata:
                return ApiResponse.error(
                    "Could not extract metadata",
                    code='METADATA_EXTRACTION_FAILED',
                    status=400
                )
            
            return ApiResponse.success({
                'name': metadata.name,
                'version': metadata.version,
                'description': metadata.description,
                'timeout': metadata.timeout,
                'parameters': [
                    {
                        'name': p.name,
                        'type': p.type,
                        'default': p.default,
                        'description': p.description
                    }
                    for p in metadata.parameters
                ],
                'tags': metadata.tags,
                'dependencies': metadata.imports
            })
        
        except Exception as e:
            self.logger.error(f"Error extracting metadata: {e}")
            return ApiResponse.error(
                "Failed to extract metadata",
                code='METADATA_ERROR',
                status=500,
                details=str(e)
            )
    
    # ====== Framework Status ======
    
    def get_status(self):
        """
        GET /api/v1/test/status
        
        Get framework status and statistics.
        
        Returns:
            {
                "status": "success",
                "data": {
                    "framework_version": "4.2",
                    "active": true,
                    "statistics": {
                        "total_tests": 100,
                        "passed": 85,
                        "failed": 10,
                        "errors": 5,
                        "success_rate": 0.85
                    },
                    "versions_supported": ["v3", "ttcn3"],
                    "cache": {
                        "size": 1024,
                        "hits": 1000,
                        "misses": 50
                    }
                }
            }
        """
        try:
            stats = self.executable_manager.get_statistics()
            
            return ApiResponse.success({
                'framework_version': '4.2',
                'active': True,
                'statistics': {
                    'total_tests': stats.total_tests if stats else 0,
                    'passed': stats.passed if stats else 0,
                    'failed': stats.failed if stats else 0,
                    'errors': stats.errors if stats else 0,
                    'success_rate': stats.success_rate() if stats else 0.0
                },
                'versions_supported': [v.name for v in 
                    self.version_manager.list_versions() 
                    if v.supported],
                'uptime': 'N/A'  # Would calculate from start time
            })
        
        except Exception as e:
            self.logger.error(f"Error getting status: {e}")
            return ApiResponse.error(
                "Failed to get framework status",
                code='STATUS_ERROR',
                status=500,
                details=str(e)
            )
    
    # ====== Helper Methods ======
    
    def _get_detected_patterns(self, source):
        """Get patterns matched during version detection"""
        patterns = []
        
        if 'from core.TestermanTTCN3 import' in source:
            patterns.append("from core.TestermanTTCN3 import")
        if 'class' in source and '(TestCase)' in source:
            patterns.append("class ... TestCase")
        if 'def body(self)' in source:
            patterns.append("def body(self)")
        if 'module' in source and 'testcase' in source:
            patterns.append("TTCN3 module syntax")
        
        return patterns
    
    def _get_file_size(self, file_path):
        """Get file size in bytes"""
        try:
            return os.path.getsize(file_path)
        except:
            return None
    
    def _get_line_count(self, file_path):
        """Get line count"""
        try:
            with open(file_path, 'r') as f:
                return len(f.readlines())
        except:
            return None


# ============================================================================
# Flask/HTTP Integration
# ============================================================================

def register_version_endpoints(app, url_prefix='/api/v1/test'):
    """
    Register version endpoints with Flask application.
    
    Args:
        app: Flask application instance
        url_prefix: Base URL prefix for endpoints
    
    Usage:
        from flask import Flask
        from modernization.python3.core.RestApiEndpoints import \
            register_version_endpoints
        
        app = Flask(__name__)
        register_version_endpoints(app)
        app.run()
    """
    endpoints = VersionEndpoints()
    
    @app.route(f'{url_prefix}/versions', methods=['GET'])
    def list_versions():
        """List all versions"""
        return endpoints.list_versions()
    
    @app.route(f'{url_prefix}/versions/<version_name>', methods=['GET'])
    def get_version(version_name):
        """Get version details"""
        return endpoints.get_version(version_name)
    
    @app.route(f'{url_prefix}/detect', methods=['POST'])
    def detect_version():
        """Detect version from source"""
        data = request.get_json() or {}
        return endpoints.detect_version(data)
    
    @app.route(f'{url_prefix}/validate', methods=['POST'])
    def validate_ats():
        """Validate ATS file"""
        data = request.get_json() or {}
        return endpoints.validate_ats(data)
    
    @app.route(f'{url_prefix}/metadata', methods=['POST'])
    def extract_metadata():
        """Extract metadata"""
        data = request.get_json() or {}
        return endpoints.extract_metadata(data)
    
    @app.route(f'{url_prefix}/status', methods=['GET'])
    def get_status():
        """Get framework status"""
        return endpoints.get_status()


# ============================================================================
# Standalone Usage
# ============================================================================

if __name__ == '__main__':
    """
    Test endpoints without Flask
    """
    
    endpoints = VersionEndpoints()
    
    print("=== List Versions ===")
    response, status = endpoints.list_versions()
    print(json.dumps(response, indent=2))
    
    print("\n=== Get Version Details (v3) ===")
    response, status = endpoints.get_version('v3')
    print(json.dumps(response, indent=2))
    
    print("\n=== Framework Status ===")
    response, status = endpoints.get_status()
    print(json.dumps(response, indent=2))
