"""
Unit tests for Phase 4 core components: TTCN3, Tl, Ti
"""

import pytest
import asyncio
import time
from unittest.mock import Mock, AsyncMock, MagicMock

# Import core modules
import sys
sys.path.insert(0, '/home/seb/Documents/dev/testerman/master/modernization/python3')

from te_profiles.ttcn3.TTCN3 import (
    TTCN3Lexer, TTCN3Parser, TokenType, Token,
    IntType, BoolType, StringType, RecordType,
    VerdictValue, Verdict,
    Literal, Variable, BinaryOp, FunctionCall,
)

from core.Tl import (
    TlLogger, TlContext, TlLogLevel, LogEntry, Tl
)

from core.Ti import (
    TiInterface, TestInfo, TestStep, Ti
)


# ============================================================================
# TTCN3 Lexer Tests
# ============================================================================

class TestTTCN3Lexer:
    """Test TTCN3 lexer/tokenizer"""
    
    def test_tokenize_keywords(self):
        """Test keyword tokenization"""
        source = "test module var function"
        lexer = TTCN3Lexer(source)
        tokens = lexer.tokenize()
        
        assert tokens[0].type == TokenType.TEST
        assert tokens[1].type == TokenType.MODULE
        assert tokens[2].type == TokenType.VAR
        assert tokens[3].type == TokenType.FUNCTION
    
    def test_tokenize_identifiers(self):
        """Test identifier tokenization"""
        source = "myTest test_case _private"
        lexer = TTCN3Lexer(source)
        tokens = lexer.tokenize()
        
        assert tokens[0].type == TokenType.IDENTIFIER
        assert tokens[0].value == "myTest"
        assert tokens[1].type == TokenType.IDENTIFIER
        assert tokens[1].value == "test_case"
    
    def test_tokenize_numbers(self):
        """Test number tokenization"""
        source = "42 0 999"
        lexer = TTCN3Lexer(source)
        tokens = lexer.tokenize()
        
        assert tokens[0].type == TokenType.NUMBER
        assert tokens[0].value == 42
        assert tokens[1].type == TokenType.NUMBER
        assert tokens[1].value == 0
        assert tokens[2].type == TokenType.NUMBER
        assert tokens[2].value == 999
    
    def test_tokenize_strings(self):
        """Test string literal tokenization"""
        source = '"hello" "test string"'
        lexer = TTCN3Lexer(source)
        tokens = lexer.tokenize()
        
        assert tokens[0].type == TokenType.STRING_LITERAL
        assert tokens[0].value == "hello"
        assert tokens[1].type == TokenType.STRING_LITERAL
        assert tokens[1].value == "test string"
    
    def test_tokenize_operators(self):
        """Test operator tokenization"""
        source = ":= + - * / == != < > <= >="
        lexer = TTCN3Lexer(source)
        tokens = lexer.tokenize()
        
        assert tokens[0].type == TokenType.ASSIGN
        assert tokens[1].type == TokenType.PLUS
        assert tokens[2].type == TokenType.MINUS
        assert tokens[3].type == TokenType.MULT
        assert tokens[4].type == TokenType.DIV
        assert tokens[5].type == TokenType.EQ
        assert tokens[6].type == TokenType.NEQ
    
    def test_tokenize_verdicts(self):
        """Test verdict tokenization"""
        source = "pass fail inconc error"
        lexer = TTCN3Lexer(source)
        tokens = lexer.tokenize()
        
        assert tokens[0].type == TokenType.PASS
        assert tokens[1].type == TokenType.FAIL
        assert tokens[2].type == TokenType.INCONC
        assert tokens[3].type == TokenType.ERROR
    
    def test_tokenize_delimiters(self):
        """Test delimiter tokenization"""
        source = "{ } ( ) [ ] ; , . :"
        lexer = TTCN3Lexer(source)
        tokens = lexer.tokenize()
        
        assert tokens[0].type == TokenType.LBRACE
        assert tokens[1].type == TokenType.RBRACE
        assert tokens[2].type == TokenType.LPAREN
        assert tokens[3].type == TokenType.RPAREN
    
    def test_skip_line_comments(self):
        """Test line comment skipping"""
        source = "test // comment\nvar"
        lexer = TTCN3Lexer(source)
        tokens = lexer.tokenize()
        
        assert tokens[0].type == TokenType.TEST
        assert tokens[1].type == TokenType.VAR
    
    def test_skip_block_comments(self):
        """Test block comment skipping"""
        source = "test /* comment */ var"
        lexer = TTCN3Lexer(source)
        tokens = lexer.tokenize()
        
        assert tokens[0].type == TokenType.TEST
        assert tokens[1].type == TokenType.VAR
    
    def test_line_and_column_tracking(self):
        """Test line and column number tracking"""
        source = "test\nvar"
        lexer = TTCN3Lexer(source)
        tokens = lexer.tokenize()
        
        assert tokens[0].line == 1
        assert tokens[1].line == 2


# ============================================================================
# Type System Tests
# ============================================================================

class TestTypeSystem:
    """Test TTCN3 type system"""
    
    def test_int_type(self):
        """Test integer type"""
        int_type = IntType()
        assert int_type.type_name() == "int"
        assert int_type.default_value() == 0
        assert int_type.is_compatible(IntType())
        assert not int_type.is_compatible(BoolType())
    
    def test_bool_type(self):
        """Test boolean type"""
        bool_type = BoolType()
        assert bool_type.type_name() == "bool"
        assert bool_type.default_value() == False
        assert bool_type.is_compatible(BoolType())
        assert not bool_type.is_compatible(IntType())
    
    def test_string_type(self):
        """Test string type"""
        string_type = StringType()
        assert string_type.type_name() == "string"
        assert string_type.default_value() == ""
        assert string_type.is_compatible(StringType())
    
    def test_record_type(self):
        """Test record type"""
        fields = {
            'name': StringType(),
            'age': IntType(),
            'active': BoolType(),
        }
        record = RecordType("Person", fields)
        
        assert record.type_name() == "Person"
        assert 'name' in record.fields
        assert 'age' in record.fields
        
        default = record.default_value()
        assert default['name'] == ""
        assert default['age'] == 0
        assert default['active'] == False


# ============================================================================
# Verdict Tests
# ============================================================================

class TestVerdict:
    """Test verdict system"""
    
    def test_verdict_creation(self):
        """Test verdict creation"""
        v = Verdict(VerdictValue.PASS)
        assert v.value == VerdictValue.PASS
        assert v.reason is None
    
    def test_verdict_with_reason(self):
        """Test verdict with reason"""
        v = Verdict(VerdictValue.FAIL, "Connection timeout")
        assert v.value == VerdictValue.FAIL
        assert v.reason == "Connection timeout"
    
    def test_verdict_string_representation(self):
        """Test verdict string representation"""
        v1 = Verdict(VerdictValue.PASS)
        assert str(v1) == "pass"
        
        v2 = Verdict(VerdictValue.FAIL, "Test failed")
        assert str(v2) == "fail: Test failed"


# ============================================================================
# Tl Logger Tests
# ============================================================================

class TestTlLogger:
    """Test Tl logging interface"""
    
    @pytest.fixture
    def tl_context(self):
        """Create test context"""
        return TlContext(
            job_id="job-001",
            test_case="TestMain",
            test_step=0,
        )
    
    @pytest.fixture
    def tl_logger(self, tl_context):
        """Create Tl logger"""
        return TlLogger(tl_context, event_manager=None)
    
    @pytest.mark.asyncio
    async def test_log_info(self, tl_logger):
        """Test info logging"""
        await tl_logger.info("Test started")
        
        assert len(tl_logger.logs) == 1
        assert tl_logger.logs[0].level == TlLogLevel.INFO
        assert tl_logger.logs[0].message == "Test started"
    
    @pytest.mark.asyncio
    async def test_log_debug(self, tl_logger):
        """Test debug logging"""
        await tl_logger.debug("Debug info")
        
        assert len(tl_logger.logs) == 1
        assert tl_logger.logs[0].level == TlLogLevel.DEBUG
    
    @pytest.mark.asyncio
    async def test_log_warning(self, tl_logger):
        """Test warning logging"""
        await tl_logger.warning("Warning")
        
        assert len(tl_logger.logs) == 1
        assert tl_logger.logs[0].level == TlLogLevel.WARNING
    
    @pytest.mark.asyncio
    async def test_log_error(self, tl_logger):
        """Test error logging"""
        await tl_logger.error("Error")
        
        assert len(tl_logger.logs) == 1
        assert tl_logger.logs[0].level == TlLogLevel.ERROR
    
    @pytest.mark.asyncio
    async def test_log_fatal(self, tl_logger):
        """Test fatal logging"""
        await tl_logger.fatal("Fatal")
        
        assert len(tl_logger.logs) == 1
        assert tl_logger.logs[0].level == TlLogLevel.FATAL
    
    @pytest.mark.asyncio
    async def test_multiple_logs(self, tl_logger):
        """Test multiple log entries"""
        await tl_logger.info("Message 1")
        await tl_logger.info("Message 2")
        await tl_logger.debug("Message 3")
        
        assert len(tl_logger.logs) == 3
    
    def test_get_logs_filtered(self, tl_logger):
        """Test filtered log retrieval"""
        # Manually add logs with different levels
        tl_logger.logs = [
            LogEntry(level=TlLogLevel.DEBUG, message="Debug"),
            LogEntry(level=TlLogLevel.INFO, message="Info"),
            LogEntry(level=TlLogLevel.WARNING, message="Warning"),
        ]
        
        # Get logs at INFO level and above
        info_logs = tl_logger.get_logs(TlLogLevel.INFO)
        assert len(info_logs) == 2
        assert info_logs[0].level == TlLogLevel.INFO
    
    def test_get_logs_by_level(self, tl_logger):
        """Test get logs by specific level"""
        tl_logger.logs = [
            LogEntry(level=TlLogLevel.INFO, message="Info 1"),
            LogEntry(level=TlLogLevel.WARNING, message="Warning"),
            LogEntry(level=TlLogLevel.INFO, message="Info 2"),
        ]
        
        info_logs = tl_logger.get_logs_by_level(TlLogLevel.INFO)
        assert len(info_logs) == 2
    
    @pytest.mark.asyncio
    async def test_log_with_context_data(self, tl_logger):
        """Test logging with context data"""
        await tl_logger.info("Test", module="TestModule", step=5)
        
        assert len(tl_logger.logs) == 1
        assert tl_logger.logs[0].context_data['module'] == "TestModule"
        assert tl_logger.logs[0].context_data['step'] == 5


# ============================================================================
# Ti Interface Tests
# ============================================================================

class TestTiInterface:
    """Test Ti interface"""
    
    @pytest.fixture
    def ti_interface(self):
        """Create Ti interface"""
        return TiInterface("TestMain", "TestModule")
    
    def test_get_test_info(self, ti_interface):
        """Test get test info"""
        info = ti_interface.getTestInfo()
        
        assert info.name == "TestMain"
        assert info.module == "TestModule"
        assert info.execution_time >= 0
    
    def test_get_current_step(self, ti_interface):
        """Test get current step"""
        step = ti_interface.getCurrentStep()
        
        assert step.step_number == 0
        assert step.status == "RUNNING"
    
    def test_get_execution_time(self, ti_interface):
        """Test execution time tracking"""
        time1 = ti_interface.getExecutionTime()
        time.sleep(0.1)
        time2 = ti_interface.getExecutionTime()
        
        assert time2 > time1
        assert time2 - time1 >= 0.1
    
    def test_get_test_case_count(self, ti_interface):
        """Test get test case count"""
        count = ti_interface.getTestCaseCount()
        assert count >= 1
    
    def test_get_test_case_index(self, ti_interface):
        """Test get test case index"""
        assert ti_interface.getTestCaseIndex() == 0
        
        ti_interface.current_step = 2
        assert ti_interface.getTestCaseIndex() == 2
    
    def test_get_test_component_count(self, ti_interface):
        """Test get test component count"""
        assert ti_interface.getTestComponentCount() == 1
    
    def test_interrupt_test(self, ti_interface):
        """Test interrupt request"""
        assert not ti_interface.isInterrupted()
        
        ti_interface.interruptTest()
        assert ti_interface.isInterrupted()
    
    def test_pause_resume_test(self, ti_interface):
        """Test pause and resume"""
        assert not ti_interface.isPaused()
        
        ti_interface.pauseTest()
        assert ti_interface.isPaused()
        
        ti_interface.resumeTest()
        assert not ti_interface.isPaused()
    
    def test_increment_step(self, ti_interface):
        """Test step incrementation"""
        assert ti_interface.current_step == 0
        
        ti_interface.incrementStep("First step")
        assert ti_interface.current_step == 1
        
        ti_interface.incrementStep("Second step")
        assert ti_interface.current_step == 2
    
    def test_set_step_count(self, ti_interface):
        """Test set step count"""
        ti_interface.setStepCount(10)
        assert ti_interface.total_steps == 10
    
    def test_execution_state(self, ti_interface):
        """Test custom execution state"""
        ti_interface.setExecutionState("key1", "value1")
        ti_interface.setExecutionState("key2", 42)
        
        assert ti_interface.getExecutionState("key1") == "value1"
        assert ti_interface.getExecutionState("key2") == 42
        assert ti_interface.getExecutionState("missing") is None


# ============================================================================
# Parser Tests
# ============================================================================

class TestTTCN3Parser:
    """Test TTCN3 parser"""
    
    def test_parse_simple_test(self):
        """Test parsing simple test case"""
        source = """
        test MyTest() {
            var int x := 5;
            setverdict(pass);
        }
        """
        lexer = TTCN3Lexer(source)
        tokens = lexer.tokenize()
        parser = TTCN3Parser(tokens)
        program = parser.parse()
        
        assert len(program.test_cases) == 1
        assert program.test_cases[0].name == "MyTest"
    
    def test_parse_variable_declaration(self):
        """Test parsing variable declarations"""
        source = "var int x := 5;"
        lexer = TTCN3Lexer(source)
        tokens = lexer.tokenize()
        # Parser methods can be tested directly


# ============================================================================
# Integration Tests
# ============================================================================

class TestPhase4Integration:
    """Integration tests for Phase 4 components"""
    
    @pytest.mark.asyncio
    async def test_ttcn3_to_logging_flow(self):
        """Test TTCN3 execution with Tl logging"""
        # Create logger
        context = TlContext(
            job_id="job-001",
            test_case="TestIntegration",
        )
        logger = TlLogger(context)
        Tl.set_current(logger)
        
        # Simulate test execution
        await logger.info("Test starting")
        await logger.debug("Debug info")
        await logger.warning("Warning")
        await logger.info("Test completed")
        
        assert len(logger.logs) == 4
        assert logger.logs[0].message == "Test starting"
        assert logger.logs[-1].message == "Test completed"
    
    def test_ti_with_test_execution_flow(self):
        """Test Ti interface during test execution"""
        # Create Ti interface
        ti = TiInterface("TestFlow", "TestModule")
        Ti.set_current(ti)
        
        # Simulate test execution steps
        ti.setStepCount(5)
        
        for i in range(1, 6):
            ti.incrementStep(f"Step {i}")
            assert Ti.getTestCaseIndex() == i
            
            if i == 3:
                Ti.pauseTest()
                assert Ti.isPaused()
                Ti.resumeTest()
                assert not Ti.isPaused()
        
        # Check execution time
        exec_time = Ti.getExecutionTime()
        assert exec_time > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
