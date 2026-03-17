#!/usr/bin/env python3
# -*- coding: utf-8 -*-
##
# Language API Manager
# Manages language API metadata and TE building for different API versions
##

import os
import sys
import yaml
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional

try:
    import jinja2
except ImportError:
    jinja2 = None


class LanguageAPIManager:
    """
    Manages language API metadata and TE generation for different API versions.
    """
    
    def __init__(self, config_file: str):
        """
        Initialize the Language API Manager.
        
        @type  config_file: str
        @param config_file: path to the languages.yaml configuration file
        """
        self.config_file = config_file
        self.config = self._load_config(config_file)
        self.apis = self.config.get('language_apis', {})
    
    def _load_config(self, config_file: str) -> Dict[str, Any]:
        """
        Load and parse the language API configuration.
        
        @type  config_file: str
        @param config_file: path to the configuration file
        
        @rtype: dict
        @returns: parsed configuration
        """
        if not os.path.exists(config_file):
            raise FileNotFoundError(f"Configuration file not found: {config_file}")
        
        try:
            with open(config_file, 'r') as f:
                config = yaml.safe_load(f)
            return config
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML configuration: {e}")
        except Exception as e:
            raise Exception(f"Failed to load configuration: {e}")
    
    def get_api(self, version: str) -> Dict[str, Any]:
        """
        Get language API metadata for a specific version.
        
        @type  version: str
        @param version: API version (e.g., 'v3')
        
        @rtype: dict
        @returns: API metadata
        """
        if version not in self.apis:
            raise ValueError(f"Unknown language API version: {version}")
        
        return self.apis[version]
    
    def get_supported_versions(self) -> list:
        """
        Get list of supported API versions.
        
        @rtype: list
        @returns: list of supported version strings
        """
        return list(self.apis.keys())
    
    def is_deprecated(self, version: str) -> bool:
        """
        Check if an API version is deprecated.
        
        @type  version: str
        @param version: API version
        
        @rtype: bool
        @returns: True if deprecated, False otherwise
        """
        api = self.get_api(version)
        return api.get('deprecated', False)
    
    def get_template_path(self, version: str, te_support_root: str) -> str:
        """
        Get the path to the TE template for a specific version.
        
        @type  version: str
        @param version: API version
        @type  te_support_root: str
        @param te_support_root: root directory of te_support
        
        @rtype: str
        @returns: full path to the template file
        """
        api = self.get_api(version)
        template = api.get('template')
        
        if not template:
            raise ValueError(f"No template defined for API version: {version}")
        
        template_path = os.path.join(te_support_root, version, template)
        
        if not os.path.exists(template_path):
            raise FileNotFoundError(f"Template not found: {template_path}")
        
        return template_path


class TEBuilder:
    """
    Builds Test Executables (TEs) using Jinja2 templates and language API metadata.
    """
    
    def __init__(self, language_api_manager: LanguageAPIManager, te_support_root: str):
        """
        Initialize the TE Builder.
        
        @type  language_api_manager: LanguageAPIManager
        @param language_api_manager: Language API Manager instance
        @type  te_support_root: str
        @param te_support_root: root directory of te_support
        """
        self.api_manager = language_api_manager
        self.te_support_root = te_support_root
        
        if jinja2 is None:
            raise ImportError("Jinja2 is required for TE building. Install it with: pip install jinja2")
        
        self.jinja_env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(te_support_root),
            trim_blocks=True,
            lstrip_blocks=True
        )
    
    def build(self, 
              ats_source: str,
              ats_name: str,
              version: str = 'v3',
              parameters: Optional[Dict[str, Any]] = None,
              output_dir: Optional[str] = None) -> str:
        """
        Build a Test Executable from ATS source code.
        
        @type  ats_source: str
        @param ats_source: the ATS source code content
        @type  ats_name: str
        @param ats_name: name of the ATS
        @type  version: str
        @param version: language API version to use (default: 'v3')
        @type  parameters: dict or None
        @param parameters: test parameters
        @type  output_dir: str or None
        @param output_dir: directory to output the TE (if None, returns content)
        
        @rtype: str
        @returns: path to the generated TE or the TE content
        """
        # Get API metadata and template path
        api = self.api_manager.get_api(version)
        template_file = api.get('template')
        
        if not template_file:
            raise ValueError(f"No template defined for API version: {version}")
        
        # Load the template
        try:
            template = self.jinja_env.get_template(f"{version}/{template_file}")
        except jinja2.TemplateNotFound:
            raise FileNotFoundError(f"Template not found: {version}/{template_file}")
        
        # Prepare template context
        context = {
            'ats_name': ats_name,
            'ats_source': ats_source,
            'timestamp': datetime.now().isoformat(),
            'version': version,
            'log_level': 'info',
            'parameters': parameters or {},
        }
        
        # Render the template
        try:
            te_content = template.render(context)
        except jinja2.TemplateError as e:
            raise Exception(f"Failed to render TE template: {e}")
        
        # If output_dir is provided, write the TE file
        if output_dir:
            te_path = os.path.join(output_dir, '__main__.py')
            os.makedirs(output_dir, exist_ok=True)
            
            try:
                with open(te_path, 'w', encoding='utf-8') as f:
                    f.write(te_content)
                
                # Make the file executable
                os.chmod(te_path, 0o755)
                
                return te_path
            except Exception as e:
                raise Exception(f"Failed to write TE file: {e}")
        
        # Otherwise, return the content
        return te_content


# Convenience functions

def get_language_api_manager(te_support_root: str) -> LanguageAPIManager:
    """
    Create and return a LanguageAPIManager instance.
    
    @type  te_support_root: str
    @param te_support_root: root directory of te_support
    
    @rtype: LanguageAPIManager
    @returns: LanguageAPIManager instance
    """
    config_file = os.path.join(te_support_root, 'languages.yaml')
    return LanguageAPIManager(config_file)


def get_te_builder(te_support_root: str) -> TEBuilder:
    """
    Create and return a TEBuilder instance.
    
    @type  te_support_root: str
    @param te_support_root: root directory of te_support
    
    @rtype: TEBuilder
    @returns: TEBuilder instance
    """
    api_manager = get_language_api_manager(te_support_root)
    return TEBuilder(api_manager, te_support_root)
