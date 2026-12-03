"""The seven files of the first piece that the agent stands on are what
they were (docs/specs/m4-2-2-owner-reply-agent.md, "Files this piece
changes": "Nothing of `finalize_owner_reply`, `set_owner_email_aside`,
`receive_owner_email`, `rules.py`, `letter.py`, `sender.py` or `sheet.py`
changes, and a test holds each of the seven files to its digest as the
first piece left it").

The agent proposes and no more: the command a person finalizes a reply by,
its ten refusals, the letter, who sent an email and the figures of a home
are the first piece's, and the piece that adds the agent changes none of
them. The files are read as bytes. No test here asks the database.
"""

import hashlib
from pathlib import Path

import correspondence

APP = Path(correspondence.__file__).parent

# The SHA-256 of each file as `main` held it at `0f4a31e`, where the first
# piece was merged and this piece's branch was cut.
AS_THE_FIRST_PIECE_LEFT_THEM = {
    "commands/finalize_owner_reply.py": (
        "5f816b38af74330a25a664e8e28cd7a19587f1e6541677e4a1321b52785658f5"
    ),
    "commands/set_owner_email_aside.py": (
        "8854765518a93f959cdd8385ab84d8a5f70d1c8efc2e99e53a5126458b146646"
    ),
    "commands/receive_owner_email.py": (
        "8fb292d00a9670b8ee3edc826b5c6d7e6df0c4e55985944b3d567d7dd57621ed"
    ),
    "rules.py": "819835c581043a20324dd9bffc22ee95252f4b342b7f1464ca811643a3873756",
    "letter.py": "0fa25248fb27c8ef9dd1da44822c4c14200bb4eeb296b8b56329633b7fe3e241",
    "sender.py": "b3c00db9b43947c56c8f69f590105e11cecd79b2120bab55b0c36158b55be707",
    "sheet.py": "c6428ab637e8e4f5419d71bde10eddd8a69b71733b59f5e174828b5fb4d63a25",
}


def test_the_seven_files_of_the_first_piece_are_what_they_were() -> None:
    """protects=what must hold whatever else: the agent proposes and no
    more, and nothing of `finalize_owner_reply`, its ten refusals, the
    letter, the setting aside, the taking in of an email, who sent an
    email or the figures of a home's account is changed by the piece that
    adds the agent;
    fails_when=one byte of one of the seven files differs from what the
    first piece left, as when a refusal is taken out of `reply_draft`,
    `agent_may_execute` is set true, a line is added to the letter or a
    figure to the sheet; or one of the seven is gone;
    no_claim=the files by their bytes and by nothing they do: what the
    command refuses is the first piece's own tests'. A later spec that
    changes one of the seven brings its digest to the change and says so.
    """
    found = {
        name: hashlib.sha256((APP / name).read_bytes()).hexdigest()
        for name in AS_THE_FIRST_PIECE_LEFT_THEM
    }
    assert found == AS_THE_FIRST_PIECE_LEFT_THEM
    assert len(found) == 7
