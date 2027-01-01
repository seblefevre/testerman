# ATS Profiles and Test Executable Generation

This directory contains the ATS source profiles and the profile-specific generators used to build Testerman Test Executables (TEs).

An **ATS profile** describes how an ATS source is written and which runtime it uses. It is not a profile of the generated TE: the generated TE is an opaque executable artifact. Job metadata exposes that artifact as `te_file` and its build profile as `te_profile`; `ats_profile` remains the source-profile name.

## Directory Structure

```
python3/
├── te_profiles/
│   ├── profiles.yaml       # ATS profile metadata and implementation versions
│   ├── profile.py          # ATSProfileManager and generic TEGenerator helpers
│   ├── errors.py           # Shared profile errors
│   ├── python3/            # Python 3 profile implementation, version 1.0.0
│   │   ├── generator.py    # Active Python 3 TE generator
│   │   ├── template.jinja2 # TE generation template
│   │   ├── TestermanTTCN3.py
│   │   └── ...             # Bundled runtime modules
│   ├── legacy/             # Legacy ATS identification, version 1.0.0
│   │   └── generator.py    # Detection only; TE generation is not implemented
│   └── __init__.py
└── plugins/                # Shared Python 3 plugins for TEs and agents
    ├── codecs/
    │   ├── __init__.py
    │   └── BuiltinCodecs.py # pickle, base64, and json codecs
    └── __init__.py
```

Each profile implementation has its own version. The server version is independent of profile versions.

## Profile Selection

The server selects an ATS profile in this order:

1. An explicit `ats_profile` override from the CLI or REST request.
2. The `ats_profile` field in the ATS JSON metadata.
3. The default profile, `python3`.

The active `python3` profile is implemented by `te_profiles/python3/generator.py` (version `1.0.0`). The `legacy` profile (version `1.0.0`) identifies original Testerman ATS sources, including XML metadata and Python 2 constructs. Its TE generator intentionally raises `ProfileNotImplementedError` with `This profile is not implemented yet`; this is different from an unknown or unsupported profile name.

## Configuration

`profiles.yaml` defines ATS profile metadata:

```yaml
ats_profiles:
  python3:
    name: "Python 3 TTCN-3 API"
    description: "Python 3 port of the original TTCN-3 API"
    version: "1.0.0"
    python_version: "3.10+"
    executable: "python3"
    template: "template.jinja2"
    libraries:
      - "TestermanTTCN3.py"
  legacy:
    name: "Legacy TTCN-3 API"
    version: "1.0.0"
    implemented: false
```

## TE Building

The server dispatches to the profile-specific generator through `TestermanJobManager._create_te()`:

```text
ATS source + selected ATS profile
    -> te_profiles/<profile>/generator.py
    -> TEGenerator.create_te()
    -> rendered __main__.py
    -> self-contained test.egg
```

The generic helpers in `profile.py` provide profile metadata management and a separate generic `TEGenerator` interface:

```python
from te_profiles.profile import get_profile_manager, get_te_generator

profiles_root = '/path/to/te_profiles'
manager = get_profile_manager(profiles_root)
print(manager.get_supported_profiles())  # ['python3', 'legacy']

generator = get_te_generator(profiles_root)
te_code = generator.build(
    ats_source=ats_source,
    ats_name='my_test',
    ats_profile='python3',
    parameters={'param1': 'value1'},
)
```

The server uses `te_profiles/python3/generator.py` directly; it does not use the generic helper in `profile.py` for dispatch.

## Generated TE Structure

```
job-xxxx/
├── source.ats              # Original ATS source
├── te/
│   ├── __main__.py        # Generated entry point (source artifact)
│   ├── ...                # Runtime modules
│   └── plugins/           # Shared Python 3 plugin tree
│       └── codecs/
│           └── BuiltinCodecs.py
└── test.egg               # Executable TE returned as te_file
```

The Python 3 egg bundles the generated entry point, the runtime modules required by the template (`TestermanTTCN3.py`, `TestermanTCI.py`, `TestermanSA.py`, `TestermanPA.py`, `TestermanCD.py`, and `CodecManager.py`), and the complete `plugins` tree. The generator returns this egg as `te_file`; the generated `te/__main__.py` is a source artifact, not the executable TE returned in job metadata.

`plugins/codecs/BuiltinCodecs.py` registers the sample `pickle`, `base64`, and `json` codecs used by `core_features.ats`. Text base64 values round-trip as text, while binary values remain `bytes`. Additional codec plugins can still be loaded with the TE's `--codec-paths` option; the bundled module uses a package-qualified name to avoid collisions with an external `Samples.py` plugin.

## Server and CLI Integration

`TestermanJobManager` validates the ATS metadata, selects the profile, and invokes its generator. The CLI and REST API accept the same override:

```bash
testerman ats info samples/core_features.ats
testerman ats build-te samples/core_features.ats --ats-profile python3 -o core_features.egg
testerman ats run samples/core_features.ats --ats-profile python3
testerman ats convert samples/legacy/core_features.ats > converted.ats
```

`ats convert` calls the server-side conversion service at
`POST /testerman/run/v1/ats/convert` and writes only the converted ATS to
stdout. The default conversion accepts one legacy ATS with XML metadata,
replaces it with Python 3 JSON metadata, and migrates core Python 2 syntax.
It does not convert imported modules or other associated files. Input that is
not a legacy ATS is rejected with HTTP `400`.

REST requests use the `ats_profile` JSON field on `/testerman/run/v1/jobs/schedule-ats` and `/testerman/run/v1/jobs/build-te`. A known profile whose generator is not implemented returns HTTP `501 Not Implemented`; an unknown profile remains an HTTP `400` client error.

## Dependencies

- Python 3.10 or newer
- Jinja2 for TE template rendering
- PyYAML for profile configuration parsing

Install dependencies with:

```bash
python3 -m pip install jinja2 pyyaml
```

## Test Case Execution

A generated egg can be executed directly:

```bash
python3 test.egg --help
```

## References

- [TTCN-3 Standard](https://www.etsi.org/deliver/etsi_es/201800_201899/201873/01.02.01_60/es_201873v010201p.pdf)
- [Testerman Documentation](https://testerman.readthedocs.io/)
- [Jinja2 Template Engine](https://jinja.palletsprojects.com/)

## License

This file is part of Testerman, a test automation system.
Copyright (c) 2008-2024 Sebastien Lefevre and other contributors

Licensed under the GNU General Public License v2.0
