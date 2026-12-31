#!/usr/bin/env python3
# -*- coding: utf-8 -*-
##
# ATS Profile Manager
# Manages ATS source profiles and TE generation for different profiles
##

import os
import re
import time
import yaml
import json
from datetime import datetime
from typing import Dict, Any, Optional

try:
    import jinja2
except ImportError:
    jinja2 = None

try:
    from .python3.generator import _smart_reindent, TEGenerator as Python3TEGenerator
    from .errors import ProfileNotImplementedError
    from .metadata import normalize_metadata
except ImportError:  # Support loading this module as top-level `profile`.
    from python3.generator import _smart_reindent, TEGenerator as Python3TEGenerator
    from errors import ProfileNotImplementedError
    from metadata import normalize_metadata


class ATSProfileManager:
    """
    Manages ATS source profile metadata and TE generation.
    """
    
    def __init__(self, config_file: str):
        """
        Initialize the ATS Profile Manager.
        
        @type  config_file: str
        @param config_file: path to the profiles.yaml configuration file
        """
        self.config_file = config_file
        self.config = self._load_config(config_file)
        self.profiles = self.config.get('ats_profiles', {})
    
    def _load_config(self, config_file: str) -> Dict[str, Any]:
        """
        Load and parse the ATS profile configuration.
        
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
    
    def get_profile(self, profile: str) -> Dict[str, Any]:
        """
        Get ATS source profile metadata.
        
        @type  profile: str
        @param profile: ATS profile identifier (e.g., 'python3')
        
        @rtype: dict
        @returns: profile metadata
        """
        if profile not in self.profiles:
            raise ValueError(f"Unknown ATS profile: {profile}")
        
        return self.profiles[profile]
    
    def get_supported_profiles(self) -> list:
        """
        Get list of supported ATS profiles.
        
        @rtype: list
        @returns: list of supported profile identifiers
        """
        return list(self.profiles.keys())
    
    def is_deprecated(self, profile: str) -> bool:
        """
        Check if an ATS profile is deprecated.
        
        @type  profile: str
        @param profile: ATS profile identifier
        
        @rtype: bool
        @returns: True if deprecated, False otherwise
        """
        profile_metadata = self.get_profile(profile)
        return profile_metadata.get('deprecated', False)

    @staticmethod
    def _extract_metadata(ats_source: str) -> Dict[str, Any]:
        """Extract the JSON metadata block from ATS source, if present."""
        pattern = r'^#\s*__METADATA__BEGIN__\s*\n((?:#.*\n)*)#\s*__METADATA__END__'
        match = re.search(pattern, ats_source, re.MULTILINE)
        if not match:
            return {}
        lines = [line.lstrip('# ') for line in match.group(1).split('\n') if line.strip()]
        try:
            return json.loads('\n'.join(lines))
        except (TypeError, ValueError):
            return {}
    
    def get_template_path(self, profile: str, te_profiles_root: str) -> str:
        """
        Get the path to the TE template for an ATS profile.
        
        @type  profile: str
        @param profile: ATS profile identifier
        @type  te_profiles_root: str
        @param te_profiles_root: root directory of te_profiles
        
        @rtype: str
        @returns: full path to the template file
        """
        profile_metadata = self.get_profile(profile)
        if not profile_metadata.get('implemented', True):
            raise ProfileNotImplementedError(profile)
        template = profile_metadata.get('template')
        
        if not template:
            raise ValueError(f"No template defined for ATS profile: {profile}")
        
        template_path = os.path.join(te_profiles_root, profile, template)
        
        if not os.path.exists(template_path):
            raise FileNotFoundError(f"Template not found: {template_path}")
        
        return template_path


class TEGenerator:
    """
    Builds Test Executables (TEs) using Jinja2 templates and ATS profile metadata.
    """
    
    def __init__(self, profile_manager: ATSProfileManager, te_profiles_root: str):
        """
        Initialize the TE Generator.
        
        @type  profile_manager: ATSProfileManager
        @param profile_manager: ATS Profile Manager instance
        @type  te_profiles_root: str
        @param te_profiles_root: root directory of te_profiles
        """
        self.profile_manager = profile_manager
        self.te_profiles_root = te_profiles_root
        
        if jinja2 is None:
            raise ImportError("Jinja2 is required for TE building. Install it with: pip install jinja2")
        
        self.jinja_env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(te_profiles_root),
            trim_blocks=True,
            lstrip_blocks=True,
            keep_trailing_newline=True,
        )
        self.jinja_env.filters['pyrepr'] = repr
        self.jinja_env.filters['reindent'] = _smart_reindent
    
    def build(self, 
              ats_source: str,
              ats_name: str,
              ats_profile: str = 'python3',
              parameters: Optional[Dict[str, Any]] = None,
              output_dir: Optional[str] = None) -> str:
        """
        Build a Test Executable from ATS source code.
        
        @type  ats_source: str
        @param ats_source: the ATS source code content
        @type  ats_name: str
        @param ats_name: name of the ATS
        @type  ats_profile: str
        @param ats_profile: ATS source profile to use (default: 'python3')
        @type  parameters: dict or None
        @param parameters: test parameters
        @type  output_dir: str or None
        @param output_dir: directory to output the TE (if None, returns content)
        
        @rtype: str
        @returns: path to the generated TE or the TE content
        """
        # Get profile metadata and template path
        profile_metadata = self.profile_manager.get_profile(ats_profile)
        if not profile_metadata.get('implemented', True):
            raise ProfileNotImplementedError(ats_profile)
        template_file = profile_metadata.get('template')
        
        if not template_file:
            raise ValueError(f"No template defined for ATS profile: {ats_profile}")
        
        # Load the template
        try:
            template = self.jinja_env.get_template(f"{ats_profile}/{template_file}")
        except jinja2.TemplateNotFound:
            raise FileNotFoundError(f"Template not found: {ats_profile}/{template_file}")
        
        # The python3 template uses the same context as the profile-specific generator.
        # Keep this helper useful for callers that render a TE without creating an egg.
        metadata = normalize_metadata(
            self.profile_manager._extract_metadata(ats_source), ats_profile
        )
        now = datetime.utcnow()
        context = {
            'ats_id': ats_name,
            'ats_name': ats_name,
            'ats_dir_in_te_package': 'ats',
            'ts_version': '3.0.0',
            'ts_name': 'Testerman Server',
            'gen_time': now.strftime('%Y-%m-%d %H:%M:%S UTC'),
            'gen_timestamp': time.time(),
            'il_port': 40000,
            'tacs_port': 40001,
            'max_log_payload_size': 64 * 1024,
            'probe_paths': [],
            'codec_paths': [],
            'metadata': metadata,
            'source_ats': ats_source,
            'ats_source': ats_source,
            'timestamp': datetime.now().isoformat(),
            'ats_profile': ats_profile,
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

                if ats_profile == 'python3':
                    Python3TEGenerator(str(self.te_profiles_root))._copy_runtime_modules(
                        output_dir
                    )
                
                return te_path
            except Exception as e:
                raise Exception(f"Failed to write TE file: {e}")
        
        # Otherwise, return the content
        return te_content


# Convenience functions

def get_profile_manager(te_profiles_root: str) -> ATSProfileManager:
    """
    Create and return an ATSProfileManager instance.
    
    @type  te_profiles_root: str
    @param te_profiles_root: root directory of te_profiles
    
    @rtype: ATSProfileManager
    @returns: ATSProfileManager instance
    """
    config_file = os.path.join(te_profiles_root, 'profiles.yaml')
    return ATSProfileManager(config_file)


def get_te_generator(te_profiles_root: str) -> TEGenerator:
    """
    Create and return a TEGenerator instance.
    
    @type  te_profiles_root: str
    @param te_profiles_root: root directory of te_profiles
    
    @rtype: TEGenerator
    @returns: TEGenerator instance
    """
    profile_manager = get_profile_manager(te_profiles_root)
    return TEGenerator(profile_manager, te_profiles_root)
