"""
Tests for the legacy ATS to v3 migration tool

Tests conversion of legacy TTCN3-like syntax to modern Python v3 format

Run: python -m pytest tests/test_migration_tool.py -v
"""

import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import unittest
import tempfile

from tools.migrate_ats_to_v3 import (
    LegacyATSAnalyzer, LegacyToV3Converter, MigrationReport
)


class TestMigrationReport(unittest.TestCase):
    """Test MigrationReport dataclass"""
    
    def test_report_initialization(self):
        """Test report creation"""
        report = MigrationReport(
            input_file="test.ats",
            output_file="test_v3.py"
        )
        
        self.assertEqual(report.input_file, "test.ats")
        self.assertEqual(report.output_file, "test_v3.py")
        self.assertEqual(len(report.warnings), 0)
        self.assertEqual(len(report.errors), 0)
    
    def test_add_warning(self):
        """Test adding warning"""
        report = MigrationReport(
            input_file="test.ats",
            output_file="test_v3.py"
        )
        
        report.warnings.append("Unmigrated construct: template")
        self.assertEqual(len(report.warnings), 1)
    
    def test_success_rate_calculation(self):
        """Test success rate calculation"""
        report = MigrationReport(
            input_file="test.ats",
            output_file="test_v3.py",
            total_constructs=100,
            migrated_constructs=80
        )
        
        rate = report.success_rate()
        self.assertEqual(rate, 0.8)


class TestLegacyATSAnalyzer(unittest.TestCase):
    """Test LegacyATSAnalyzer"""
    
    def test_analyzer_creation(self):
        """Test creating analyzer"""
        analyzer = LegacyATSAnalyzer()
        self.assertIsNotNone(analyzer)
    
    def test_detect_legacy_syntax(self):
        """Test detecting legacy TTCN3 syntax"""
        content = """
module TestModule {
    testcase TC_Test() runs on MTC {
        var integer x := 5;
    }
}
        """
        
        analyzer = LegacyATSAnalyzer()
        is_legacy = analyzer.is_legacy_format(content)
        self.assertTrue(is_legacy)
    
    def test_detect_v3_format(self):
        """Test detecting v3 format (not legacy)"""
        content = """
from core.TestermanTTCN3 import *

class TC_Test(TestCase):
    def body(self):
        setverdict("pass")
        """
        
        analyzer = LegacyATSAnalyzer()
        is_legacy = analyzer.is_legacy_format(content)
        self.assertFalse(is_legacy)
    
    def test_analyze_compatibility(self):
        """Test compatibility analysis"""
        content = """
module TestModule {
    testcase TC_Test() runs on MTC {
        var integer x := 5;
        if (x > 0) {
            setverdict(pass);
        }
    }
}
        """
        
        analyzer = LegacyATSAnalyzer()
        compatible, issues = analyzer.analyze_compatibility(content)
        
        # Even with issues, should report compatibility status
        self.assertIsNotNone(compatible)


class TestLegacyToV3Converter(unittest.TestCase):
    """Test LegacyToV3Converter"""
    
    def test_converter_creation(self):
        """Test creating converter"""
        converter = LegacyToV3Converter()
        self.assertIsNotNone(converter)
    
    def test_convert_module_syntax(self):
        """Test converting module syntax"""
        input_code = """
module TestModule {
    testcase TC_Simple() runs on MTC {
        setverdict(pass);
    }
}
        """
        
        converter = LegacyToV3Converter()
        output_code = converter.convert(input_code)
        
        # Should have Python imports
        self.assertIn("from core.TestermanTTCN3 import", output_code)
        
        # Should have class definition
        self.assertIn("class TC_Simple", output_code)
        
        # Should have TestCase base
        self.assertIn("TestCase", output_code)
    
    def test_convert_testcase_syntax(self):
        """Test converting testcase syntax"""
        input_code = """
testcase TC_Example() runs on MTC {
    var integer result := 0;
    result := 42;
    setverdict(pass);
}
        """
        
        converter = LegacyToV3Converter()
        output_code = converter.convert(input_code)
        
        # Should have class body method
        self.assertIn("def body(self)", output_code)
    
    def test_convert_setverdict(self):
        """Test converting setverdict calls"""
        input_code = "setverdict(pass);"
        
        converter = LegacyToV3Converter()
        output_code = converter.convert_line(input_code)
        
        # Should convert to Python string format
        self.assertIn('setverdict("pass")', output_code)
    
    def test_convert_variable_declaration(self):
        """Test converting variable declarations"""
        input_code = "var integer x := 5;"
        
        converter = LegacyToV3Converter()
        output_code = converter.convert_line(input_code)
        
        # Should convert to Python assignment
        self.assertIn("x =", output_code)
        self.assertIn("5", output_code)
    
    def test_convert_timer_syntax(self):
        """Test converting timer syntax"""
        input_code = """
timer T_MyTimer := 5.0;
T_MyTimer.start;
T_MyTimer.stop;
        """
        
        converter = LegacyToV3Converter()
        output_code = converter.convert(input_code)
        
        # Should use Timer class
        self.assertIn("Timer", output_code)
    
    def test_handle_unmigrated_constructs(self):
        """Test handling unmigrated constructs"""
        input_code = """
template MyTemplate := {
    field1 := 1,
    field2 := "text"
}
        """
        
        converter = LegacyToV3Converter()
        output_code = converter.convert(input_code)
        
        # Should still produce output with comment about templates
        self.assertIsNotNone(output_code)
        self.assertIn("template", output_code.lower() or "dict" in output_code)


class TestConversionPatterns(unittest.TestCase):
    """Test specific conversion patterns"""
    
    def setUp(self):
        self.converter = LegacyToV3Converter()
    
    def test_pattern_if_statement(self):
        """Test converting if statement"""
        input_code = """
if (x > 5) {
    setverdict(pass);
}
        """
        
        output_code = self.converter.convert(input_code)
        
        # Should have Python if syntax
        self.assertIn("if", output_code)
        self.assertIn(":", output_code)
    
    def test_pattern_for_loop(self):
        """Test converting for loop"""
        input_code = """
for (var integer i := 0; i < 10; i := i + 1) {
    log(i);
}
        """
        
        output_code = self.converter.convert(input_code)
        
        # Should have Python for syntax or range
        self.assertTrue("for" in output_code or "range" in output_code)
    
    def test_pattern_function_call(self):
        """Test converting function calls"""
        input_code = "log('test message');"
        
        output_code = self.converter.convert_line(input_code)
        
        # Should convert to Python function call
        self.assertIn("log(", output_code or "print(" in output_code)


class TestMigrationWithFiles(unittest.TestCase):
    """Test migration with actual files"""
    
    def test_migrate_file(self):
        """Test migrating a complete file"""
        # Create temporary input file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.ats', delete=False) as f_in:
            f_in.write("""
module TestModule {
    testcase TC_Example() runs on MTC {
        var integer x := 5;
        
        if (x > 0) {
            setverdict(pass);
        } else {
            setverdict(fail);
        }
    }
}
            """)
            input_file = f_in.name
        
        try:
            # Create temporary output file
            with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f_out:
                output_file = f_out.name
            
            # Perform migration
            converter = LegacyToV3Converter()
            
            with open(input_file, 'r') as f:
                input_content = f.read()
            
            output_content = converter.convert(input_content)
            
            with open(output_file, 'w') as f:
                f.write(output_content)
            
            # Verify output file was created
            self.assertTrue(os.path.exists(output_file))
            
            # Verify output has expected content
            with open(output_file, 'r') as f:
                result = f.read()
            
            self.assertIn("from core.TestermanTTCN3", result)
            self.assertIn("class TC_Example", result)
            self.assertIn("def body", result)
            
            # Cleanup
            os.unlink(output_file)
        
        finally:
            os.unlink(input_file)


class TestConversionErrors(unittest.TestCase):
    """Test error handling during conversion"""
    
    def test_convert_empty_file(self):
        """Test converting empty file"""
        converter = LegacyToV3Converter()
        output_code = converter.convert("")
        
        # Should handle gracefully
        self.assertIsNotNone(output_code)
    
    def test_convert_invalid_syntax(self):
        """Test converting invalid syntax"""
        converter = LegacyToV3Converter()
        
        # Random text - should not crash
        output_code = converter.convert("This is not valid code !!!@@##")
        self.assertIsNotNone(output_code)
    
    def test_convert_partial_testcase(self):
        """Test converting incomplete testcase"""
        input_code = """
testcase TC_Incomplete() runs on MTC {
    var x := 5;
    // missing closing brace
        """
        
        converter = LegacyToV3Converter()
        
        # Should handle gracefully despite incomplete syntax
        output_code = converter.convert(input_code)
        self.assertIsNotNone(output_code)


if __name__ == '__main__':
    unittest.main(verbosity=2)
