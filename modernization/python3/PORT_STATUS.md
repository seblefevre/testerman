# Testerman 3 (port to python) status

This tracks the current state of this port, which proved to be less straightforward than
initially foreseen, even with the help of AI agents.
I'm using mostly local models though (currently Mistral 5 Nano).

Current state:

- Ws ported to "REST API" (need a better name for that), with ats submission and job control.
- Simplified server model: only a single server, no independent TACS (agent controller server)...
  for now at least.
- ATS profiles support (translated into TE profiles). A new default profile, "python3", to use
  with Testerman 3 native python3 support. A "legacy" profile is still not available (would
  use python2, as older Testerman ATSes).
- Reworked testerman cli, limited feature support for now.
- Job scheduler. States:
  - (ats submitted -> create TE; if fails, no job created).
  - queued
  - -> running (if nb of running TEs/jobs is < a concurrency limit)
  - -> completed (sucessful)|failed|stopped (interrupted/cancelled somehow)
- job cancellation/list/info
- ats info (metadata extraction, no job or TE created)
- way to watch a job (tracking its state changes), via streaming (ws support in the "REST API")
- logs collection (Il interface renamed into TE-LOG interface) and streaming/watching
- shared Python 3 plugin tree (`plugins/codecs`) bundled into generated TEs;
  sample codecs (pickle, base64, json), including nested codec templates;
  the core_features sample passes

Migrated codecs (Python 3, registered in generated TEs):

- `pickle`, `base64`, `json` (`BuiltinCodecs.py`)
- `gzip` (`Gzip.py`)
- `http.request`, `http.response` (`Http.py`, including incremental decoding)
- `rtsp.request`, `rtsp.response` (`Rtsp.py`)
- `sdp` (`Sdp.py`)
- `sip`, `sip.basic` (`Sip.py`, `SipBasic.py`)
- `sms.tpdu.SMS-DELIVER` (`SmsTpdu.py`)
- `tbcd`, `packed.7bit`, `gsm.AddressString` (`Telephony.py`)
- `xer.lite`, `xer.noprolog`, `xer.iso`, `xer.canonical` (`XerLite.py`)
- GSM 03.38 alphabet conversion helpers (`gsm0338.py`)
- BER runtime and generated ASN.1 declarations (`plugins/codecs/ber`)
- Python 3 ASN.1 compiler and bundled PLY lexer/parser (`plugins/codecs/ber`),
  including package-relative generated imports and recursive type references
- ASN.1 source definitions copied unchanged to `plugins/codecs/ber/asn`
- `map.RoutingInfoForSM-Arg`, `map.RoutingInfoForSM-Res`,
  `map.MT-ForwardSM-Arg`, `map.MT-ForwardSM-Res`,
  `map.MO-ForwardSM-Arg`, `map.MO-ForwardSM-Res`, `map.MAP-DialoguePDU`
  (`MapCodec.py`)
- `snmp.v1`, `snmp.v2c` (`SnmpCodecs.py`)
- `tcap`, `tcap.DialoguePDU` (`TcapCodec.py`)

Deferred codecs and reasons:

- `xml`, SOAP security/signature: legacy `libxml2` and `M2Crypto` dependencies
  are not available in the Python 3 environment; a replacement XML/crypto
  implementation is needed before porting them.
- `sua`: legacy `xdrlib` is unavailable on Python 3.14; its XDR packing needs
  a Python 3 replacement or a separate compatibility implementation.
- The legacy ASN.1 grammar still has limitations shared with the Python 2
  compiler: unnumbered OID components, value assignments, operation/error
  macros, and some extension syntax are rejected. Cross-module `IMPORTS` are
  parsed but not emitted by the legacy generator. The compiler supports the
  self-contained declarations used by the ported BER codecs; these grammar
  limitations remain separate work if broader ASN.1 generation is required.

Major things to do:

- finish the deferred codec families above
- probe support (local and remote, so testerman agent)
- new rich client (web based this time, implementing this "REST API" and ws exclusively)

Things to clean up:

- Documentation. A lot of leftovers of previous plans, which were not followed carefully.
