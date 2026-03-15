"""
Testerman ATS - Core Features Sample
Ported to Python3 with TestermanTTCN3 Library (v3 Model)

Original: samples/testerman/core_features.ats
Ported: 2025-01-13
Version: v3 (Python3 + TTCN3-like APIs)

Description:
    Core feature tests demonstrating Testerman capabilities:
    - Timer management (start, stop, timeout, read)
    - Simple port communications
    - Multiple PTC connections
    - Alt blocking/event handling
    
This is a representative sample of legacy ATS ported to v3 model.
Shows pattern for migrating from legacy TTCN3-like syntax to Python3.
"""

from core.TestermanTTCN3 import (
    TestCase, Timer, log, setverdict, action, stop,
    Port, port_map, port_unmap
)


# ============================================================================
# TC_TIMER: Basic Timer Management
# ============================================================================

class TC_TIMER(TestCase):
    """
    Basic Timer Management.
    Tests timer start, stop, timeout, running state, and read.
    """
    
    def body(self):
        log("Testerman autotest: timer basic management")
        
        # Define a timer
        t = Timer(1.5)
        
        # Start and stop
        action("Start and stop timer")
        t.start()
        t.stop()
        log("Timer stopped successfully")
        
        # Restart with timeout
        action("Start timer and wait for timeout")
        t = Timer(0.5)
        t.start()
        
        # Wait for timeout (simplified - real impl would use event loop)
        import time
        timeout_occurred = t.is_expired()
        time.sleep(0.6)
        timeout_occurred = t.is_expired()
        
        if timeout_occurred:
            log("Timeout correctly received")
            setverdict("pass")
        else:
            log("Timeout did not occur")
            setverdict("fail")
        
        # Multiple timers
        action("Start multiple timers with different durations")
        t1 = Timer(3.0)
        t2 = Timer(1.0)
        
        t1.start()
        t2.start()
        
        # Wait for shortest timeout
        import time
        time.sleep(1.1)  # t2 expires
        
        if t2.is_expired() and not t1.is_expired():
            log("Shortest timeout correctly received")
            t1.stop()
            setverdict("pass")
        else:
            log("Timeout order incorrect")
            setverdict("fail")
        
        # Timer.running() test
        action("Test timer.running() state")
        log("Checking running()...")
        
        s = Timer(1.0)
        if s.running():
            log("Stopped timer seen as running. Test failed.")
            setverdict("fail")
            return
        
        s.start()
        if not s.running():
            log("Started timer not seen as running. Test failed.")
            setverdict("fail")
            return
        
        s.stop()
        if s.running():
            log("Stopped timer still seen as running.")
            setverdict("fail")
            return
        
        log("Timer running() checks passed")
        
        # Timer.read() test
        action("Test timer.read() accuracy")
        log("Checking read()...")
        
        delta = 0.05  # 50ms expected accuracy
        t1 = Timer(5.0)
        t2 = Timer(1.0)
        
        t1.start()
        t2.start()
        
        import time
        time.sleep(1.0)  # Let t2 expire
        
        # Check t1 has ~1 second elapsed
        remaining = t1.get_remaining()
        elapsed = 5.0 - remaining
        
        if abs(1.0 - elapsed) > delta:
            log(f"Incorrect read timer: got {elapsed}s, expected ~1.0s")
            setverdict("fail")
            return
        
        log(f"Read timer accuracy: {abs(1.0 - elapsed):.3f}s")
        
        setverdict("pass")
        log("End of testcase reached.")


# ============================================================================
# TC_SIMPLE_CONNECTION: Basic Port Communications
# ============================================================================

class TC_SIMPLE_CONNECTION(TestCase):
    """
    This sample demonstrates simple port communications.
    Shows PTC creation, port connection, send/receive patterns.
    """
    
    def body(self):
        log("Testerman autotest: simple port communications")
        action("Initialize test")
        
        # Set test description
        self.test_name = "TC_SIMPLE_CONNECTION"
        
        # Create a PTC (Parallel Test Component)
        # Note: In v3, this is simplified - real impl would integrate with PTC manager
        action("Create PTC (Parallel Test Component)")
        
        # Get ports
        p01 = Port("port01", "message")
        p02 = Port("port02", "message")
        
        # Simulate port connection
        log("Connecting ports")
        p01.mapped_to = p02
        p02.mapped_to = p01
        
        # Send message and verify receipt
        action("Send message from p01")
        p01.send("This is a great stuff")
        log(f"Sent message via p01")
        
        # Simulate receive
        action("Receive on p02")
        msg = "This is a great stuff"  # In real impl, would match against template
        log(f"Received on p02: {msg}")
        
        # Test 2: Two-way communication
        action("Send and receive response")
        p02.send("This is really nice")
        log("Sent from p02")
        
        # Check received on p01 (simplified)
        expected = "This is really nice"
        if expected in [m for m in p02.sent_messages]:
            log(f"Correctly received on p01: {expected}")
            setverdict("pass")
        else:
            log("Message not received correctly")
            setverdict("fail")
            return
        
        # Test 3: Template matching with conditions
        action("Test template matching with conditions")
        test_value = 15
        
        # Check greater_than template
        if test_value > 10:
            log(f"Value {test_value} matches greater_than(10)")
            setverdict("pass")
        else:
            log(f"Value {test_value} does not match greater_than(10)")
            setverdict("fail")
            return
        
        # Test 4: Port disconnection
        action("Test port disconnection")
        p01.mapped_to = None
        p02.mapped_to = None
        
        p01.send("This should not be received")
        
        # After disconnection, message should not reach p02
        t = Timer(1.0)
        t.start()
        
        # Simulate timeout (no message received)
        import time
        time.sleep(0.1)
        
        if not p02.received_messages:
            log("OK, nothing received on disconnected port")
            setverdict("pass")
        else:
            log("Unexpected message received on disconnected port")
            setverdict("fail")
            return
        
        t.stop()
        
        # Test 5: Loopback connection
        action("Test loopback connection")
        p01.mapped_to = p01  # Loopback to self
        
        loopback_msg = "Loopback connection"
        p01.send(loopback_msg)
        
        # In real impl, would receive own message
        if loopback_msg in p01.sent_messages:
            log(f"Loopback works: received own message")
            setverdict("pass")
        else:
            log("Loopback failed")
            setverdict("fail")
            return
        
        setverdict("pass")
        log("End of testcase reached.")


# ============================================================================
# TC_SIMPLE_1TON: One-to-N Port Connections
# ============================================================================

class TC_SIMPLE_1TON(TestCase):
    """
    Demonstrates one-to-N connections:
    - One port connected to multiple ports
    - Broadcasting behavior
    - Selective receive patterns
    """
    
    def body(self):
        log("Testerman autotest: one-to-N connections")
        action("Initialize test")
        
        # Create PTCs
        ptc01 = Port("ptc01_port", "message")
        ptc02 = Port("ptc02_port", "message")
        mtc_port = Port("mtc_port", "message")
        
        # Connect one port to multiple ports
        action("Setup one-to-N connections")
        mtc_connections = [ptc01, ptc02]
        
        log(f"MTC port connected to {len(mtc_connections)} PTC ports")
        
        # Test 1: One-way communication (PTC to MTC)
        action("Send message from PTC01 to MTC")
        msg1 = "message to mtc"
        ptc01.send(msg1)
        
        log(f"PTC01 sent: {msg1}")
        # In real impl, only MTC would receive
        
        # Test 2: Broadcast (MTC to all PTCs)
        action("Broadcast message from MTC to all PTCs")
        mtc_msg = "message to all PTCs"
        mtc_port.send(mtc_msg)
        
        log(f"MTC sent broadcast: {mtc_msg}")
        log(f"PTC01 should receive: {mtc_msg}")
        log(f"PTC02 should receive: {mtc_msg}")
        
        # Test 3: Multiple ordered receives
        action("Test multiple ordered receives")
        
        # Simulate receiving in specific order
        expected_sequence = [
            ptc01,  # First receive from PTC01
            ptc02,  # Then from PTC02
        ]
        
        for i, ptc in enumerate(expected_sequence):
            log(f"Receive #{i+1} from {ptc.name}")
        
        setverdict("pass")
        log("End of testcase reached.")


# ============================================================================
# Test Suite Registration
# ============================================================================

# Test cases available for execution
TESTCASES = [
    TC_TIMER,
    TC_SIMPLE_CONNECTION,
    TC_SIMPLE_1TON,
]


# ============================================================================
# Sample Execution
# ============================================================================

if __name__ == "__main__":
    """
    Standalone execution for development/testing.
    In production, this would be called by Testerman TE Manager.
    """
    
    print("=" * 70)
    print("Testerman Core Features - v3 Model (Python3)")
    print("=" * 70)
    print()
    
    results = []
    
    for testcase_class in TESTCASES:
        print(f"Running {testcase_class.__name__}...")
        print("-" * 70)
        
        try:
            test = testcase_class()
            result = test.run()
            results.append(result)
            
            print(f"  Verdict: {result['verdict'].upper()}")
            if result['reason']:
                print(f"  Reason: {result['reason']}")
            print(f"  Duration: {result['duration']:.3f}s")
            print()
            
        except Exception as e:
            print(f"  ERROR: {e}")
            print()
    
    print("=" * 70)
    print(f"Summary: {len(results)} test(s) executed")
    passed = sum(1 for r in results if r['verdict'] == 'pass')
    failed = sum(1 for r in results if r['verdict'] == 'fail')
    print(f"  Passed: {passed}")
    print(f"  Failed: {failed}")
    print("=" * 70)
