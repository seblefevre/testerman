# Legacy ATS Profile

This profile identifies ATS sources written for the original Testerman runtime,
including Python 2 syntax and XML metadata. It does not generate Test
Executables yet.

Requesting TE generation for this known profile raises
`ProfileNotImplementedError` with the message:

```text
This profile is not implemented yet
```

The error retains the profile name in `ProfileNotImplementedError.profile` and is distinct from an unknown or unsupported profile name.
