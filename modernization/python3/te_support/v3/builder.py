# -*- coding: utf-8 -*-
##
# V3 Language API - Test Executable Builder
# Handles TE building for language API v3
##

import os
import sys
import logging
import zipfile
from typing import Dict, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class TeBuilder:
    """
    Test Executable Builder for Language API v3.
    
    Builds Python3-based Test Executables using the v3 TTCN-3 API.
    """
    
    def __init__(self, te_support_root: str):
        """
        Initialize the V3 TE Builder.
        
        @type  te_support_root: str
        @param te_support_root: root directory of te_support folder
        """
        self.te_support_root = te_support_root
        self.v3_dir = os.path.join(te_support_root, 'v3')
        
        # Validate v3 directory structure
        self._validate_structure()
    
    def _validate_structure(self):
        """Validate that v3 directory has required files."""
        required_files = [
            os.path.join(self.v3_dir, 'template.jinja2'),
            os.path.join(self.v3_dir, 'TestermanTTCN3.py'),
        ]
        
        for req_file in required_files:
            if not os.path.exists(req_file):
                raise FileNotFoundError(f"V3 builder: required file not found: {req_file}")
        
        logger.debug(f"V3 builder validated: {self.v3_dir}")
    
    def create_te(self,
                  job_id: str,
                  ats_source: str,
                  ats_file: str,
                  version: str = 'v3') -> Dict[str, str]:
        """
        Create a Test Executable from ATS source.
        
        @type  job_id: str
        @param job_id: unique job identifier
        @type  ats_source: str
        @param ats_source: the ATS source code
        @type  ats_file: str
        @param ats_file: path to the ATS source file on disk
        @type  version: str
        @param version: language API version (should be 'v3')
        
        @rtype: dict
        @returns: dict with 'te_file' and 'te_egg' paths
        """
        logger.info(f"Job {job_id}: V3 builder creating TE")
        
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
            
            # Step 3: Write TE Python file
            te_file = os.path.join(te_dir, '__main__.py')
            with open(te_file, 'w', encoding='utf-8') as f:
                f.write(te_code)
            os.chmod(te_file, 0o755)
            
            logger.info(f"Job {job_id}: TE file written to {te_file}")
            
            # Step 4: Create Python egg package
            te_egg = os.path.join(job_dir, 'test.egg')
            self._create_egg_package(te_dir, te_egg)
            
            logger.info(f"Job {job_id}: TE egg created at {te_egg}")
            
            return {
                'te_file': te_file,
                'te_egg': te_egg,
            }
        
        except Exception as e:
            logger.error(f"Job {job_id}: Failed to create TE: {e}")
            import traceback
            traceback.print_exc()
            raise
    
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
            from datetime import datetime
            
            # Create Jinja2 environment pointing to v3 directory
            jinja_env = jinja2.Environment(
                loader=jinja2.FileSystemLoader(self.v3_dir),
                trim_blocks=True,
                lstrip_blocks=True
            )
            
            # Load template
            template = jinja_env.get_template('template.jinja2')
            
            # Prepare context
            ats_name = os.path.splitext(os.path.basename(ats_file))[0]
            context = {
                'ats_name': ats_name,
                'ats_source': ats_source,
                'timestamp': datetime.now().isoformat(),
                'version': 'v3',
                'log_level': 'info',
                'parameters': {},
            }
            
            # Render template
            te_code = template.render(context)
            
            logger.debug(f"Job {job_id}: Template rendered successfully")
            return te_code
        
        except jinja2.TemplateError as e:
            raise Exception(f"Template rendering failed: {e}")
        except Exception as e:
            raise Exception(f"Failed to render template: {e}")
    
    def _create_egg_package(self, te_dir: str, egg_path: str) -> None:
        """
        Create a Python egg package from the TE directory.
        
        @type  te_dir: str
        @param te_dir: directory containing TE files
        @type  egg_path: str
        @param egg_path: path where egg file should be created
        """
        try:
            with zipfile.ZipFile(egg_path, 'w', zipfile.ZIP_DEFLATED) as egg:
                for root, dirs, files in os.walk(te_dir):
                    for file in files:
                        file_path = os.path.join(root, file)
                        arcname = os.path.relpath(file_path, te_dir)
                        egg.write(file_path, arcname)
            
            logger.debug(f"Egg package created: {egg_path}")
        
        except Exception as e:
            raise Exception(f"Failed to create egg package: {e}")
