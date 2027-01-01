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

Major things to do:

- remaining legacy protocol codecs (HTTP, RTSP, XML, SIP, MAP, etc.)
- probe support (local and remote, so testerman agent)
- new rich client (web based this time, implementing this "REST API" and ws exclusively)

Things to clean up:

- Documentation. A lot of leftovers of previous plans, which were not followed carefully.
