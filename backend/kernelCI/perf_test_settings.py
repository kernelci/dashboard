"""
Settings for performance tests.

Inherits from test_settings but enables migrations for proper database setup.
"""

from kernelCI.test_settings import *  # noqa: F403, F401

# test_settings skips migrations except kernelCI_cache. Perf tests need the
# real schema for every app.
MIGRATION_MODULES = {}
