# ATS Profiles and Test Executable Generation

This directory contains the ATS source profiles and the profile-specific generators used to build Testerman Test Executables (TEs).

An **ATS profile** describes how an ATS source is written and which runtime it uses. It is not a profile of the generated TE: the generated TE is an opaque executable artifact.

## Directory Structure

```
te_profiles/
├── profiles.yaml           # ATS profile metadata
├── profile.py              # ATSProfileManager and generic TEGenerator helpers
├── python3/
│   ├── generator.py        # Active Python 3 TE generator
│   ├── template.jinja2     # TE generation template
│   ├── TestermanTTCN3.py   # Python 3 TTCN-3 runtime
│   └── ...                 # Bundled runtime modules
└── __init__.py
```

The sibling `plugins/` directory contains the shared Python 3 codec plugins
(and later probe plugins). The generator copies this complete tree into each
TE as `te/plugins` and includes it in the egg.

## Profile Selection

The server selects an ATS profile in this order:

1. An explicit `ats_profile` override from the CLI or REST request.
2. The `ats_profile` field in the ATS JSON metadata.
3. The default profile, `python3`.

The active `python3` profile is implemented by `te_profiles/python3/generator.py`. The `legacy` entry in `profiles.yaml` is deprecated and has no active generator.

## Configuration

`profiles.yaml` defines ATS profile metadata:

```yaml
ats_profiles:
  python3:
    name: "Python 3 TTCN-3 API"
    description: "Python 3 port of the original TTCN-3 API"
    python_version: "3.10+"
    executable: "python3"
    template: "template.jinja2"
    libraries:
      - "TestermanTTCN3.py"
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
│   ├── __main__.py        # Generated Test Executable
│   ├── TestermanTCI.py    # JSON Lines TCI logger
│   ├── ...                # Other required runtime modules
│   └── plugins/           # Shared Python 3 plugin tree
└── test.egg               # Self-contained Python egg
```

The Python 3 egg bundles the generated entry point, the runtime modules required by the template, and the complete `plugins` tree. The same files are copied beside `__main__.py`, so direct execution and egg execution use the same logger and codecs. `plugins/codecs/BuiltinCodecs.py` provides the sample `pickle`, `base64`, and `json` codecs; external codec plugins remain available through `--codec-paths`.

## TCI JSON log format

`TestermanTCI.py` writes one JSON object per line (JSON Lines). Each event has this shape:

```json
{
  "event": "user",
  "class": "user",
  "ts": 1700000000.0,
  "tc": "TC_1",
  "value": "message"
}
```

`event` replaces the former XML element name, and the former XML attributes are fields at the root of the event. `ts` is the numeric Unix timestamp. `value` contains the event payload and is omitted when it is `None`; empty strings, zero, and `false` are retained. Structured Testerman values become native JSON objects, arrays, strings, numbers, booleans, or null. Bytes and strings containing null characters are represented as `{"encoding": "base64", "value": "..."}`. Message, template, system, and action payloads use named fields in `value` instead of concatenated XML.

## Server and CLI Integration

`TestermanJobManager` validates the ATS metadata, selects the profile, and invokes its generator. The CLI and REST API accept the same override:

```bash
testerman ats info samples/core_features.ats
testerman ats build-te samples/core_features.ats --ats-profile python3 -o core_features.egg
testerman ats run samples/core_features.ats --ats-profile python3
```

REST requests use the `ats_profile` JSON field on `/api/v1/jobs/schedule-ats` and `/api/v1/jobs/build-te`.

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
