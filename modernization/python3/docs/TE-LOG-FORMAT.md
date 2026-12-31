# TE-LOG format

## Overview

TE-LOG is the JSON Lines (JSONL) representation of Testerman Test Executable
(TE) log events. It replaces the former XML event representation for the
Python 3 TE profile.

A log file contains **one complete JSON object per line**. It is not a JSON
array and is not one large JSON document. Each line is UTF-8 encoded and ends
with a newline. The TCI serializer emits compact JSON without HTML escaping or
CDATA sections.

The server-owned execution log is named `execution.jsonl`. Standalone TE
execution can select another destination with `--log-filename`; `-` writes the
JSONL records to standard output.

## Event envelope

Every TE-LOG event has the following root-level fields:

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `event` | string | yes | Event name, such as `ats-started` or `testcase-started`. |
| `class` | string | yes | Application log class: `event`, `user`, `internal`, `system`, or `action`. |
| `ts` | number | yes | Event time as a numeric Unix timestamp in seconds. |
| `value` | any JSON value | no | Event payload. Omitted when the payload is `None`. |

Additional event-specific fields are placed directly at the root of the object.
There is no nested `attributes` object and no `timestamp` field in current TCI
output. For example:

```json
{"event":"ats-started","class":"event","ts":1700000000.0,"id":"example"}
{"event":"user","class":"user","ts":1700000000.1,"tc":"TC_1","value":"hello"}
{"event":"system-sent","class":"system","ts":1700000000.2,"tsi-port":"P1","value":{"label":"request","payload":{"encoding":"base64","value":"AA=="},"sut-address":"tcp://sut"}}
```

The examples above show the event structure; actual TCI output uses compact
JSON on one line per event.

`value` is omitted when it is `None`. Empty strings, zero, and `false` are
valid values and are retained. A nested `null` inside an object or array is also
retained; only a top-level `value: null` is omitted.

## Payload values

Testerman values are converted to JSON-compatible values as follows:

| Testerman value | JSON representation |
| --- | --- |
| `dict` | JSON object; field names are converted to strings. |
| `list` | JSON array. |
| two-item tuple `(choiceName, choiceValue)` | `{"choice": "choiceName", "value": <converted value>}`. |
| `bytes`, `bytearray`, `memoryview` | `{"encoding":"base64","value":"<base64>"}`. |
| string containing a null character | Base64 of its UTF-8 bytes, using the same encoding object. |
| string | JSON string, without XML/HTML escaping. |
| `None` | JSON `null` when nested in a payload. |
| boolean, integer, finite float | Corresponding JSON boolean or number. |
| other object | Its string representation, when available. |

Objects with a `toMessage()` method are converted through that method first.
Non-finite floats are represented as strings so the emitted JSON remains valid.
The base64 representation uses no embedded line breaks.

Message, template, system, and action payloads use named fields inside `value`.
For example, a template match has this payload shape:

```json
{
  "message": {"field": "value"},
  "template": {"field": "value"},
  "encoded-message": {"encoding": "base64", "value": "AA=="}
}
```

`encoded-message` is included only when an encoded message was supplied.

## Event types

The following table lists the events produced by
`te_profiles/python3/TestermanTCI.py`. `ts`, `event`, and `class` are omitted
from the field lists below because they are common to every event. `TLI level`
is the level used for log filtering; it is not always the same as `class`.

| Event | `class` | TLI level | Additional root fields | `value` |
| --- | --- | --- | --- | --- |
| `ats-started` | `event` | `core` | `id` | omitted |
| `ats-stopped` | `event` | `core` | `id`, `result` | message string; may be empty |
| `user` | `user` | `user` | optional `tc` | message string |
| `internal` | `internal` | `internal` | — | message string |
| `message-sent` | `event` | `event` | `from-tc`, `from-port`, `to-tc`, `to-port` | object with `message` and `address` |
| `testcase-created` | `event` | `core` | `id`, `role` | omitted |
| `testcase-started` | `event` | `core` | `id` | title string |
| `testcase-stopped` | `event` | `core` | `id`, `verdict` | description string; may be empty |
| `timer-started` | `event` | `event` | `id`, `tc`, `duration` | omitted |
| `timer-stopped` | `event` | `event` | `id`, `tc`, `running-time` | omitted |
| `timer-expiry` | `event` | `event` | `id`, `tc` | omitted |
| `tc-created` | `event` | `event` | `id` | omitted |
| `tc-started` | `event` | `event` | `id`, `behaviour` | omitted |
| `tc-stopped` | `event` | `event` | `id`, `verdict` | message string; may be empty |
| `tc-killed` | `event` | `event` | `id` | message string; may be empty |
| `verdict-updated` | `event` | `event` | `tc`, `verdict` | omitted |
| `template-match` | `event` | `match` | `tc`, `port` | object with `message`, `template`, and optional `encoded-message` |
| `template-mismatch` | `event` | `mismatch` | `tc`, `port`, optional `path` | object with `message`, `template`, and optional `encoded-message` |
| `timeout-branch` | `event` | `match` | `id` | omitted |
| `done-branch` | `event` | `match` | `id` | omitted |
| `killed-branch` | `event` | `match` | `id` | omitted |
| `system-sent` | `system` | `system` | `tsi-port` | object with `label`, `payload`, and `sut-address` |
| `system-received` | `system` | `system` | `tsi-port` | object with `label`, `payload`, and `sut-address` |
| `action-requested` | `action` | `action` | `timeout`, `tc` | object with `message` |
| `action-cleared` | `action` | `action` | `tc`, `reason` | omitted |

A typical execution starts with `ats-started` and ends with `ats-stopped`, but
consumers should handle missing or out-of-order events rather than assuming a
complete lifecycle.

## Log levels and filtering

Filtering uses the TLI level, not the `class` field:

- `core` and `action` events cannot be disabled.
- `internal` events are excluded by default.
- `enableDebugLogs()` enables all levels.
- `enableLogs()` excludes only `internal` events.
- `disableLogs()` excludes `internal`, `system`, `event`, `user`, `match`, and
  `mismatch`; `core` and `action` remain enabled.
- `enableLogLevel()` and `disableLogLevel()` change individual levels, except
  that `core` and `action` cannot be disabled.

## TE-LOG transport and persistence

The server ingestion endpoint is:

```text
/te/log/v1?job_id=<job-id>
```

It is a WebSocket/JSON binding. Each WebSocket text message contains one TE-LOG
event object with the same structure as one JSONL line. The server accepts only
registered jobs, validates that the message is a JSON object, appends the event
to the job's `execution.jsonl`, and then forwards it to event subscribers.

The forwarded `TESTERMAN-EVENTS` message is a separate envelope. It contains
`type`, `timestamp`, `job_id`, `agent_name`, and `data`; the TE-LOG event itself
is in `data`. Do not confuse that envelope's `timestamp` with the TE event's
`ts` field.

## Source references

- Event producers and JSON conversion: `../te_profiles/python3/TestermanTCI.py`
- JSONL ingestion: `../services/te_log_api.py`
- Server-owned log filename: `../services/job_logs.py`
- API and transport overview: `ARCHITECTURE.md`
