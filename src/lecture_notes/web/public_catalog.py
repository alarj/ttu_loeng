from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import quote

from lecture_notes.web.models import Lecture


LECTURE_SEQUENCE_RE = re.compile(
    r"^\s*(\d+(?:\.\d+)*)(?:\.\s+|\s+)(.+?)\s*$"
)


@dataclass(frozen=True)
class PublicLectureCatalogItem:
    public_id: str
    course_title: str | None
    title: str
    lecture_start_at: str | None
    duration_seconds: float | None
    transcript_uri: str
    download_url: str


def build_public_lecture_catalog(
    lectures: list[Lecture],
    base_url: str,
) -> list[PublicLectureCatalogItem]:
    public_base_url = base_url.rstrip("/")
    return [
        public_lecture_catalog_item(lecture, public_base_url)
        for lecture in sorted(lectures, key=_lecture_sort_key)
    ]


def public_lecture_catalog_item(
    lecture: Lecture,
    base_url: str,
) -> PublicLectureCatalogItem:
    if not lecture.public_id:
        raise ValueError("Public lecture is missing public_id")
    public_id = quote(str(lecture.public_id), safe="")
    sequence_label, title = _title_parts(lecture.lecture_title)
    display_title = f"Loeng {sequence_label} — {title}" if sequence_label else title
    return PublicLectureCatalogItem(
        public_id=str(lecture.public_id),
        course_title=lecture.course_title,
        title=display_title,
        lecture_start_at=_iso_datetime(lecture.lecture_start_at),
        duration_seconds=lecture.duration_seconds,
        transcript_uri=f"lecture://{public_id}/transcript",
        download_url=f"{base_url.rstrip('/')}/public/{public_id}/download",
    )


def _lecture_sort_key(lecture: Lecture) -> tuple[Any, ...]:
    sequence_label, title = _title_parts(lecture.lecture_title)
    course = (lecture.course_title or "").casefold()
    date = _iso_datetime(lecture.lecture_start_at) or "9999-12-31T23:59:59Z"
    if sequence_label:
        sequence = tuple(int(part) for part in sequence_label.split("."))
        return (course, 0, sequence, date, title.casefold(), lecture.lecture_processing_id)
    return (course, 1, (), date, title.casefold(), lecture.lecture_processing_id)


def _title_parts(value: str | None) -> tuple[str | None, str]:
    title = (value or "Nimetu loeng").strip() or "Nimetu loeng"
    match = LECTURE_SEQUENCE_RE.fullmatch(title)
    if match is None:
        return None, title
    return match.group(1), match.group(2)


def _iso_datetime(value: object | None) -> str | None:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None
