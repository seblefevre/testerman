"""
Test Executable Metadata Parsing

Handles metadata extraction and parsing for different TE versions.

Module: modernization/python3/core/TestExecutableMetadata.py
"""

import re
import xml.etree.ElementTree as ET
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from pathlib import Path


# ============================================================================
# Metadata Structures
# ============================================================================

@dataclass
class TestParameter:
    """Test parameter definition"""
    name: str
    type: str  # string, integer, float, boolean, list, dict
    default: Any
    description: str = ""
    required: bool = False
    choices: Optional[List[Any]] = None


@dataclass
class TestMetadata:
    """Complete test metadata"""
    name: str
    version: str  # v3, ttcn3, legacy
    description: str = ""
    timeout: float = 60.0
    parameters: Dict[str, TestParameter] = None
    imports: List[str] = None
    dependencies: List[str] = None
    tags: List[str] = None
    groups: List[str] = None
    prerequisites: str = ""
    postconditions: str = ""
    
    def __post_init__(self):
        if self.parameters is None:
            self.parameters = {}
        if self.imports is None:
            self.imports = []
        if self.dependencies is None:
            self.dependencies = []
        if self.tags is None:
            self.tags = []
        if self.groups is None:
            self.groups = []


# ============================================================================
# v3 Metadata Parser
# ============================================================================

def parse_v3_metadata(ats_path: str) -> Optional[TestMetadata]:
    """
    Parse metadata from v3 ATS file.
    
    v3 uses Python docstrings and XML metadata blocks.
    
    Example:
        # __METADATA__BEGIN__
        # <?xml version="1.0" encoding="utf-8" ?>
        # <metadata version="1.0">
        #   <description>Test description</description>
        #   <parameters>
        #     <parameter name="PX_PARAM" type="string" default="value">Description</parameter>
        #   </parameters>
        # </metadata>
        # __METADATA__END__
        
        class MyTest(TestCase):
            '''Test docstring'''
            def body(self):
                pass
    """
    try:
        with open(ats_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except IOError:
        return None
    
    # Extract name from filename
    test_name = Path(ats_path).stem
    
    # Extract metadata block if present
    metadata_block = _extract_xml_metadata_block(content)
    
    if metadata_block:
        return _parse_xml_metadata(metadata_block, test_name)
    else:
        # Parse from Python docstrings and comments
        return _parse_python_metadata(content, test_name)


def _extract_xml_metadata_block(content: str) -> Optional[str]:
    """Extract XML metadata block from content"""
    pattern = r'#\s*__METADATA__BEGIN__\s*\n(.*?)\n#\s*__METADATA__END__'
    match = re.search(pattern, content, re.DOTALL)
    
    if match:
        # Remove comment markers
        block = match.group(1)
        lines = [line.lstrip('#').strip() for line in block.split('\n')]
        return '\n'.join(lines)
    
    return None


def _parse_xml_metadata(xml_block: str, test_name: str) -> Optional[TestMetadata]:
    """Parse XML metadata block"""
    try:
        root = ET.fromstring(xml_block)
    except ET.ParseError:
        return None
    
    # Extract basic info
    description = root.findtext('description', '')
    
    # Extract parameters
    parameters = {}
    params_elem = root.find('parameters')
    if params_elem is not None:
        for param_elem in params_elem.findall('parameter'):
            param_name = param_elem.get('name', '')
            param_type = param_elem.get('type', 'string')
            param_default = param_elem.get('default', '')
            param_desc = param_elem.text or ''
            
            # Type conversion
            if param_type == 'boolean':
                param_default = param_default.lower() in ('true', '1', 'yes')
            elif param_type == 'integer':
                try:
                    param_default = int(param_default)
                except ValueError:
                    param_default = 0
            elif param_type == 'float':
                try:
                    param_default = float(param_default)
                except ValueError:
                    param_default = 0.0
            
            parameters[param_name] = TestParameter(
                name=param_name,
                type=param_type,
                default=param_default,
                description=param_desc,
            )
    
    # Extract groups
    groups = []
    groups_elem = root.find('groups')
    if groups_elem is not None:
        for group_elem in groups_elem.findall('group'):
            groups.append(group_elem.text or '')
    
    # Extract prerequisites
    prerequisites = root.findtext('prerequisites', '')
    
    return TestMetadata(
        name=test_name,
        version='v3',
        description=description,
        timeout=60.0,
        parameters=parameters,
        prerequisites=prerequisites,
        groups=groups,
    )


def _parse_python_metadata(content: str, test_name: str) -> TestMetadata:
    """Parse metadata from Python comments and docstrings"""
    
    # Extract class docstring
    class_pattern = r'class\s+(\w+)\s*\([^)]*\):\s*"""(.*?)"""'
    class_match = re.search(class_pattern, content, re.DOTALL)
    
    description = ""
    if class_match:
        description = class_match.group(2).strip()
    
    # Extract parameters from comments
    parameters = {}
    param_pattern = r'#\s*PX_(\w+)\s*[:=]\s*(.*?)(?:\n|#)'
    for match in re.finditer(param_pattern, content):
        param_name = f"PX_{match.group(1)}"
        param_value = match.group(2).strip()
        
        parameters[param_name] = TestParameter(
            name=param_name,
            type='string',
            default=param_value,
        )
    
    # Extract timeout from comments
    timeout = 60.0
    timeout_pattern = r'#\s*TIMEOUT\s*[:=]\s*(\d+(?:\.\d+)?)'
    timeout_match = re.search(timeout_pattern, content)
    if timeout_match:
        timeout = float(timeout_match.group(1))
    
    # Extract tags from comments
    tags = []
    tags_pattern = r'#\s*@tags?\s*[:=]\s*(.*?)(?:\n|#)'
    tags_match = re.search(tags_pattern, content)
    if tags_match:
        tags = [t.strip() for t in tags_match.group(1).split(',')]
    
    return TestMetadata(
        name=test_name,
        version='v3',
        description=description,
        timeout=timeout,
        parameters=parameters,
        tags=tags,
    )


# ============================================================================
# ttcn3 Metadata Parser
# ============================================================================

def parse_ttcn3_metadata(ats_path: str) -> Optional[TestMetadata]:
    """
    Parse metadata from ttcn3 ATS file.
    
    ttcn3 uses comments within TTCN3 module syntax.
    
    Example:
        module MyModule {
            // @description Test description
            // @timeout 60
            // @version v1
            
            testcase TC_Example() runs on MTC {
                // test code
            }
        }
    """
    try:
        with open(ats_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except IOError:
        return None
    
    # Extract name from filename or module declaration
    test_name = Path(ats_path).stem
    
    module_pattern = r'module\s+(\w+)\s*{'
    module_match = re.search(module_pattern, content)
    if module_match:
        test_name = module_match.group(1)
    
    # Extract metadata from comments
    description = ""
    timeout = 60.0
    tags = []
    
    # Look for @description
    desc_pattern = r'@description\s+(.*?)(?=\n|//|$)'
    desc_match = re.search(desc_pattern, content)
    if desc_match:
        description = desc_match.group(1).strip()
    
    # Look for @timeout
    timeout_pattern = r'@timeout\s+(\d+(?:\.\d+)?)'
    timeout_match = re.search(timeout_pattern, content)
    if timeout_match:
        timeout = float(timeout_match.group(1))
    
    # Look for @tags
    tags_pattern = r'@tags?\s+(.*?)(?=\n|//|$)'
    tags_match = re.search(tags_pattern, content)
    if tags_match:
        tags = [t.strip() for t in tags_match.group(1).split(',')]
    
    # Extract module imports
    imports = []
    import_pattern = r'import\s+from\s+(\w+)\s*'
    for match in re.finditer(import_pattern, content):
        imports.append(match.group(1))
    
    return TestMetadata(
        name=test_name,
        version='ttcn3',
        description=description,
        timeout=timeout,
        tags=tags,
        imports=imports,
    )


# ============================================================================
# Legacy Metadata Parser
# ============================================================================

def parse_legacy_metadata(ats_path: str) -> Optional[TestMetadata]:
    """
    Parse metadata from legacy ATS file format.
    
    Legacy uses pipe-delimited format (deprecated).
    """
    try:
        with open(ats_path, 'r', encoding='utf-8') as f:
            content = f.read()
    except IOError:
        return None
    
    test_name = Path(ats_path).stem
    
    # Extract from pipe-delimited format
    # Format: # TEST_NAME | DESCRIPTION | TIMEOUT
    legacy_pattern = r'#\s*(\w+)\s*\|\s*(.*?)\s*\|\s*(\d+)'
    legacy_match = re.search(legacy_pattern, content)
    
    if legacy_match:
        test_name = legacy_match.group(1)
        description = legacy_match.group(2).strip()
        timeout = float(legacy_match.group(3))
    else:
        description = ""
        timeout = 60.0
    
    return TestMetadata(
        name=test_name,
        version='legacy',
        description=description,
        timeout=timeout,
    )


# ============================================================================
# Generic Metadata Parser
# ============================================================================

def parse_metadata(ats_path: str, version: Optional[str] = None) -> Optional[TestMetadata]:
    """
    Parse metadata from ATS file using appropriate parser for version.
    
    Args:
        ats_path: Path to ATS file
        version: Version hint (if known). If not provided, will try all parsers.
    
    Returns:
        Parsed metadata or None if parsing fails
    """
    if version == "v3":
        return parse_v3_metadata(ats_path)
    elif version == "ttcn3":
        return parse_ttcn3_metadata(ats_path)
    elif version == "legacy":
        return parse_legacy_metadata(ats_path)
    else:
        # Try all parsers
        for parser in [parse_v3_metadata, parse_ttcn3_metadata, parse_legacy_metadata]:
            result = parser(ats_path)
            if result:
                return result
        return None


# ============================================================================
# Metadata Validation
# ============================================================================

def validate_metadata(metadata: TestMetadata) -> tuple[bool, List[str]]:
    """
    Validate metadata completeness and consistency.
    
    Returns:
        (is_valid, list_of_errors)
    """
    errors = []
    
    if not metadata.name:
        errors.append("Metadata missing: name")
    
    if not metadata.version:
        errors.append("Metadata missing: version")
    elif metadata.version not in ('v3', 'ttcn3', 'legacy'):
        errors.append(f"Unknown version: {metadata.version}")
    
    if metadata.timeout <= 0:
        errors.append("Invalid timeout: must be positive")
    
    for param_name, param in metadata.parameters.items():
        if not param.type:
            errors.append(f"Parameter {param_name}: missing type")
    
    return len(errors) == 0, errors


# ============================================================================
# Module Export
# ============================================================================

__all__ = [
    'TestParameter',
    'TestMetadata',
    'parse_v3_metadata',
    'parse_ttcn3_metadata',
    'parse_legacy_metadata',
    'parse_metadata',
    'validate_metadata',
]
