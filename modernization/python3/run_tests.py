#!/usr/bin/env python
"""
Test Suite Runner for Phase 4 Sprint 2

Runs all tests and generates coverage report

Usage:
    python run_tests.py                    # Run all tests
    python run_tests.py --verbose          # Run with verbose output
    python run_tests.py --coverage         # Generate coverage report
    python run_tests.py test_ttcn3_api     # Run specific test module

Exit codes:
    0 - All tests passed
    1 - One or more tests failed
    2 - Test discovery or execution error
"""

import sys
import os
from pathlib import Path

# Add parent to path
sys.path.insert(0, str(Path(__file__).parent))

import unittest
import argparse
from io import StringIO


def discover_tests(pattern='test_*.py'):
    """Discover all tests matching pattern"""
    loader = unittest.TestLoader()
    test_dir = Path(__file__).parent / 'tests'
    
    # Ensure tests directory exists
    if not test_dir.exists():
        print(f"ERROR: Tests directory not found at {test_dir}")
        return None
    
    suite = loader.discover(str(test_dir), pattern=pattern)
    return suite


def run_tests(suite, verbosity=1):
    """Run test suite and return results"""
    runner = unittest.TextTestRunner(verbosity=verbosity, stream=sys.stdout)
    result = runner.run(suite)
    return result


def generate_summary(result):
    """Generate test execution summary"""
    print("\n" + "="*70)
    print("TEST EXECUTION SUMMARY")
    print("="*70)
    
    total = result.testsRun
    passed = total - len(result.failures) - len(result.errors)
    failed = len(result.failures)
    errors = len(result.errors)
    
    print(f"Total tests:  {total}")
    print(f"Passed:       {passed} ({100*passed//total if total > 0 else 0}%)")
    print(f"Failed:       {failed}")
    print(f"Errors:       {errors}")
    
    if result.skipped:
        print(f"Skipped:      {len(result.skipped)}")
    
    print("="*70)
    
    if result.wasSuccessful():
        print("✓ All tests passed!")
        return 0
    else:
        print("✗ Some tests failed")
        
        if result.failures:
            print("\nFailed tests:")
            for test, traceback in result.failures:
                print(f"  - {test}")
        
        if result.errors:
            print("\nErrors:")
            for test, traceback in result.errors:
                print(f"  - {test}")
        
        return 1


def try_generate_coverage(test_dir):
    """Try to generate coverage report if coverage module available"""
    try:
        import coverage
        
        print("\nGenerating coverage report...")
        
        cov = coverage.Coverage(source=['core', 'tools'])
        cov.start()
        
        # Re-run tests with coverage
        loader = unittest.TestLoader()
        suite = loader.discover(str(test_dir), pattern='test_*.py')
        runner = unittest.TextTestRunner(verbosity=0)
        runner.run(suite)
        
        cov.stop()
        cov.save()
        
        # Print coverage report
        print("\nCoverage Report:")
        print("-" * 70)
        cov.report()
        
        # Generate HTML report
        cov.html_report(directory='htmlcov')
        print("\nHTML coverage report generated in htmlcov/")
        
        return True
    
    except ImportError:
        print("\nNote: Install 'coverage' package to generate coverage reports:")
        print("  pip install coverage")
        return False


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='Test runner for Phase 4 Sprint 2',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )
    
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Verbose output'
    )
    
    parser.add_argument(
        '--coverage',
        action='store_true',
        help='Generate coverage report'
    )
    
    parser.add_argument(
        '--module', '-m',
        help='Run specific test module (e.g., test_ttcn3_api)'
    )
    
    parser.add_argument(
        '--list', '-l',
        action='store_true',
        help='List available test modules'
    )
    
    args = parser.parse_args()
    
    test_dir = Path(__file__).parent / 'tests'
    
    # List available tests
    if args.list:
        print("Available test modules:")
        for test_file in sorted(test_dir.glob('test_*.py')):
            print(f"  - {test_file.stem}")
        return 0
    
    # Determine which tests to run
    if args.module:
        pattern = f'{args.module}.py'
    else:
        pattern = 'test_*.py'
    
    # Discover tests
    suite = discover_tests(pattern)
    if suite is None or suite.countTestCases() == 0:
        print(f"No tests found matching pattern: {pattern}")
        return 2
    
    print(f"Discovered {suite.countTestCases()} tests")
    print("-" * 70)
    
    # Run tests
    verbosity = 2 if args.verbose else 1
    result = run_tests(suite, verbosity=verbosity)
    
    # Generate summary
    exit_code = generate_summary(result)
    
    # Generate coverage if requested
    if args.coverage and result.wasSuccessful():
        try_generate_coverage(test_dir)
    
    return exit_code


if __name__ == '__main__':
    sys.exit(main())
