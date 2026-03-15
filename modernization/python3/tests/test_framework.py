"""
Test Suite for Phase 4 Sprint 2 Components

Comprehensive unit and integration tests for:
- Version management system
- Handler abstraction
- Metadata parsing
- Test execution manager

Run: python -m pytest tests/ -v

Module: modernization/python3/tests/
"""

import sys
import os
from pathlib import Path

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import unittest
import tempfile
from unittest.mock import Mock, patch, MagicMock

from core.TestExecutableVersions import (
    TEVersion, VersionRegistry, VersionLoader, VersionManager
)
from core.TestExecutableHandler import (
    TEHandler, v3Handler, HandlerFactory, ExecutionResult, HandlerState
)
from core.TestExecutableMetadata import (
    TestParameter, TestMetadata, parse_metadata, validate_metadata,
    parse_v3_metadata, parse_ttcn3_metadata
)
from core.TestExecutableManager import (
    TestExecutableManager, ExecutionMonitor, ExecutionStats
)


# ============================================================================
# Version Management Tests
# ============================================================================

class TestVersionRegistry(unittest.TestCase):
    """Test VersionRegistry functionality"""
    
    def setUp(self):
        self.registry = VersionRegistry()
    
    def test_built_in_versions(self):
        """Test that built-in versions are registered"""
        versions = self.registry.list_versions()
        names = [v.name for v in versions]
        
        self.assertIn('v3', names)
        self.assertIn('ttcn3', names)
        self.assertIn('legacy', names)
    
    def test_v3_supported(self):
        """Test that v3 is supported"""
        info = self.registry.get_version('v3')
        self.assertIsNotNone(info)
        self.assertTrue(info.supported)
    
    def test_legacy_not_supported(self):
        """Test that legacy is deprecated"""
        info = self.registry.get_version('legacy')
        self.assertIsNotNone(info)
        self.assertFalse(info.supported)
    
    def test_version_registration(self):
        """Test registering new version"""
        self.registry.register_version(
            name="test_version",
            version=TEVersion.V3,
            handler_class="test.TestHandler",
            parser_func="test.parse_test",
            description="Test version",
        )
        
        info = self.registry.get_version("test_version")
        self.assertIsNotNone(info)
        self.assertEqual(info.name, "test_version")


class TestVersionDetection(unittest.TestCase):
    """Test version detection from content"""
    
    def setUp(self):
        self.registry = VersionRegistry()
    
    def test_detect_v3_python(self):
        """Test v3 detection from Python TestCase"""
        content = """
        from core.TestermanTTCN3 import *
        
        class MyTest(TestCase):
            def body(self):
                setverdict("pass")
        """
        
        version = self.registry.detect_version(content)
        self.assertEqual(version, 'v3')
    
    def test_detect_ttcn3_module(self):
        """Test ttcn3 detection from module syntax"""
        content = """
        module TestModule {
            testcase TC_Example() runs on MTC {
                // test code
            }
        }
        """
        
        version = self.registry.detect_version(content)
        self.assertEqual(version, 'ttcn3')
    
    def test_detect_unknown(self):
        """Test unknown content returns None"""
        content = """
        This is just random text
        with no testable patterns
        """
        
        version = self.registry.detect_version(content)
        self.assertIsNone(version)


class TestVersionManager(unittest.TestCase):
    """Test high-level VersionManager API"""
    
    def setUp(self):
        self.vm = VersionManager()
    
    def test_get_version_info(self):
        """Test getting version info"""
        info = self.vm.get_version_info("v3")
        self.assertIsNotNone(info)
        self.assertEqual(info.name, "v3")
    
    def test_list_supported_versions(self):
        """Test listing supported versions"""
        versions = self.vm.list_supported_versions()
        self.assertIn('v3', versions)
        self.assertIn('ttcn3', versions)
        self.assertNotIn('legacy', versions)  # legacy not supported
    
    def test_validate_ats_file(self):
        """Test ATS file validation"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
class MyTest(TestCase):
    def body(self):
        setverdict("pass")
            """)
            f.flush()
            
            result = self.vm.validate_ats_file(f.name)
            
            self.assertTrue(result['valid'])
            self.assertEqual(result['version'], 'v3')
            
            os.unlink(f.name)


# ============================================================================
# Handler Tests
# ============================================================================

class TestHandlerAbstraction(unittest.TestCase):
    """Test TEHandler abstract interface"""
    
    def test_handler_state_enum(self):
        """Test HandlerState enum"""
        self.assertEqual(HandlerState.IDLE.value, "idle")
        self.assertEqual(HandlerState.RUNNING.value, "running")
        self.assertEqual(HandlerState.COMPLETED.value, "completed")
    
    def test_execution_result(self):
        """Test ExecutionResult dataclass"""
        result = ExecutionResult(
            test_id="test_001",
            version="v3",
            verdict="pass",
            reason="Test passed",
            duration=1.5,
        )
        
        self.assertEqual(result.test_id, "test_001")
        self.assertEqual(result.verdict, "pass")
        self.assertEqual(result.duration, 1.5)


class TestHandlerFactory(unittest.TestCase):
    """Test HandlerFactory"""
    
    def test_create_v3_handler(self):
        """Test creating v3 handler"""
        handler = HandlerFactory.create_handler("v3", test_id="TEST_001")
        self.assertIsNotNone(handler)
        self.assertIsInstance(handler, v3Handler)
    
    def test_supported_versions(self):
        """Test getting supported versions"""
        versions = HandlerFactory.get_supported_versions()
        self.assertIn('v3', versions)
        self.assertIn('ttcn3', versions)


# ============================================================================
# Metadata Parsing Tests
# ============================================================================

class TestMetadataStructures(unittest.TestCase):
    """Test metadata data structures"""
    
    def test_test_parameter(self):
        """Test TestParameter dataclass"""
        param = TestParameter(
            name="TEST_PARAM",
            type="string",
            default="value",
            description="Test parameter"
        )
        
        self.assertEqual(param.name, "TEST_PARAM")
        self.assertEqual(param.type, "string")
        self.assertEqual(param.default, "value")
    
    def test_test_metadata(self):
        """Test TestMetadata dataclass"""
        metadata = TestMetadata(
            name="MyTest",
            version="v3",
            description="Test description",
            timeout=60.0
        )
        
        self.assertEqual(metadata.name, "MyTest")
        self.assertEqual(metadata.version, "v3")
        self.assertIsNotNone(metadata.parameters)


class TestV3MetadataParsing(unittest.TestCase):
    """Test v3 metadata parsing"""
    
    def test_parse_v3_with_docstring(self):
        """Test parsing v3 with docstring"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
class MyTest(TestCase):
    '''
    Test description
    '''
    def body(self):
        setverdict("pass")
            """)
            f.flush()
            
            metadata = parse_v3_metadata(f.name)
            
            self.assertIsNotNone(metadata)
            self.assertEqual(metadata.version, 'v3')
            
            os.unlink(f.name)
    
    def test_parse_nonexistent_file(self):
        """Test parsing non-existent file"""
        metadata = parse_v3_metadata("/nonexistent/file.py")
        self.assertIsNone(metadata)


class TestMetadataValidation(unittest.TestCase):
    """Test metadata validation"""
    
    def test_validate_complete_metadata(self):
        """Test validating complete metadata"""
        metadata = TestMetadata(
            name="MyTest",
            version="v3",
            timeout=60.0
        )
        
        valid, errors = validate_metadata(metadata)
        self.assertTrue(valid)
        self.assertEqual(len(errors), 0)
    
    def test_validate_missing_name(self):
        """Test validation fails for missing name"""
        metadata = TestMetadata(
            name="",
            version="v3",
        )
        
        valid, errors = validate_metadata(metadata)
        self.assertFalse(valid)
        self.assertTrue(any("name" in e.lower() for e in errors))


# ============================================================================
# Test Execution Manager Tests
# ============================================================================

class TestExecutionStats(unittest.TestCase):
    """Test ExecutionStats functionality"""
    
    def test_stats_initialization(self):
        """Test stats initialization"""
        stats = ExecutionStats()
        self.assertEqual(stats.total_tests, 0)
        self.assertEqual(stats.passed, 0)
        self.assertEqual(stats.success_rate(), 0.0)
    
    def test_add_result(self):
        """Test adding result to stats"""
        stats = ExecutionStats()
        result = ExecutionResult(
            test_id="test_001",
            version="v3",
            verdict="pass",
            duration=1.0,
        )
        
        stats.add_result(result)
        
        self.assertEqual(stats.total_tests, 1)
        self.assertEqual(stats.passed, 1)
        self.assertEqual(stats.success_rate(), 1.0)
    
    def test_success_rate_calculation(self):
        """Test success rate calculation"""
        stats = ExecutionStats()
        
        # Add passing result
        stats.add_result(ExecutionResult(
            test_id="test_001",
            version="v3",
            verdict="pass",
            duration=1.0,
        ))
        
        # Add failing result
        stats.add_result(ExecutionResult(
            test_id="test_002",
            version="v3",
            verdict="fail",
            duration=1.0,
        ))
        
        self.assertEqual(stats.total_tests, 2)
        self.assertEqual(stats.passed, 1)
        self.assertEqual(stats.failed, 1)
        self.assertEqual(stats.success_rate(), 0.5)


class TestExecutionMonitor(unittest.TestCase):
    """Test ExecutionMonitor"""
    
    def test_monitor_creation(self):
        """Test monitor creation"""
        monitor = ExecutionMonitor(timeout=5.0)
        self.assertEqual(monitor.timeout, 5.0)
        self.assertFalse(monitor.is_expired())
    
    def test_monitor_start_stop(self):
        """Test monitor start/stop"""
        monitor = ExecutionMonitor(timeout=10.0)
        monitor.start()
        self.assertTrue(monitor.is_running)
        
        monitor.stop()
        self.assertFalse(monitor.is_running)


class TestExecutableManager(unittest.TestCase):
    """Test TestExecutableManager"""
    
    def setUp(self):
        self.manager = TestExecutableManager(timeout_default=30.0)
    
    def test_manager_initialization(self):
        """Test manager initialization"""
        self.assertEqual(self.manager.timeout_default, 30.0)
        self.assertEqual(self.manager.stats.total_tests, 0)
    
    def test_get_statistics(self):
        """Test getting statistics"""
        stats = self.manager.get_statistics()
        self.assertIsNotNone(stats)
        self.assertEqual(stats.total_tests, 0)
    
    def test_get_report(self):
        """Test generating report"""
        report = self.manager.get_report()
        self.assertIn('statistics', report)
        self.assertEqual(report['statistics']['total_tests'], 0)


# ============================================================================
# Integration Tests
# ============================================================================

class TestVersionIntegration(unittest.TestCase):
    """Integration tests for version system"""
    
    def test_full_version_workflow(self):
        """Test complete version detection to handler creation"""
        content = """
class MyTest(TestCase):
    def body(self):
        setverdict("pass")
        """
        
        # Detect version
        vm = VersionManager()
        version = vm.detect_ats_version(content)
        self.assertEqual(version, 'v3')
        
        # Get version info
        info = vm.get_version_info(version)
        self.assertIsNotNone(info)
        
        # Create handler
        handler = vm.get_handler(version)
        self.assertIsNotNone(handler)


# ============================================================================
# Test Runner
# ============================================================================

if __name__ == '__main__':
    # Run all tests
    loader = unittest.TestLoader()
    suite = loader.discover('.', pattern='test_*.py')
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Exit with error code if tests failed
    sys.exit(0 if result.wasSuccessful() else 1)
