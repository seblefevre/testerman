#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
setup.py - Legacy compatibility for direct installation.
Modern projects should use pyproject.toml with setuptools.
"""

from setuptools import setup, find_packages

setup(
    name="testerman-core",
    version="3.0.0",
    description="Testerman core libraries (Python 3 port)",
    packages=find_packages(include=[
        "core", "core.*", "te_profiles", "te_profiles.*", "plugins", "plugins.*"
    ]),
    package_data={
        "te_profiles": ["profiles.yaml"],
        "te_profiles.python3": ["template.jinja2"],
        "plugins.codecs.ber": ["asn/*.asn"],
    },
    python_requires=">=3.10",
    install_requires=["jinja2>=3.0", "PyYAML>=6.0"],
    extras_require={
        "dev": [
            "pytest>=7.0",
            "pytest-cov>=4.0",
            "pytest-asyncio>=0.21",
            "pytest-mock>=3.10",
            "black>=23.0",
            "flake8>=6.0",
            "mypy>=1.0",
            "isort>=5.12",
            "bandit>=1.7",
        ],
    },
)
