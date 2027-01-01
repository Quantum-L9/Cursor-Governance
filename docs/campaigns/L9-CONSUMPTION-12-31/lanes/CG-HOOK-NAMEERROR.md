# Lane CG-HOOK-NAMEERROR: why the campaign memory hook said "name 'sys' is not defined"

Campaign: L9-CONSUMPTION-12-31. Assigned by the CTO, session_01X2K62LPs1QWoDYU3XjrXYi, on 2026-12-31.

Brief-SHA256: 09b7773d312eed3b49bbe25aacad66a302269d0c33309c459ca2c8da7ea28d77

## Objective

When the campaign memory hook fails, one can see where. Then the cause of the failure of 2026-12-31
is found and repaired.

## What was seen

One session, just resumed, about 22:38Z: `State UNAVAILABLE (NameError: name 'sys' is not defined)`.
State answered before and after. It was seen once.

## Cause

**The prompt hook imports on two threads, and Python's `importlib` is not safe to import for the
first time on two threads at once.** No L9 module misses an import.

1. `plan_memory_prefetch_wrap.py` starts a thread for the campaign part. Its own thread goes on with
   the planning part.
2. The hook's thread imports `session_state`, which starts the first import of `importlib`.
3. The other thread imports `dataclasses`, which reaches `importlib.machinery`. It finds `importlib`
   present but half initialised, and loads a second copy of `importlib._bootstrap`. That copy is never
   given `sys`. Python's own comment at the top of `importlib/__init__.py` warns of this copy.
4. `importlib.import_module` now uses the second copy. Every call fails. The first caller in the State
   read is pydantic's lazy import, so loading the State client fails with this `NameError`.

The hook catches only `ImportError` around that client, so the bare `NameError` reached the line.

**Why after a resume.** A refresh writes new source files, so Python has no compiled bytecode for them
and compiles `session_state` first. That delay brings the two threads to `importlib` together.

### Evidence

A scratch process made the same imports on the same two threads. It sent nothing and bound no key.

| Condition | Runs | This NameError |
|---|---|---|
| Bytecode present, nothing replaced | 1440 | 0 |
| No bytecode, nothing replaced | 2856 | 7 |
| Source files replaced while it ran (four passes) | 10640 | 14 |
| No bytecode, `importlib` imported before the threads | 3992 | 0 |

The traceback ended in `importlib/_bootstrap.py`, `_find_and_load`. A spy on the import system recorded
the second load from the campaign thread while the other one was inside `importlib/__init__.py`.

### Tried and ruled out

- A use of `sys` without an import: none in `ops/autonomy`, `ops/memory` and `ops/hooks`, none in the
  616 source files the State read loads, and none in any earlier revision of its seven main modules.
- A module read while it is being replaced: this gives other errors (`SyntaxError`, `FileNotFoundError`,
  `AttributeError`). The `NameError` needs no replacement.

## Change

- `plan_memory_prefetch_wrap.py` imports `importlib.util` at the top, before it starts a thread.
- `state_task.py` keeps the last failure in its receipt as `failure`: type, time, file, line and function
  of the innermost frame; `caller`, the last position in this repository when the error arose outside it;
  and `trace`, the last eight positions. It holds no error text, local value, source line or prompt. A file outside the repository keeps only
  its last two names.
- The line for the agent names the position for an unexpected error. For an outage or a refusal it is
  unchanged, and so is the output when State answers. It stays one line.

The hook stays fail-open.

## Not changed

A file replaced while a prompt reads it can still fail that one prompt. The line then says where, and the
next prompt asks again after two minutes.
