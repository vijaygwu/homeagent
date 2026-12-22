# 0089: a NUL character in a command is refused and audited

Date: 2026-12-22
Decided by: the founder, who approved the change to `server/actions/` on 2026-12-22; built by the founder's session.

## What was wrong

PostgreSQL holds the character `U+0000` in no text and no `jsonb`. A command whose payload held one raised when its audit entry was written, over HTTP as a 500, and left no entry, also where the payload's own check had refused it (`0025`, item 12).

## Decision

1. `execute()` refuses a payload with a NUL in any text or name, for every command, after the payload's own check and before anything is looked up: `rejected_invalid`, `validation_error`, and a detail that names the field, as `payload.name: nul_character`. Over HTTP it is a 422. An instance of the payload's class, which is otherwise taken as valid, is asked too.
2. The refused call leaves one audit entry. In its payload and its detail each NUL is written as `␀`, so that a reader sees where it stood. Only a refused call's entry is written so: no payload that is carried out or proposed holds the character.
3. An idempotency key with a NUL is refused as one of the wrong length is: `ValueError` in process, and over HTTP a 422 whose entry holds no key.
4. The exported schema does not change, and neither does the hash of any call that was stored before.

## Not done

A text with half of a surrogate pair, which is no whole character, still raises and records nothing, by reading the code and not by a test. No reader is known to have met it.
