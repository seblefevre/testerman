**Python 2 -> Python 3 Migration Strategy**

Summary
-------
Port the server, agent controller, agent code, and core libraries to Python 3. The GUI client (QTesterman) may be ported in a later phase (consider porting to PyQt5/PySide6) or replaced by a web client.

High-level approach
-------------------
- Use a branch-based migration: `modernize/python3`.
- Keep tests passing incrementally. Add CI (GitHub Actions) with Python 3.10 and 3.11.
- Prefer minimal behavior changes; aim for compatibility shims where practical.

Phased checklist
----------------
1. Prep
   - Add `pyproject.toml` and `tox.ini` (or GitHub Actions workflows).
   - Add automated unit tests harness if missing.
2. Static modernization
   - Run `futurize`/`modernize` (libpasteurize) in `--stage2` mode for codebase.
   - Manually review changes for network/bytes semantics.
3. Bytes vs Strings
   - Carefully audit modules handling binary payloads (Message encoding / Pickle).
   - Replace Python2 `str`-pickling-based payloads with explicit JSON or protobuf-based payloads (see agent protocol redesign).
4. Library updates
   - Replace `BaseHTTPServer`, `SocketServer` with `http.server` and `socketserver`.
   - Replace `xmlrpclib`/`SimpleXMLRPCServer` usage with a temporary adapter layer to the new REST API.
   - Replace `cPickle`, `StringIO`, `urllib`, `urlparse` with Python3 equivalents.
5. Tests & Runtime
   - Run test suite under Python 3, fix issues. Add lints, `mypy` for selected modules.
6. Backwards compatibility considerations
   - ATS scripts written in Python2 are explicitly out-of-scope; document that TE compatibility will be broken and provide a migration guide for TE authors.
   - Provide an optional compatibility agent that runs a Python2 runtime in a container to execute legacy ATS if needed.

Key risks & mitigations
----------------------
- Binary payloads and Pickle: migrate to safe, cross-language encodings (JSON, protobuf). Avoid untrusted `pickle` over the wire.
- Third-party module API changes: update or pin supported versions; replace unmaintained dependencies.

Deliverables for Phase 1
------------------------
- A working Python 3 server branch with all core modules ported.
- CI pipeline validating Python 3 builds and running unit tests.
- Documentation describing breaking changes for ATS authors and the migration steps.
