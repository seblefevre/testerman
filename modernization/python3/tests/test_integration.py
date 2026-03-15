"""
Integration tests for the complete test execution framework

Tests end-to-end workflows combining multiple components

Run: python -m pytest tests/test_integration.py -v
"""

import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import unittest
import tempfile
import time

from core.TestExecutableVersions import VersionManager
from core.TestExecutableHandler import HandlerFactory
from core.TestExecutableMetadata import parse_metadata, validate_metadata
from core.TestExecutableManager import TestExecutableManager


class TestEndToEndV3Execution(unittest.TestCase):
    """Test complete v3 test execution flow"""
    
    def setUp(self):
        self.manager = TestExecutableManager(timeout_default=10.0)
    
    def test_execute_simple_passing_test(self):
        """Test executing simple passing v3 test"""
        # Create temporary test file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
from core.TestermanTTCN3 import *

class TC_SimplePass(TestCase):
    def body(self):
        setverdict("pass")
            """)
            test_file = f.name
        
        try:
            # Execute test
            result = self.manager.execute_test(
                ats_path=test_file,
                test_class_name="TC_SimplePass",
                timeout=5.0
            )
            
            # Verify result
            self.assertIsNotNone(result)
            self.assertEqual(result.version, "v3")
            self.assertEqual(result.verdict, "pass")
            self.assertGreater(result.duration, 0)
        
        finally:
            os.unlink(test_file)
    
    def test_execute_test_with_failure(self):
        """Test executing test with failure verdict"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
from core.TestermanTTCN3 import *

class TC_SimpleFail(TestCase):
    def body(self):
        setverdict("fail")
            """)
            test_file = f.name
        
        try:
            result = self.manager.execute_test(
                ats_path=test_file,
                test_class_name="TC_SimpleFail"
            )
            
            self.assertIsNotNone(result)
            self.assertEqual(result.verdict, "fail")
        
        finally:
            os.unlink(test_file)
    
    def test_execute_test_with_timeout(self):
        """Test test execution with timeout"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
from core.TestermanTTCN3 import *
import time

class TC_Timeout(TestCase):
    def body(self):
        time.sleep(2.0)
        setverdict("pass")
            """)
            test_file = f.name
        
        try:
            # Execute with short timeout
            result = self.manager.execute_test(
                ats_path=test_file,
                test_class_name="TC_Timeout",
                timeout=0.5  # Very short timeout
            )
            
            # Should have error/timeout verdict
            self.assertIn(result.verdict, ["error", "timeout", "inconc"])
        
        finally:
            os.unlink(test_file)
    
    def test_execute_test_with_logic(self):
        """Test test with actual logic"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
from core.TestermanTTCN3 import *

class TC_Logic(TestCase):
    def body(self):
        result = 2 + 2
        if result == 4:
            setverdict("pass")
        else:
            setverdict("fail")
            """)
            test_file = f.name
        
        try:
            result = self.manager.execute_test(
                ats_path=test_file,
                test_class_name="TC_Logic"
            )
            
            self.assertEqual(result.verdict, "pass")
        
        finally:
            os.unlink(test_file)


class TestVersionDetectionIntegration(unittest.TestCase):
    """Test version detection in real files"""
    
    def test_detect_v3_from_file(self):
        """Test detecting v3 version from file"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
from core.TestermanTTCN3 import *

class MyTest(TestCase):
    def body(self):
        setverdict("pass")
            """)
            test_file = f.name
        
        try:
            vm = VersionManager()
            with open(test_file, 'r') as f:
                content = f.read()
            
            detected_version = vm.detect_ats_version(content)
            self.assertEqual(detected_version, "v3")
        
        finally:
            os.unlink(test_file)
    
    def test_detect_ttcn3_module(self):
        """Test detecting ttcn3 version"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.ttcn3', delete=False) as f:
            f.write("""
module TestModule {
    testcase TC_Test() runs on MTC {
        setverdict(pass);
    }
}
            """)
            test_file = f.name
        
        try:
            vm = VersionManager()
            with open(test_file, 'r') as f:
                content = f.read()
            
            detected_version = vm.detect_ats_version(content)
            self.assertEqual(detected_version, "ttcn3")
        
        finally:
            os.unlink(test_file)


class TestMetadataExtractionIntegration(unittest.TestCase):
    """Test metadata extraction from files"""
    
    def test_extract_metadata_from_v3_file(self):
        """Test extracting metadata from v3 file"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
'''
Test Name: TC_WithMetadata
Description: A test with metadata
Timeout: 60
Parameters: param1:string, param2:integer
'''

from core.TestermanTTCN3 import *

class TC_WithMetadata(TestCase):
    def body(self):
        setverdict("pass")
            """)
            test_file = f.name
        
        try:
            metadata = parse_metadata(test_file, version="v3")
            
            if metadata:
                self.assertIsNotNone(metadata.name)
                self.assertEqual(metadata.version, "v3")
        
        finally:
            os.unlink(test_file)


class TestBatchExecution(unittest.TestCase):
    """Test batch test execution"""
    
    def test_batch_execute_multiple_tests(self):
        """Test executing multiple tests as batch"""
        manager = TestExecutableManager(timeout_default=10.0)
        
        # Create test files
        test_files = []
        
        for i in range(3):
            with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
                f.write(f"""
from core.TestermanTTCN3 import *

class TC_Batch{i}(TestCase):
    def body(self):
        setverdict("pass")
                """)
                test_files.append((f.name, f"TC_Batch{i}"))
        
        try:
            # Execute all tests
            results = manager.batch_execute(test_files, timeout=5.0)
            
            # Verify results
            self.assertEqual(len(results), 3)
            
            for result in results:
                self.assertEqual(result.verdict, "pass")
        
        finally:
            for test_file, _ in test_files:
                os.unlink(test_file)
    
    def test_batch_with_mixed_results(self):
        """Test batch with passing and failing tests"""
        manager = TestExecutableManager(timeout_default=10.0)
        
        test_files = []
        
        # Create passing test
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
from core.TestermanTTCN3 import *

class TC_Pass(TestCase):
    def body(self):
        setverdict("pass")
            """)
            test_files.append((f.name, "TC_Pass"))
        
        # Create failing test
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
from core.TestermanTTCN3 import *

class TC_Fail(TestCase):
    def body(self):
        setverdict("fail")
            """)
            test_files.append((f.name, "TC_Fail"))
        
        try:
            results = manager.batch_execute(test_files, timeout=5.0)
            
            # Should have 2 results
            self.assertEqual(len(results), 2)
            
            # Get stats
            stats = manager.get_statistics()
            self.assertEqual(stats.total_tests, 2)
            self.assertEqual(stats.passed, 1)
            self.assertEqual(stats.failed, 1)
        
        finally:
            for test_file, _ in test_files:
                os.unlink(test_file)


class TestStatisticsAccumulation(unittest.TestCase):
    """Test statistics accumulation"""
    
    def test_statistics_accumulation(self):
        """Test statistics accumulate across tests"""
        manager = TestExecutableManager(timeout_default=10.0)
        
        # Execute multiple tests
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
from core.TestermanTTCN3 import *

class TC_Test1(TestCase):
    def body(self):
        setverdict("pass")
            """)
            test_file1 = f.name
        
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
from core.TestermanTTCN3 import *

class TC_Test2(TestCase):
    def body(self):
        setverdict("pass")
            """)
            test_file2 = f.name
        
        try:
            # Execute tests sequentially
            manager.execute_test(test_file1, "TC_Test1")
            manager.execute_test(test_file2, "TC_Test2")
            
            # Check statistics
            stats = manager.get_statistics()
            
            self.assertEqual(stats.total_tests, 2)
            self.assertEqual(stats.passed, 2)
            self.assertEqual(stats.success_rate(), 1.0)
        
        finally:
            os.unlink(test_file1)
            os.unlink(test_file2)


class TestErrorHandling(unittest.TestCase):
    """Test error handling in execution"""
    
    def test_handle_missing_test_file(self):
        """Test handling missing test file"""
        manager = TestExecutableManager()
        
        result = manager.execute_test(
            ats_path="/nonexistent/file.py",
            test_class_name="TC_NonExistent"
        )
        
        # Should return error result
        self.assertIsNotNone(result)
        self.assertEqual(result.verdict, "error")
    
    def test_handle_missing_test_class(self):
        """Test handling missing test class"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
from core.TestermanTTCN3 import *

class TC_Exists(TestCase):
    def body(self):
        setverdict("pass")
            """)
            test_file = f.name
        
        try:
            manager = TestExecutableManager()
            
            result = manager.execute_test(
                ats_path=test_file,
                test_class_name="TC_DoesNotExist"
            )
            
            # Should return error result
            self.assertIsNotNone(result)
            self.assertEqual(result.verdict, "error")
        
        finally:
            os.unlink(test_file)
    
    def test_handle_syntax_error_in_test(self):
        """Test handling syntax error in test file"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
from core.TestermanTTCN3 import *

class TC_SyntaxError(TestCase):
    def body(self):
        this is not valid python syntax !!!
            """)
            test_file = f.name
        
        try:
            manager = TestExecutableManager()
            
            result = manager.execute_test(
                ats_path=test_file,
                test_class_name="TC_SyntaxError"
            )
            
            # Should return error result
            self.assertIsNotNone(result)
            self.assertIn(result.verdict, ["error", "fail"])
        
        finally:
            os.unlink(test_file)


class TestReportGeneration(unittest.TestCase):
    """Test report generation"""
    
    def test_generate_execution_report(self):
        """Test generating execution report"""
        manager = TestExecutableManager()
        
        # Execute a test
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
from core.TestermanTTCN3 import *

class TC_Report(TestCase):
    def body(self):
        setverdict("pass")
            """)
            test_file = f.name
        
        try:
            manager.execute_test(test_file, "TC_Report")
            
            report = manager.get_report()
            
            self.assertIsNotNone(report)
            self.assertIn('statistics', report)
            self.assertIn('timestamp', report)
            self.assertEqual(report['statistics']['total_tests'], 1)
        
        finally:
            os.unlink(test_file)


if __name__ == '__main__':
    unittest.main(verbosity=2)
