Project: Testerman — Modernization spec-kit
=========================================

Overview
--------
This document set defines a modernization plan for Testerman, a distributed
TTCN-3 based test automation framework written in Python 2 and PyQt4. The goal
is to port the codebase to Python 3, replace legacy XML-RPC client APIs with a
REST + WebSocket real-time API suitable for web and other clients, and upgrade
agent<->controller communications to a bi-directional streaming protocol (gRPC
recommended). This spec-kit is intended to guide an engineering implementation
over a phased roadmap.

Contents
--------
- `purpose.md` — respecified project purpose and goals
- `migration-python3.md` — Python 2 -> Python 3 migration strategy and checklist
- `api-rest-ws.md` — REST + WebSocket API design (endpoints, shapes, auth)
- `agent-protocol.md` — Agent <-> Controller protocol redesign (gRPC proposal)
- `roadmap-tasks.md` — detailed tasklist and milestones (sprints)

How to use
----------
Place this folder in the repo and iterate on each file. Use the task list to
manage implementation sprints. Each file is written to be copy/paste friendly
for spec-kit or internal documentation.
