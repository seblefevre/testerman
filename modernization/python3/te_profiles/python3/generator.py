# -*- coding: utf-8 -*-
##
# Python 3 ATS Profile - Test Executable Generator
# Handles TE generation for the python3 ATS source profile
##

import io
import json
import os
import re
import shutil
import sys
import logging
import time
import tokenize
import zipfile
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path

from te_profiles.metadata import normalize_metadata

logger = logging.getLogger(__name__)


def _smart_reindent(code: str, indent_str: str = '    ', extra_levels: int = 1) -> str:
    """
    Python 3 port of the original TEFactory.smartReindent().

    Re-indents ATS source code so it can sit inside a try: block inside the
    generated TE.  Uses the Python tokenizer, so multi-line string literals
    (docstrings, etc.) are reproduced verbatim without extra indentation being
    injected into their content.

    Tabs in the original source are replaced by ``indent_str`` (4 spaces by
    default), and ``extra_levels`` additional indent levels are prepended to
    every logical line.

    Falls back to a simple line-prefix approach if tokenization fails (e.g.
    the ATS already contains a syntax error).
    """
    source = io.StringIO(code)
    last_tok_end_pos = 0
    last_tok_line = 0
    indent_level = 0
    ret: list = []
    try:
        for toknum, tokval, (srow, scol), (erow, ecol), tok_line in tokenize.generate_tokens(source.readline):
            if toknum == tokenize.INDENT:
                indent_level += 1
            elif toknum == tokenize.DEDENT:
                indent_level -= 1
            else:
                if last_tok_line < srow:
                    # New logical line: add the extra outer indent + block indent
                    ret.append(extra_levels * indent_str)
                    last_tok_line = erow
                    ret.append(indent_level * indent_str)
                else:
                    # Same line: preserve original spacing between tokens
                    ret.append(tok_line[last_tok_end_pos:scol])
                last_tok_end_pos = ecol
                ret.append(tokval)
    except tokenize.TokenError:
        # Fallback: simple prefix on every line (doesn't handle multiline strings)
        return '\n'.join(extra_levels * indent_str + line for line in code.splitlines())
    return ''.join(ret)


class TEGenerator:
    """
    Generates a Test Executable for the python3 ATS source profile.
    
    Builds Python 3-based Test Executables using the Python 3 TTCN-3 API.
    """
    
    def __init__(self, te_profiles_root: str):
        """
        Initialize the python3 TE Generator.
        
        @type  te_profiles_root: str
        @param te_profiles_root: root directory of te_profiles
        """
        self.te_profiles_root = os.path.abspath(te_profiles_root)
        self.profile_dir = os.path.join(self.te_profiles_root, 'python3')
        # Plugins live beside te_profiles in the Python 3 project/package.
        self.plugins_dir = os.path.join(
            os.path.dirname(self.te_profiles_root), 'plugins'
        )
        
        # Validate python3 directory structure
        self._validate_structure()
    
    def _validate_structure(self):
        """Validate that the python3 profile directory has required files."""
        required_files = [os.path.join(self.profile_dir, 'template.jinja2')]
        required_files.extend(
            os.path.join(self.profile_dir, module)
            for module in self._runtime_modules()
        )
        
        for req_file in required_files:
            if not os.path.exists(req_file):
                raise FileNotFoundError(f"Python 3 generator: required file not found: {req_file}")
        if not os.path.isdir(self.plugins_dir):
            raise FileNotFoundError(
                f"Python 3 generator: required plugin directory not found: {self.plugins_dir}"
            )
        
        logger.debug(f"Python 3 generator validated: {self.profile_dir}")
    
    def create_te(self,
                  job_id: str,
                  ats_source: str,
                  ats_file: str,
                  ats_profile: str = 'python3') -> Dict[str, str]:
        """
        Create a Test Executable from ATS source.
        
        @type  job_id: str
        @param job_id: unique job identifier
        @type  ats_source: str
        @param ats_source: the ATS source code
        @type  ats_file: str
        @param ats_file: path to the ATS source file on disk
        @type  ats_profile: str
        @param ats_profile: ATS source profile (should be 'python3')
        
        @rtype: dict
        @returns: dict with the executable TE egg path in 'te_file'
        """
        logger.info(f"Job {job_id}: Python 3 generator creating TE")
        
        try:
            # Import required modules
            try:
                import jinja2
            except ImportError:
                raise ImportError("Jinja2 is required for TE building. Install: pip install jinja2")
            
            # Step 1: Create job directories
            job_dir = os.path.dirname(ats_file)
            te_dir = os.path.join(job_dir, 'te')
            os.makedirs(te_dir, exist_ok=True)
            
            logger.debug(f"Job {job_id}: TE directory created at {te_dir}")
            
            # Step 2: Load and render Jinja2 template
            te_code = self._render_template(job_id, ats_source, ats_file)
            
            # Step 3: Write the generated entry point into the TE directory.
            entry_point = os.path.join(te_dir, '__main__.py')
            with open(entry_point, 'w', encoding='utf-8') as f:
                f.write(te_code)
            os.chmod(entry_point, 0o755)
            
            logger.info(f"Job {job_id}: TE entry point written to {entry_point}")
            
            # Step 4: Create the executable Python egg. This also copies the
            # runtime modules beside the entry point for direct execution.
            te_file = os.path.join(job_dir, 'test.egg')
            self._create_egg_package(te_dir, te_file)
            
            logger.info(f"Job {job_id}: TE egg created at {te_file}")
            
            return {'te_file': te_file}
        
        except Exception as e:
            logger.error(f"Job {job_id}: Failed to create TE: {e}")
            import traceback
            traceback.print_exc()
            raise
    
    def _extract_metadata(self, ats_source: str) -> Dict[str, Any]:
        """Extract and normalize JSON metadata from ATS source code."""
        pattern = r'^#\s*__METADATA__BEGIN__\s*\n((?:#.*\n)*)#\s*__METADATA__END__'
        match = re.search(pattern, ats_source, re.MULTILINE)
        if not match:
            return normalize_metadata({}, "python3")
        raw = match.group(1)
        lines = [line.lstrip('# ') for line in raw.split('\n') if line.strip()]
        json_str = '\n'.join(lines)
        try:
            metadata = json.loads(json_str)
        except Exception as e:
            logger.warning(f"Failed to parse ATS metadata JSON: {e}")
            metadata = {}
        return normalize_metadata(metadata, "python3")

    def _render_template(self, job_id: str, ats_source: str, ats_file: str) -> str:
        """
        Render the Jinja2 template with ATS source.

        @type  job_id: str
        @param job_id: job identifier
        @type  ats_source: str
        @param ats_source: ATS source code
        @type  ats_file: str
        @param ats_file: path to ATS file

        @rtype: str
        @returns: rendered TE code
        """
        try:
            import jinja2

            # Create Jinja2 environment pointing to the python3 profile directory
            jinja_env = jinja2.Environment(
                loader=jinja2.FileSystemLoader(self.profile_dir),
                trim_blocks=True,
                lstrip_blocks=True,
                keep_trailing_newline=True,
            )

            # Register pyrepr filter so templates can use {{ var | pyrepr }}
            # to produce a valid Python literal representation of any value.
            jinja_env.filters['pyrepr'] = repr

            # Register reindent filter: Python 3 port of smartReindent().
            # Used for inline ATS source expansion: {{ source_ats | reindent }}
            jinja_env.filters['reindent'] = _smart_reindent

            # Load template
            template = jinja_env.get_template('template.jinja2')

            # Derive basic IDs
            ats_name = os.path.splitext(os.path.basename(ats_file))[0]
            # Build a stable ATS identifier: use the repository-relative path
            # when available, otherwise just the basename.
            ats_id = ats_name

            # Extract metadata from the ATS source
            metadata = self._extract_metadata(ats_source)

            now = datetime.utcnow()
            gen_timestamp = time.time()

            # Full template context
            context = {
                # Generation-time identifiers
                'ats_id':                ats_id,
                'ats_dir_in_te_package': 'ats',   # sub-dir name inside egg
                'ts_version':            '3.0.0',
                'ts_name':               'Testerman Server',
                'gen_time':              now.strftime('%Y-%m-%d %H:%M:%S UTC'),
                'gen_timestamp':         gen_timestamp,

                # Network defaults (can be overridden at TE runtime)
                'il_port':               40000,
                'tacs_port':             40001,

                # Runtime limits
                'max_log_payload_size':  64 * 1024,

                # Plugin search paths (empty by default; configurable at runtime)
                'probe_paths':           [],
                'codec_paths':           [],

                # ATS-level metadata (parameters, groups, description, …)
                'metadata':              metadata,

                # The ATS source code itself
                'source_ats':            ats_source,
            }

            # Render template
            te_code = template.render(context)

            logger.debug(f"Job {job_id}: Template rendered successfully")
            return te_code

        except jinja2.TemplateError as e:
            raise Exception(f"Template rendering failed: {e}")
        except Exception as e:
            raise Exception(f"Failed to render template: {e}")
    
    def _copy_runtime_modules(self, te_dir: str) -> None:
        """Copy the required runtime modules next to the generated TE."""
        for module in self._runtime_modules():
            source = os.path.join(self.profile_dir, module)
            destination = os.path.join(te_dir, module)
            if os.path.abspath(source) != os.path.abspath(destination):
                with open(source, 'rb') as source_stream:
                    contents = source_stream.read()
                with open(destination, 'wb') as destination_stream:
                    destination_stream.write(contents)

    def _copy_plugins(self, te_dir: str) -> None:
        """Copy the shared plugin tree into the generated TE."""
        if not os.path.isdir(self.plugins_dir):
            raise FileNotFoundError(
                f"Python 3 generator: required plugin directory not found: {self.plugins_dir}"
            )
        destination = os.path.join(te_dir, 'plugins')
        if os.path.abspath(self.plugins_dir) == os.path.abspath(destination):
            return
        shutil.copytree(
            self.plugins_dir,
            destination,
            ignore=shutil.ignore_patterns('__pycache__', '*.pyc', '*.pyo'),
            dirs_exist_ok=True,
        )

    def _copy_te_files(self, te_dir: str) -> None:
        """Copy runtime modules and bundled plugins for either TE format."""
        self._copy_runtime_modules(te_dir)
        self._copy_plugins(te_dir)

    @staticmethod
    def _runtime_modules() -> list:
        """Return the runtime modules required by every generated TE."""
        return [
            'TestermanTTCN3.py',
            'TestermanTCI.py',
            'TestermanSA.py',
            'TestermanPA.py',
            'TestermanCD.py',
            'CodecManager.py',
        ]

    def _create_egg_package(self, te_dir: str, egg_path: str) -> None:
        """
        Create a Python egg package from the TE directory.

        The resulting zip/egg contains:
        - ``__main__.py``      – the rendered TE script
        - ``TestermanTTCN3.py`` – the Python 3 TTCN-3 runtime
        - ``TestermanTCI.py``  – TCI logging interface
        - ``TestermanSA.py``   – TRI system adapter
        - ``TestermanPA.py``   – TRI platform adapter (timers)
        - ``TestermanCD.py``   – codec dispatcher
        - ``CodecManager.py``  – codec manager
        - ``plugins/``         – shared codec and future probe plugins

        When run with ``python test.egg``, Python adds the zip to sys.path
        so all bundled modules resolve to the self-contained copies.

        @type  te_dir: str
        @param te_dir: directory containing TE files (must include __main__.py)
        @type  egg_path: str
        @param egg_path: path where egg file should be created
        """
        self._copy_te_files(te_dir)

        try:
            with zipfile.ZipFile(egg_path, 'w', zipfile.ZIP_DEFLATED) as egg:
                # The TE directory contains the entry point and every required
                # runtime module, so each archive member is written only once.
                for root, dirs, files in os.walk(te_dir):
                    dirs[:] = [name for name in dirs if name != '__pycache__']
                    for file in files:
                        if file.endswith(('.pyc', '.pyo')):
                            continue
                        file_path = os.path.join(root, file)
                        arcname = os.path.relpath(file_path, te_dir)
                        egg.write(file_path, arcname)
                        logger.debug(f"Bundled {arcname} into egg")

            logger.debug(f"Egg package created: {egg_path}")

        except Exception as e:
            raise Exception(f"Failed to create egg package: {e}")
