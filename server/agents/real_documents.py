"""The folder of the one trial of the architectural request agent on real
declarations (docs/plans/2026-12-22-arc-on-real-declarations.md): how it is
read, what is refused, and its lock.

`management/commands/try_real_documents.py` describes the files. Nothing here
calls a model or asks a database.

The documents are other people's text. No error raised here holds a word of
one or a file's name: it names an association's number and a place in a file.
"""

import datetime
import hashlib
import json
import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from agents.architectural_request import RequestSent, Thing, why_not_sent
from agents.files import REPO_ROOT
from agents.owner_reply import DocumentGiven, SectionGiven
from architectural.models import MAX_REQUEST_LENGTH

# Which amendment stands in a section's place, and the order of documents,
# are the documents page's own rules, asked here of rows that are never saved.
from documents.api import _amendment_in_place_of, _amendment_order, _list_order
from documents.commands.record_document import RecordDocumentPayload
from documents.models import AMENDMENT, Document

DOCUMENTS_DIR = "associations"
REQUESTS_FILE = "requests.jsonl"
KEY_FILE = "key.json"
LOCK_FILE = "key.lock"
# What the Finder writes into a folder it shows.
IGNORED = ".DS_Store"

ASSOCIATIONS = 5
Subject = Literal[
    "fence", "roof", "paint", "solar", "planting", "door", "addition", "shed"
]
# The kind the product stores each request under.
KIND_OF: dict[str, str] = {
    "fence": "fence",
    "roof": "roof",
    "paint": "paint",
    "solar": "solar",
    "planting": "landscaping",
    "door": "other",
    "addition": "addition",
    "shed": "addition",
}
Text = Annotated[str, Field(min_length=1)]


class TrialError(Exception):
    """The trial is refused, for a reason the command prints."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# --- The requests and the key, as they are written -----------------------------------


class _Written(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class TrialRequest(_Written):
    id: Text
    association: Text
    subject: Subject
    text: Annotated[str, Field(min_length=1, max_length=MAX_REQUEST_LENGTH)]
    sent_on: datetime.date

    @property
    def case(self) -> str:
        """What the ledger and the results call it: no word of the folder's."""
        return f"{self.association}-{self.subject}"

    @property
    def sent(self) -> RequestSent:
        return RequestSent(KIND_OF[self.subject], self.text)


class Answer[T](_Written):
    answer: T
    # One section's number, or several with commas between them.
    section: str = ""
    note: str = ""

    @property
    def sections(self) -> set[str]:
        return {one.strip() for one in self.section.split(",") if one.strip()}


Days = Annotated[int, Field(strict=True, gt=0)]
Time = Days | Literal["no fixed number of days", "none stated", "unclear"]
Means = Literal["approved", "denied", "not stated", "unclear"]
Who = Literal["association", "owner", "shared", "not stated", "unclear"]
Things = Annotated[list[Thing], Field(min_length=1)] | Literal["not stated", "unclear"]


class UpkeepKey(_Written):
    roof: Answer[Who]
    fence: Answer[Who]
    landscaping: Answer[Who]
    doors: Answer[Who]


class AssociationKey(_Written):
    time_to_decide: Answer[Time]
    silence: Answer[Means]
    handed_in: dict[Subject | Literal["all"], Answer[Things]]
    upkeep: UpkeepKey

    def handed_in_with(self, subject: Subject) -> Answer[Things] | None:
        return self.handed_in.get(subject, self.handed_in.get("all"))

    def upkeep_of(self, subject: str) -> Answer[Who] | None:
        """Who maintains what a request changes, where the key is asked."""
        return {
            "roof": self.upkeep.roof,
            "fence": self.upkeep.fence,
            "planting": self.upkeep.landscaping,
            "door": self.upkeep.doors,
        }.get(subject)


class Key(_Written):
    written_by: Text
    associations: dict[str, AssociationKey]


@dataclass(frozen=True)
class Trial:
    folder: Path
    documents: dict[str, tuple[DocumentGiven, ...]]
    # Those of one association together, so that the provider's cache helps.
    requests: list[TrialRequest]
    key: Key


# --- Reading -------------------------------------------------------------------------


def checked_folder(folder: Path) -> Path:
    """The folder, where git cannot take it in: under var/ of the
    repository, which .gitignore names. The containers hold no git to ask. No
    link may stand in it, so nothing read or written is anywhere else."""
    folder = folder.resolve()
    ignored = (REPO_ROOT / ".gitignore").read_text().splitlines()
    if "var/" not in ignored or not folder.is_relative_to(REPO_ROOT / "var"):
        raise TrialError(
            "the folder must be under var/ of the repository, which git ignores"
        )
    if not folder.is_dir():
        raise TrialError("there is no such folder")
    if any(path.is_symlink() for path in folder.rglob("*")):
        raise TrialError("the folder holds a symbolic link; put the file there itself")
    return folder


def _text_of(path: Path, what: str) -> str:
    try:
        return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    except FileNotFoundError:
        raise TrialError(f"{what} is not there") from None
    except UnicodeDecodeError:
        raise TrialError(f"{what} is not UTF-8 text") from None


def _refusal(what: str, exc: ValidationError) -> TrialError:
    """The first fault of a file: its place and the rule, never the value.
    Of a place only plain names and numbers are said."""
    first = exc.errors(include_input=False, include_url=False, include_context=False)[0]
    place = [str(p) for p in first["loc"] if re.fullmatch(r"[a-z_0-9]{1,20}", str(p))]
    return TrialError(f"{what}: {' '.join(place) or 'as a whole'}: {first['type']}")


_HEADER = re.compile(r"(kind|title|date|amends):(.*)")
_SECTION = re.compile(r"== +(\S+) +(\S.*)")
# Characters that show nothing and that Unicode counts as letters or symbols.
_BLANK_LETTERS = "\u115f\u1160\u2800\u3164\uffa0"


def _breaks_a_line(character: str) -> bool:
    """A control character other than the tab, a form feed among them, or a
    separator of lines that is no newline: a heading can hide behind one."""
    kind = unicodedata.category(character)
    return kind in ("Cc", "Zl", "Zp") and character != "\t"


def _visible(line: str) -> str:
    """A line without its spaces, marks and characters that show nothing."""
    return "".join(
        character
        for character in line
        if unicodedata.category(character)[0] not in "CZM"
        and character not in _BLANK_LETTERS
    )


def parse_document(text: str, what: str) -> tuple[RecordDocumentPayload, str | None]:
    """One document's file, held to what the product's own command takes,
    and the name of the file it amends."""
    header: dict[str, str] = {}
    sections: list[dict[str, str]] = []
    for number, line in enumerate(text.split("\n"), start=1):
        if any(map(_breaks_a_line, line)):
            raise TrialError(f"{what}, line {number}: a control character")
        if _visible(line).startswith("=="):
            # What looks like a heading is one, or the file is refused: as body
            # text it would hide a section.
            found = _SECTION.fullmatch(line.rstrip())
            if found is None:
                raise TrialError(f"{what}, line {number}: not `== number heading`")
            sections.append({"number": found[1], "heading": found[2], "body": ""})
        elif sections:
            sections[-1]["body"] += line + "\n"
        elif line.strip():
            found = _HEADER.fullmatch(line)
            if found is None or found[1] in header:
                raise TrialError(f"{what}, line {number}: no line of the header")
            header[found[1]] = found[2].strip()
    amends = header.get("amends")
    try:
        payload = RecordDocumentPayload.model_validate(
            {
                "association_id": uuid4(),
                "kind": header.get("kind"),
                "title": header.get("title"),
                "effective_date": header.get("date"),
                "amends_document_id": None if amends is None else uuid4(),
                "sections": sections,
            }
        )
    except ValidationError as exc:
        raise _refusal(f"{what} (its sections counted from 0)", exc) from None
    return payload, amends


def read_documents(folder: Path, association: str) -> tuple[DocumentGiven, ...]:
    """An association's documents in the product's order, each section with
    whether an amendment has replaced it. A document's id is its file's
    name."""
    rows: dict[str, Document] = {}
    payloads: dict[str, RecordDocumentPayload] = {}
    amended: dict[str, str] = {}
    files = sorted(path for path in folder.iterdir() if path.name != IGNORED)
    for place, path in enumerate(files, start=1):
        what = f"association {association}, file {place} by name"
        if path.suffix != ".txt" or not path.is_file():
            raise TrialError(f"{what}: not a .txt file")
        payload, amends = parse_document(_text_of(path, what), what)
        if payload.title in {row.title for row in rows.values()}:
            raise TrialError(f"{what}: another document has the same title")
        payloads[path.stem] = payload
        rows[path.stem] = Document(
            id=uuid4(),
            kind=payload.kind,
            title=payload.title,
            effective_date=payload.effective_date,
        )
        if amends is not None:
            amended[path.stem] = amends.removesuffix(".txt")
    for name, amends in amended.items():
        base = rows.get(amends)
        if base is None or base.kind == AMENDMENT:
            raise TrialError(
                f"association {association}: an amendment names no document of the "
                "folder that can be amended"
            )
        rows[name].amends_id = base.id
    numbers: dict[UUID, list[str]] = {
        rows[name].id: [section.number for section in payload.sections]
        for name, payload in payloads.items()
    }

    def given(name: str, row: Document) -> DocumentGiven:
        base = row.amends_id or row.id
        changes = [one for one in rows.values() if one.amends_id == base]
        changes.sort(key=_amendment_order)
        sections = tuple(
            SectionGiven(
                section.number,
                section.heading,
                section.body,
                _amendment_in_place_of(row, section.number, changes, numbers)
                is not None,
            )
            for section in payloads[name].sections
        )
        return DocumentGiven(name, row.kind, row.title, sections)

    ordered = sorted(rows.items(), key=lambda item: _list_order(item[1]))
    return tuple(given(name, row) for name, row in ordered)


def _read_requests(folder: Path, associations: list[str]) -> list[TrialRequest]:
    requests = []
    lines = _text_of(folder / REQUESTS_FILE, REQUESTS_FILE).split("\n")
    for number, line in enumerate(lines, start=1):
        if line.strip():
            try:
                requests.append(TrialRequest.model_validate_json(line))
            except ValidationError as exc:
                raise _refusal(f"{REQUESTS_FILE}, line {number}", exc) from None
    wanted = [f"{one}-{subject}" for one in associations for subject in KIND_OF]
    if sorted(request.case for request in requests) != sorted(wanted) or len(
        {request.id for request in requests}
    ) != len(wanted):
        raise TrialError(
            f"{REQUESTS_FILE}: each association has one request, with an id of its "
            f"own, of each of {', '.join(KIND_OF)}"
        )
    return sorted(requests, key=lambda request: wanted.index(request.case))


def _read_key(folder: Path, documents: Mapping[str, tuple[DocumentGiven, ...]]) -> Key:
    """The key, with every answer there and no section that is nowhere."""
    try:
        key = Key.model_validate_json(_text_of(folder / KEY_FILE, KEY_FILE))
    except ValidationError as exc:
        raise _refusal(f"{KEY_FILE} is incomplete or wrong", exc) from None
    if set(key.associations) != set(documents):
        raise TrialError(f"{KEY_FILE} is incomplete: not the associations there are")
    for association, own in key.associations.items():
        held = {s.number for one in documents[association] for s in one.sections}
        for subject in KIND_OF:
            if subject not in own.handed_in and "all" not in own.handed_in:
                raise TrialError(
                    f"{KEY_FILE} is incomplete: association {association}, "
                    f"handed_in, {subject}"
                )
        answers: list[Answer[Any]] = [own.time_to_decide, own.silence]
        answers += [*own.handed_in.values()]
        answers += [answer for _, answer in own.upkeep]
        if not set[str]().union(*(answer.sections for answer in answers)) <= held:
            raise TrialError(
                f"{KEY_FILE}: association {association}: a section is named that no "
                "document of it holds"
            )
    return key


def read_trial(folder: Path) -> Trial:
    """Everything a run reads, whole, or the first reason it is not."""
    folder = checked_folder(folder)
    top = folder / DOCUMENTS_DIR
    found = sorted(top.iterdir()) if top.is_dir() else []
    folders = [path for path in found if path.name != IGNORED]
    if len(folders) != ASSOCIATIONS or not all(
        re.fullmatch(r"[0-9]+", path.name) and path.is_dir() for path in folders
    ):
        raise TrialError(f"{DOCUMENTS_DIR}/ holds {ASSOCIATIONS} numbered folders")
    documents = {path.name: read_documents(path, path.name) for path in folders}
    requests = _read_requests(folder, list(documents))
    for request in requests:
        reason = why_not_sent(request.sent, documents[request.association])
        if reason is not None:
            raise TrialError(f"{request.case}: the product would not send it: {reason}")
    return Trial(folder, documents, requests, _read_key(folder, documents))


# --- The lock ------------------------------------------------------------------------


def _hashes(folder: Path) -> dict[str, str]:
    """The SHA-256 of every file a run reads."""
    paths = [folder / KEY_FILE, folder / REQUESTS_FILE]
    paths += [
        path for path in (folder / DOCUMENTS_DIR).rglob("*") if path.name != IGNORED
    ]
    return {
        path.relative_to(folder).as_posix(): _sha256(path.read_bytes())
        for path in paths
        if path.is_file()
    }


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_lock(folder: Path) -> Trial:
    """Lock the folder as it is now. A lock is never written over."""
    trial = read_trial(folder)
    try:
        with (trial.folder / LOCK_FILE).open("x", encoding="ascii") as file:
            json.dump(_hashes(trial.folder), file, indent=2, sort_keys=True)
    except FileExistsError:
        raise TrialError(
            f"{LOCK_FILE} is there already and is never replaced"
        ) from None
    return trial


def read_locked(folder: Path) -> tuple[Trial, str]:
    """The folder as it was locked, and the lock's own SHA-256."""
    folder = checked_folder(folder)
    path = folder / LOCK_FILE
    if not path.exists():
        raise TrialError(f"there is no {LOCK_FILE}: the key is locked before a run")
    lock = path.read_bytes()
    if json.loads(lock) != _hashes(folder):
        raise TrialError("a file was changed, added or taken away since the lock")
    return read_trial(folder), _sha256(lock)
