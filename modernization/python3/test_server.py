#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Test script for Testerman Server

Tests:
1. Import all required modules
2. CLI argument handling
3. Configuration setup
4. Server initialization
5. REST API availability (if running)
"""

import sys
import os
import subprocess
import time
import json
import socket
from pathlib import Path
from typing import Dict, Any

# Add path
_modernization_path = Path(__file__).parent.parent
sys.path.insert(0, str(_modernization_path))


def test_imports() -> bool:
    """Test that all required modules can be imported"""
    print("\n" + "="*70)
    print("TEST 1: Module Imports")
    print("="*70)
    
    modules = [
        ('core.ConfigManager', 'ConfigManager, instance'),
        ('core.Versions', 'getServerVersion'),
        ('core.TestExecutableManager', 'TestExecutableManager'),
        ('core.TestExecutableVersions', 'VersionManager'),
        ('services.job_scheduler', 'JobScheduler, JobStatus'),
        ('services.log_streamer', 'LogStreamer'),
        ('services.rest_api', 'app'),
        ('services.websocket_events', 'EventManager'),
    ]
    
    all_ok = True
    for module_name, items in modules:
        try:
            exec(f"from {module_name} import {items}")
            print(f"  ✅ {module_name}")
        except ImportError as e:
            print(f"  ❌ {module_name}: {e}")
            all_ok = False
    
    return all_ok


def test_cli_help() -> bool:
    """Test CLI --help"""
    print("\n" + "="*70)
    print("TEST 2: CLI Help")
    print("="*70)
    
    try:
        result = subprocess.run(
            [sys.executable, 'core/TestermanServer.py', '--help'],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        if result.returncode == 0:
            print(f"  ✅ CLI help works")
            print(f"\n{result.stdout}")
            return True
        else:
            print(f"  ❌ CLI help failed: {result.stderr}")
            return False
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False


def test_cli_version() -> bool:
    """Test CLI --version"""
    print("\n" + "="*70)
    print("TEST 3: CLI Version")
    print("="*70)
    
    try:
        result = subprocess.run(
            [sys.executable, 'core/TestermanServer.py', '--version'],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        if result.returncode == 0:
            print(f"  ✅ Version: {result.stdout.strip()}")
            return True
        else:
            print(f"  ❌ Version check failed")
            return False
    except SystemExit:
        # argparse --version causes SystemExit(0)
        print(f"  ✅ --version works (argparse)")
        return True
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False


def test_config_manager() -> bool:
    """Test ConfigManager initialization"""
    print("\n" + "="*70)
    print("TEST 4: ConfigManager")
    print("="*70)
    
    try:
        from core.ConfigManager import instance, reset_instance
        
        # Reset to start fresh
        reset_instance()
        
        # Get instance
        cm = instance()
        print(f"  ✅ ConfigManager instance created")
        
        # Test registration
        cm.register('test.key', 'test_value')
        value = cm.get('test.key')
        
        if value == 'test_value':
            print(f"  ✅ Configuration get/set works")
            return True
        else:
            print(f"  ❌ Configuration get/set failed")
            return False
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False


def test_server_startup() -> bool:
    """Test server startup (without keeping it running)"""
    print("\n" + "="*70)
    print("TEST 5: Server Startup")
    print("="*70)
    
    try:
        # Start server with timeout
        proc = subprocess.Popen(
            [sys.executable, 'core/TestermanServer.py'],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        
        # Wait for startup message
        time.sleep(3)
        
        # Check if process is still running
        if proc.poll() is None:
            print(f"  ✅ Server started (PID: {proc.pid})")
            
            # Try to connect
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(2)
                result = sock.connect_ex(('127.0.0.1', 8080))
                sock.close()
                
                if result == 0:
                    print(f"  ✅ Server listening on 127.0.0.1:8080")
                else:
                    print(f"  ⚠️  Server running but not responding to connections")
            except Exception as e:
                print(f"  ⚠️  Could not verify connectivity: {e}")
            
            # Stop the server
            proc.terminate()
            try:
                proc.wait(timeout=5)
                print(f"  ✅ Server shutdown cleanly")
            except subprocess.TimeoutExpired:
                proc.kill()
                print(f"  ⚠️  Server had to be killed")
            
            return True
        else:
            _, stderr = proc.communicate(timeout=2)
            print(f"  ❌ Server failed to start")
            print(f"     Error: {stderr[:200]}")
            return False
    except Exception as e:
        print(f"  ❌ Error: {e}")
        return False


def test_docker_available() -> bool:
    """Test if Docker is available"""
    print("\n" + "="*70)
    print("TEST 6: Docker Availability")
    print("="*70)
    
    try:
        result = subprocess.run(
            ['docker', '--version'],
            capture_output=True,
            text=True,
            timeout=5
        )
        
        if result.returncode == 0:
            print(f"  ✅ Docker installed: {result.stdout.strip()}")
            return True
        else:
            print(f"  ❌ Docker not available")
            return False
    except FileNotFoundError:
        print(f"  ⚠️  Docker not found in PATH")
        return False
    except Exception as e:
        print(f"  ⚠️  Error: {e}")
        return False


def main():
    """Run all tests"""
    print("\n")
    print("╔" + "="*68 + "╗")
    print("║" + " "*20 + "TESTERMAN SERVER TEST SUITE" + " "*21 + "║")
    print("╚" + "="*68 + "╝")
    
    results = {}
    
    # Run tests
    results['imports'] = test_imports()
    results['cli_help'] = test_cli_help()
    results['cli_version'] = test_cli_version()
    results['config'] = test_config_manager()
    results['startup'] = test_server_startup()
    results['docker'] = test_docker_available()
    
    # Summary
    print("\n" + "="*70)
    print("SUMMARY")
    print("="*70)
    
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"  {status}: {test_name}")
    
    print(f"\n  Total: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n✅ All tests passed! Server is ready to use.")
        print("\nNext steps:")
        print("  1. Start the server:")
        print("     python3 core/TestermanServer.py")
        print("  2. Access the API:")
        print("     http://127.0.0.1:8080/api/v1/docs")
        print("  3. Or run in Docker:")
        print("     docker-compose up testerman-server")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed. Review output above.")
        return 1


if __name__ == '__main__':
    os.chdir(Path(__file__).parent)
    sys.exit(main())
