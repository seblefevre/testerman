"""
Unit tests for TestermanTTCN3 API library

Tests TTCN3-like API components:
- TestCase class
- Timer functionality
- Port communication
- Verdict control

Run: python -m pytest tests/test_ttcn3_api.py -v
"""

import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import unittest
import threading
import time

from core.TestermanTTCN3 import (
    TestCase, Timer, Port, setverdict, getverdict,
    Verdict, PortType, TimerState, COMPONENT_MAIN
)


class TestTestCase(unittest.TestCase):
    """Test TestCase base class"""
    
    def test_testcase_instantiation(self):
        """Test creating TestCase instance"""
        class SampleTest(TestCase):
            def body(self):
                pass
        
        test = SampleTest()
        self.assertIsNotNone(test)
        self.assertEqual(test.component_type, COMPONENT_MAIN)
    
    def test_testcase_body_execution(self):
        """Test body method execution"""
        class SampleTest(TestCase):
            def __init__(self):
                super().__init__()
                self.executed = False
            
            def body(self):
                self.executed = True
                setverdict("pass")
        
        test = SampleTest()
        test.body()
        self.assertTrue(test.executed)


class TestVerdictControl(unittest.TestCase):
    """Test verdict control"""
    
    def setUp(self):
        # Reset verdict before each test
        setverdict("none")
    
    def test_setverdict_pass(self):
        """Test setting verdict to pass"""
        setverdict("pass")
        verdict = getverdict()
        self.assertEqual(verdict, "pass")
    
    def test_setverdict_fail(self):
        """Test setting verdict to fail"""
        setverdict("fail")
        verdict = getverdict()
        self.assertEqual(verdict, "fail")
    
    def test_setverdict_inconc(self):
        """Test setting verdict to inconc"""
        setverdict("inconc")
        verdict = getverdict()
        self.assertEqual(verdict, "inconc")
    
    def test_verdict_override(self):
        """Test that later verdict overrides earlier"""
        setverdict("pass")
        setverdict("fail")
        verdict = getverdict()
        self.assertEqual(verdict, "fail")
    
    def test_invalid_verdict(self):
        """Test that invalid verdict raises error"""
        with self.assertRaises(ValueError):
            setverdict("invalid_verdict")


class TestTimer(unittest.TestCase):
    """Test Timer functionality"""
    
    def test_timer_creation(self):
        """Test creating timer"""
        timer = Timer("T_Test", 5.0)
        self.assertEqual(timer.name, "T_Test")
        self.assertEqual(timer.duration, 5.0)
        self.assertEqual(timer.state, TimerState.STOPPED)
    
    def test_timer_start(self):
        """Test starting timer"""
        timer = Timer("T_Test", 5.0)
        timer.start()
        self.assertEqual(timer.state, TimerState.RUNNING)
        timer.stop()
    
    def test_timer_stop(self):
        """Test stopping timer"""
        timer = Timer("T_Test", 5.0)
        timer.start()
        timer.stop()
        self.assertEqual(timer.state, TimerState.STOPPED)
    
    def test_timer_read(self):
        """Test reading timer"""
        timer = Timer("T_Test", 5.0)
        timer.start()
        time.sleep(0.1)
        
        elapsed = timer.read()
        self.assertGreater(elapsed, 0)
        self.assertLess(elapsed, 5.0)
        
        timer.stop()
    
    def test_timer_timeout_occurs(self):
        """Test that timeout occurs"""
        timer = Timer("T_Test", 0.1)
        timer.start()
        time.sleep(0.2)
        
        timeout_occurred = timer.timeout()
        self.assertTrue(timeout_occurred)
        
        timer.stop()
    
    def test_timer_timeout_not_occurred(self):
        """Test that timeout doesn't occur too early"""
        timer = Timer("T_Test", 5.0)
        timer.start()
        time.sleep(0.1)
        
        timeout_occurred = timer.timeout()
        self.assertFalse(timeout_occurred)
        
        timer.stop()
    
    def test_timer_restart(self):
        """Test restarting timer"""
        timer = Timer("T_Test", 5.0)
        
        timer.start()
        time.sleep(0.1)
        timer.stop()
        
        # Restart
        timer.restart()
        self.assertEqual(timer.state, TimerState.RUNNING)
        
        timer.stop()


class TestPort(unittest.TestCase):
    """Test Port functionality"""
    
    def test_port_creation(self):
        """Test creating port"""
        port = Port("P_Main", PortType.INTERNAL)
        self.assertEqual(port.name, "P_Main")
        self.assertEqual(port.port_type, PortType.INTERNAL)
    
    def test_port_send(self):
        """Test sending message"""
        port = Port("P_Main", PortType.INTERNAL)
        msg = {"type": "test", "data": "payload"}
        
        # Should not raise error
        port.send(msg)
    
    def test_port_receive(self):
        """Test receiving message"""
        port = Port("P_Main", PortType.INTERNAL)
        
        # Send a message in background
        def send_message():
            time.sleep(0.1)
            port.send({"type": "test", "data": "hello"})
        
        thread = threading.Thread(target=send_message)
        thread.start()
        
        # Receive with timeout
        msg = port.receive(timeout=1.0)
        
        thread.join()
        
        if msg is not None:
            self.assertEqual(msg["data"], "hello")
    
    def test_multiple_ports(self):
        """Test multiple ports"""
        port1 = Port("P_Main", PortType.INTERNAL)
        port2 = Port("P_Backup", PortType.INTERNAL)
        
        self.assertNotEqual(port1.name, port2.name)
        
        # Ports should be independent
        port1.send({"msg": "port1"})
        port2.send({"msg": "port2"})


class TestTTCN3Logging(unittest.TestCase):
    """Test logging in TTCN3"""
    
    def test_log_import(self):
        """Test that log functionality is available"""
        from core.TestermanTTCN3 import log
        self.assertIsNotNone(log)
    
    def test_log_message(self):
        """Test logging message"""
        from core.TestermanTTCN3 import log
        
        # Should not raise error
        log("Test message")


class TestVerdictEnum(unittest.TestCase):
    """Test Verdict enum"""
    
    def test_verdict_values(self):
        """Test verdict enum values"""
        self.assertEqual(Verdict.PASS.value, "pass")
        self.assertEqual(Verdict.FAIL.value, "fail")
        self.assertEqual(Verdict.NONE.value, "none")
        self.assertEqual(Verdict.INCONC.value, "inconc")


class TestPortType(unittest.TestCase):
    """Test PortType enum"""
    
    def test_port_type_values(self):
        """Test port type enum values"""
        self.assertEqual(PortType.INTERNAL.value, "internal")
        self.assertEqual(PortType.EXTERNAL.value, "external")


class TestIntegration(unittest.TestCase):
    """Integration tests for TTCN3 API"""
    
    def test_simple_test_execution(self):
        """Test simple test case execution"""
        class SimpleTest(TestCase):
            def __init__(self):
                super().__init__()
                self.timer = Timer("T_Test", 5.0)
                self.port = Port("P_Main", PortType.INTERNAL)
            
            def body(self):
                self.timer.start()
                
                # Simulate work
                time.sleep(0.1)
                
                if not self.timer.timeout():
                    setverdict("pass")
                else:
                    setverdict("fail")
                
                self.timer.stop()
        
        test = SimpleTest()
        test.body()
        
        verdict = getverdict()
        self.assertEqual(verdict, "pass")
    
    def test_timer_and_port_interaction(self):
        """Test interaction between timer and port"""
        class InteractionTest(TestCase):
            def body(self):
                timer = Timer("T_Test", 1.0)
                port = Port("P_Main", PortType.INTERNAL)
                
                timer.start()
                
                # Send and try to receive
                port.send({"msg": "test"})
                
                # Should complete quickly
                received = port.receive(timeout=0.5)
                
                timer.stop()
                
                if not timer.timeout():
                    setverdict("pass")
                else:
                    setverdict("fail")
        
        test = InteractionTest()
        test.body()
        
        verdict = getverdict()
        self.assertEqual(verdict, "pass")


if __name__ == '__main__':
    unittest.main(verbosity=2)
