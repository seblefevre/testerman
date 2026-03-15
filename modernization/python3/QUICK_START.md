"""
QUICK START GUIDE - Phase 4 Sprint 2 Multi-Version TE Framework

A beginner's guide to using the new components.

=============================================================================
5-MINUTE OVERVIEW
=============================================================================

What Changed?
- Testerman now supports MULTIPLE test execution models
- Legacy tests (v3): Python + TTCN3-like APIs
- Future tests (ttcn3): Pure TTCN3 syntax (coming Sprint 3)
- All managed by a unified framework

Why?
- Better organization of test models
- Clearer separation of concerns
- Easier to extend with new models
- Backward compatible with existing tests

What Do I Need To Do?
- If you're writing LEGACY tests: No changes! Use TestermanTTCN3 library
- If you're starting NEW tests: Use v3 or wait for ttcn3
- If you're extending framework: Follow integration guide

=============================================================================
WRITING A v3 TEST (LEGACY MODEL)
=============================================================================

Step 1: Import the library

    from core.TestermanTTCN3 import *

Step 2: Create test class

    class MyTest(TestCase):
        """Test description"""
        def body(self):
            # Your test code here
            pass

Step 3: Implement test body

    def body(self):
        log("Starting test")
        
        # Use TestermanTTCN3 APIs
        t = Timer(10.0)
        t.start()
        
        # ... do test actions ...
        
        # Set verdict
        setverdict("pass", reason="All checks passed")

Step 4: Run standalone (development)

    if __name__ == "__main__":
        test = MyTest()
        result = test.run()
        print(result)

Step 5: Run via Testerman (production)

    # Upload test file
    # Testerman automatically detects v3 model
    # Executes via v3Handler

Full Example:

    from core.TestermanTTCN3 import *
    
    class TC_Example(TestCase):
        """Example test case"""
        
        def body(self):
            action("Initialize")
            log("This is a test")
            
            # Timer test
            t = Timer(1.0)
            t.start()
            
            import time
            time.sleep(1.1)
            
            if t.is_expired():
                log("Timer expired correctly")
                setverdict("pass")
            else:
                log("Timer did not expire")
                setverdict("fail")

=============================================================================
RUNNING A TEST
=============================================================================

Via Python Directly:

    $ cd modernization/python3/
    $ python samples/core_features_v3.py
    
    Output:
    ======================================================================
    Testerman Core Features - v3 Model (Python3)
    ======================================================================
    Running TC_TIMER...
    ----------------------------------------------------------------------
      Verdict: PASS
      Duration: 3.214s
    
    Running TC_SIMPLE_CONNECTION...
    ----------------------------------------------------------------------
      Verdict: PASS
      Duration: 0.052s
    
    ...

Via Version Manager (programmatic):

    from core.TestExecutableVersions import get_version_manager
    
    vm = get_version_manager()
    
    # Detect version
    with open("my_test.py", "r") as f:
        content = f.read()
    version = vm.detect_ats_version(content)
    
    # Get handler
    handler = vm.get_handler(version, test_id="TEST_001")
    
    # Prepare
    handler.prepare("my_test.py", "TC_Example")
    
    # Execute
    result = handler.execute()
    
    # Show results
    print(f"Verdict: {result.verdict}")
    for log in result.logs:
        print(f"[{log['level']}] {log['message']}")
    
    # Cleanup
    handler.cleanup()

Via REST API (future):

    POST /api/jobs
    {
        "ats_file": "tests/my_test.py",
        "test_class": "TC_Example",
        "timeout": 60
    }

=============================================================================
TESTERMANTTCN3 API QUICK REFERENCE
=============================================================================

Logging:

    log("Message")              # Log info message
    log("Message", "DEBUG")     # Log with level
    action("Description")       # Log action
    
Timers:

    t = Timer(5.0)              # Create 5-second timer
    t.start()                   # Start timer
    t.stop()                    # Stop timer
    t.is_running()              # Check if running
    t.is_expired()              # Check if expired
    t.get_remaining()           # Get time left
    
Verdict:

    setverdict("pass")          # Test passed
    setverdict("fail")          # Test failed
    setverdict("inconc")        # Inconclusive
    setverdict("error")         # Error
    setverdict("fail", reason="Custom reason")
    
Ports:

    port = Port("my_port")      # Create port
    port.send(message)          # Send message
    port.receive(template)      # Receive message
    port.mapped_to              # Check mapping
    
Control:

    stop()                      # Stop test immediately
    sleep(seconds)              # Sleep
    get_test_case()             # Get current test
    
Templates:

    any_()                      # Match any value
    any_or_none()               # Match any or none
    complement(value)           # Match anything except
    
Test Class:

    class MyTest(TestCase):
        def body(self):         # Override with test code
            pass
        
        def run(self):          # Execute test
        def get_result(self):    # Get result dict

=============================================================================
FILE LOCATIONS
=============================================================================

Key Components:

    Library:
    - modernization/python3/core/TestermanTTCN3.py
      ├─ TestCase (base class)
      ├─ Timer (timer management)
      ├─ Port (port operations)
      └─ Logging functions (log, action, etc.)
    
    Version Management:
    - modernization/python3/core/TestExecutableVersions.py
      ├─ VersionRegistry
      ├─ VersionLoader
      └─ VersionManager
    
    Handlers:
    - modernization/python3/core/TestExecutableHandler.py
      ├─ TEHandler (abstract)
      ├─ v3Handler (Python + TTCN3-like)
      ├─ ttcn3Handler (Pure TTCN3 - future)
      └─ HandlerFactory
    
    Metadata:
    - modernization/python3/core/TestExecutableMetadata.py
      ├─ parse_v3_metadata()
      ├─ parse_ttcn3_metadata()
      └─ parse_legacy_metadata()
    
    Samples:
    - modernization/python3/samples/core_features_v3.py
      ├─ TC_TIMER
      ├─ TC_SIMPLE_CONNECTION
      └─ TC_SIMPLE_1TON

=============================================================================
COMMON PATTERNS
=============================================================================

Pattern 1: Basic Test

    class TC_Basic(TestCase):
        def body(self):
            log("Starting")
            # Do something
            setverdict("pass")

Pattern 2: Timer-Based Synchronization

    class TC_Timeout(TestCase):
        def body(self):
            t = Timer(10.0)
            t.start()
            
            while t.is_running():
                # Do work
                action("Working...")
                sleep(0.1)
            
            if t.is_expired():
                setverdict("pass")

Pattern 3: Port Communication

    class TC_Ports(TestCase):
        def body(self):
            p1 = Port("port1")
            p2 = Port("port2")
            
            p1.send("Hello")
            msg = p2.receive("Hello")
            
            if msg:
                setverdict("pass")
            else:
                setverdict("fail")

Pattern 4: Error Handling

    class TC_Safe(TestCase):
        def body(self):
            try:
                # Risky operation
                t = Timer(1.0)
                t.start()
                # ...
                setverdict("pass")
            except Exception as e:
                log(f"Error: {e}", "ERROR")
                setverdict("error", reason=str(e))

Pattern 5: Parameterized Test

    class TC_Parameterized(TestCase):
        def __init__(self, param_value="default"):
            super().__init__()
            self.param = param_value
        
        def body(self):
            log(f"Testing with parameter: {self.param}")
            if self.param == "valid":
                setverdict("pass")
            else:
                setverdict("fail")

=============================================================================
VERSION DETECTION
=============================================================================

How Testerman Detects Your Test Version:

1. Check file content for patterns:
   - v3: `class NAME(TestCase):` or `from TestermanTTCN3 import`
   - ttcn3: `module NAME {` or `testcase NAME() runs on`
   - legacy: `# NAME | DESC | TIMEOUT` (deprecated)

2. Check metadata block:
   - XML block: `<?xml version="1.0"?>` → v3
   - Comments: `@version v3` or `@module` → ttcn3

3. If ambiguous, use v3 as default

To Force Version:

    # Add at top of file
    # @version v3
    
    Or in metadata XML:
    <metadata version="1.0">
      <version>v3</version>
    </metadata>

=============================================================================
TROUBLESHOOTING
=============================================================================

Q: Test not found
A: Check class name matches exactly
   $ python -c "import test_module; print(dir(test_module))"

Q: Import error
A: Add to PYTHONPATH
   $ export PYTHONPATH="$PYTHONPATH:$(pwd)/modernization/python3"

Q: Handler not loading
A: Check handler class exists
   $ python -c "from core.TestExecutableHandler import v3Handler; print(v3Handler)"

Q: Metadata not parsed
A: Check file format
   $ python -c "from core.TestExecutableMetadata import parse_metadata; \
     print(parse_metadata('test.py'))"

Q: Test times out
A: Increase timeout or check test logic
   Handler.timeout = 120.0  # 2 minutes

Q: Verdict is 'inconc'
A: Check setverdict() was called
   Log all verdicts: add debug log before exit

=============================================================================
NEXT STEPS
=============================================================================

For Users:
1. Write first v3 test using samples as reference
2. Run via Python directly to test
3. Upload to Testerman server
4. View results in web UI

For Developers:
1. Review PHASE4_SPRINT2_IMPLEMENTATION_SUMMARY.md
2. Check INTEGRATION_GUIDE.md for JobManager integration
3. Set up development environment
4. Contribute to next phases (TestExecutableManager, etc.)

For Contributors:
1. Read architecture overview
2. Understand version management pattern
3. Look at v3Handler as template
4. Extend with new versions following pattern

=============================================================================
GETTING HELP
=============================================================================

Documentation Files:
- PHASE4_SPRINT2_REVISED.md         ← Specification
- PHASE4_SPRINT2_IMPLEMENTATION_SUMMARY.md ← What's Built
- INTEGRATION_GUIDE.md              ← How to Integrate
- THIS FILE (QUICK_START.md)        ← Getting Started

Code Comments:
- Inline documentation in each module
- Docstrings for all classes/functions
- Examples in code

Support Channels:
1. Check documentation first
2. Review sample tests (core_features_v3.py)
3. Check code comments
4. Ask on team channel

=============================================================================
WHAT'S NEXT IN SPRINT 3?
=============================================================================

Coming Soon:
- ttcn3Handler full implementation (pure TTCN3 support)
- TTCN3 parser and compiler
- Pure TTCN3 sample tests
- Performance optimization

How This Affects You:
- v3 tests continue to work unchanged
- New tests can use pure TTCN3 syntax
- Testerman automatically routes to correct handler

=============================================================================
CHEAT SHEET
=============================================================================

Create test:

    from core.TestermanTTCN3 import *
    
    class MyTest(TestCase):
        def body(self):
            log("Test started")
            setverdict("pass")

Run test:

    python my_test.py

Check version:

    from core.TestExecutableVersions import get_version_manager
    vm = get_version_manager()
    print(vm.detect_ats_version(open("my_test.py").read()))

List APIs:

    from core.TestermanTTCN3 import *
    import inspect
    
    # List all functions
    print([name for name, obj in vars().items() if callable(obj)])

=============================================================================
GLOSSARY
=============================================================================

v3: Legacy Python model with TTCN3-like APIs
ttcn3: Pure TTCN3 syntax (future)
TE: Test Executable
Handler: Code that executes a specific TE version
VersionManager: System that detects & routes to handlers
Metadata: Test information (name, timeout, parameters)
Verdict: Test result (pass/fail/inconc/error)
TestCase: Base class for v3 tests
TestermanTTCN3: Python library providing TTCN3-like APIs
ATS: Abstract Test Suite (test file)

=============================================================================
END OF QUICK START GUIDE
=============================================================================
"""
