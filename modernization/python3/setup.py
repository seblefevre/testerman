#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
setup.py - Legacy compatibility for direct installation.
Modern projects should use pyproject.toml with setuptools.
"""

from setuptools import setup, find_packages

setup(
    name="testerman-core",
    version="1.4.8-py3.0",
    description="Testerman core libraries (Python 3 port)",
    packages=find_packages(include=["core", "core.*"]),
    python_requires=">=3.10",
    install_requires=[
        "libxml2-python>=2.9.0",
    ],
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
