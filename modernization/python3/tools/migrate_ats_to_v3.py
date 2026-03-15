"""
Legacy ATS to v3 Python Migration Tool

Converts legacy TTCN3-like test files to Python3 + TestermanTTCN3 format.

Usage:
    python migrate_ats_to_v3.py input.ats output.py
    python migrate_ats_to_v3.py --validate input.ats
    python migrate_ats_to_v3.py --report input.ats

Features:
    - Syntax transformation (legacy → v3)
    - API mapping (old → new)
    - Compatibility validation
    - Migration warnings & errors
    - Report generation

Module: modernization/python3/tools/migrate_ats_to_v3.py
"""

import re
import sys
import argparse
from pathlib import Path
from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass


# ============================================================================
# Data Structures
# ============================================================================

@dataclass
class MigrationReport:
    """Migration analysis report"""
    input_file: str
    output_file: Optional[str] = None
    lines_processed: int = 0
    lines_migrated: int = 0
    warnings: List[str] = None
    errors: List[str] = None
    unmigrated_constructs: List[str] = None
    success_rate: float = 0.0
    
    def __post_init__(self):
        if self.warnings is None:
            self.warnings = []
        if self.errors is None:
            self.errors = []
        if self.unmigrated_constructs is None:
            self.unmigrated_constructs = []


# ============================================================================
# API Mapping
# ============================================================================

# Mapping of legacy constructs to v3 equivalents
API_MAPPING = {
    # Verdict functions
    'pass': '"pass"',
    'fail': '"fail"',
    'inconc': '"inconc"',
    'error': '"error"',
    
    # Type conversions
    'integer': 'int',
    'boolean': 'bool',
    'string': 'str',
    'float': 'float',
}

# Legacy patterns and their v3 replacements
PATTERN_REPLACEMENTS = [
    # Comment headers
    (r'##\s*\n', '"""\n'),  # Opening docstring
    (r'^\s*##\s*$', '"""'),  # Closing docstring
    
    # Class definitions
    (r'class\s+(\w+)\s*\(TestCase\)\s*:', r'class \1(TestCase):'),
    
    # Function calls - timer methods
    (r't\.timeout\(\)', 't.is_expired()'),
    (r't\.running\(\)', 't.is_running()'),
    (r't\.read\(\)', 't.get_remaining()'),
    
    # Port operations
    (r'\.send\((.*?)\)', r'.send(\1)'),  # Already v3 compatible
    (r'\.receive\((.*?)\)', r'.receive(\1)'),  # Already v3 compatible
    
    # Verdict setting
    (r'setverdict\s*\(\s*pass\s*\)', 'setverdict("pass")'),
    (r'setverdict\s*\(\s*fail\s*\)', 'setverdict("fail")'),
    (r'setverdict\s*\(\s*inconc\s*\)', 'setverdict("inconc")'),
    (r'setverdict\s*\(\s*error\s*\)', 'setverdict("error")'),
    
    # Template functions
    (r'greater_than\((.*?)\)', r'# Template: greater_than(\1) - implement custom comparison'),
    (r'less_than\((.*?)\)', r'# Template: less_than(\1) - implement custom comparison'),
    (r'any_value\(\)', 'any_()'),
    
    # Control flow
    (r'\balt\(\s*\[', 'activate(['),
    (r'\bstop\(\)', 'stop()'),
]

# Constructs that don't have direct v3 equivalents
UNMIGRATED_PATTERNS = [
    r'template\s+\w+\s*{',  # Template definitions
    r'type\s+\w+\s*{',      # Type definitions
    r'control\s*{',         # Control blocks
    r'module\s+\w+\s*{',    # Module definitions
]


# ============================================================================
# Analyzer
# ============================================================================

class LegacyATSAnalyzer:
    """Analyzes legacy ATS for migration compatibility"""
    
    def __init__(self, content: str):
        self.content = content
        self.lines = content.split('\n')
        self.report = MigrationReport(input_file="<input>")
    
    def analyze(self) -> MigrationReport:
        """Analyze compatibility"""
        self.report.lines_processed = len(self.lines)
        
        # Check for unmigrated constructs
        for line in self.lines:
            for pattern in UNMIGRATED_PATTERNS:
                if re.search(pattern, line):
                    construct = line.strip()[:50]
                    if construct not in self.report.unmigrated_constructs:
                        self.report.unmigrated_constructs.append(construct)
        
        # Check structure
        if 'class' in self.content and 'TestCase' in self.content:
            self.report.warnings.append("Already looks like v3 format")
        elif 'testcase' in self.content.lower():
            self.report.warnings.append("Might be pure TTCN3 (not legacy)")
        
        # Check for imports
        if 'import' not in self.content:
            self.report.warnings.append("No imports found - ensure TestermanTTCN3 is imported")
        
        # Calculate success rate
        unmigrated_count = len(self.report.unmigrated_constructs)
        if unmigrated_count == 0:
            self.report.success_rate = 1.0
        else:
            self.report.success_rate = max(0.0, 1.0 - (unmigrated_count * 0.1))
        
        return self.report


# ============================================================================
# Converter
# ============================================================================

class LegacyToV3Converter:
    """Converts legacy ATS to v3 Python"""
    
    def __init__(self, content: str):
        self.content = content
        self.lines = content.split('\n')
        self.report = MigrationReport(input_file="<input>")
    
    def convert(self) -> Tuple[str, MigrationReport]:
        """Convert legacy to v3 format"""
        self.report.lines_processed = len(self.lines)
        
        # Add imports if missing
        converted_lines = self._add_imports()
        
        # Convert content
        converted_content = '\n'.join(converted_lines)
        
        # Apply replacements
        for pattern, replacement in PATTERN_REPLACEMENTS:
            converted_content = re.sub(pattern, replacement, converted_content, flags=re.MULTILINE)
        
        # Check for issues
        self._check_issues(converted_content)
        
        # Calculate statistics
        new_lines = converted_content.split('\n')
        self.report.lines_migrated = len([l for l in new_lines if l.strip() and not l.strip().startswith('#')])
        self.report.success_rate = self.report.lines_migrated / max(1, self.report.lines_processed)
        
        return converted_content, self.report
    
    def _add_imports(self) -> List[str]:
        """Add necessary imports if missing"""
        has_imports = any('import' in line for line in self.lines)
        
        if not has_imports:
            self.report.warnings.append("Added missing imports")
            imports = [
                '"""',
                'Testerman ATS - v3 Model (Ported from Legacy)',
                'Auto-migrated from legacy format',
                '"""',
                '',
                'from core.TestermanTTCN3 import *',
                '',
            ]
            return imports + self.lines
        
        return self.lines
    
    def _check_issues(self, content: str):
        """Check for potential issues"""
        
        # Check for unmigrated constructs
        for pattern in UNMIGRATED_PATTERNS:
            if re.search(pattern, content):
                construct = re.search(pattern, content).group()
                self.report.warnings.append(f"Unmigrated construct: {construct}")
                if construct not in self.report.unmigrated_constructs:
                    self.report.unmigrated_constructs.append(construct)
        
        # Check for custom templates
        if 'template' in content.lower() and 'template' not in ['pass', 'fail']:
            self.report.warnings.append("Custom templates detected - verify compatibility")
        
        # Check for alt blocks
        if 'alt' in content.lower():
            self.report.warnings.append("Alt blocks converted - verify activation")


# ============================================================================
# Main CLI
# ============================================================================

def migrate_file(input_path: str, output_path: str) -> MigrationReport:
    """
    Migrate a single file
    
    Args:
        input_path: Path to legacy ATS file
        output_path: Path to output v3 file
    
    Returns:
        MigrationReport
    """
    input_file = Path(input_path)
    if not input_file.exists():
        report = MigrationReport(input_file=input_path)
        report.errors.append(f"File not found: {input_path}")
        return report
    
    # Read file
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            content = f.read()
    except IOError as e:
        report = MigrationReport(input_file=input_path)
        report.errors.append(f"Cannot read file: {e}")
        return report
    
    # Convert
    converter = LegacyToV3Converter(content)
    converted_content, report = converter.convert()
    report.input_file = input_path
    report.output_file = output_path
    
    # Write output
    try:
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(converted_content)
    except IOError as e:
        report.errors.append(f"Cannot write output: {e}")
        return report
    
    return report


def analyze_file(input_path: str) -> MigrationReport:
    """
    Analyze file for migration compatibility
    
    Args:
        input_path: Path to legacy ATS file
    
    Returns:
        MigrationReport
    """
    input_file = Path(input_path)
    if not input_file.exists():
        report = MigrationReport(input_file=input_path)
        report.errors.append(f"File not found: {input_path}")
        return report
    
    # Read file
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            content = f.read()
    except IOError as e:
        report = MigrationReport(input_file=input_path)
        report.errors.append(f"Cannot read file: {e}")
        return report
    
    # Analyze
    analyzer = LegacyATSAnalyzer(content)
    report = analyzer.analyze()
    report.input_file = input_path
    
    return report


def print_report(report: MigrationReport):
    """Print migration report"""
    print()
    print("=" * 70)
    print("Migration Report")
    print("=" * 70)
    print(f"Input:              {report.input_file}")
    if report.output_file:
        print(f"Output:             {report.output_file}")
    print(f"Lines processed:    {report.lines_processed}")
    print(f"Lines migrated:     {report.lines_migrated}")
    print(f"Success rate:       {report.success_rate * 100:.1f}%")
    
    if report.errors:
        print()
        print("Errors:")
        for error in report.errors:
            print(f"  ✗ {error}")
    
    if report.warnings:
        print()
        print("Warnings:")
        for warning in report.warnings:
            print(f"  ⚠ {warning}")
    
    if report.unmigrated_constructs:
        print()
        print("Unmigrated constructs:")
        for construct in report.unmigrated_constructs:
            print(f"  - {construct}")
    
    print()
    print("=" * 70)
    print()


def main():
    """Command-line interface"""
    parser = argparse.ArgumentParser(
        description="Migrate legacy ATS files to v3 Python format"
    )
    parser.add_argument("input", help="Input ATS file (legacy format)")
    parser.add_argument("output", nargs="?", help="Output Python file (v3 format)")
    parser.add_argument(
        "--validate", action="store_true",
        help="Validate file without converting"
    )
    parser.add_argument(
        "--report", action="store_true",
        help="Generate compatibility report"
    )
    
    args = parser.parse_args()
    
    if args.validate or args.report:
        # Analyze mode
        report = analyze_file(args.input)
        print_report(report)
        if report.errors:
            sys.exit(1)
    else:
        # Migration mode
        if not args.output:
            print("Error: output file required for migration")
            sys.exit(1)
        
        report = migrate_file(args.input, args.output)
        print_report(report)
        
        if report.errors:
            sys.exit(1)
        
        if report.warnings or report.unmigrated_constructs:
            print("Migration completed with warnings. Review the output file.")
            sys.exit(0)
        else:
            print("Migration completed successfully!")
            sys.exit(0)


if __name__ == "__main__":
    main()
