from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from typing import Any

from mcp.server import MCPServer
from mcp.server.mcpserver import Image
from mcp.server.mcpserver.exceptions import ResourceNotFoundError, ToolError
from pydantic import BaseModel, Field

from lecture_notes.web.public_catalog import (
    build_public_lecture_catalog,
    public_lecture_catalog_item,
)
from lecture_notes.web.services import MARKDOWN_IMAGE_RE


class PublicLectureInfo(BaseModel):
    public_id: str
    course_title: str | None
    title: str = Field(
        description="Inimesele kuvatav ainus pealkiri. Kasuta seda muutmata ja ära nummerda ega teisenda seda ümber."
    )
    lecture_start_at: str | None
    duration_seconds: float | None
    transcript_uri: str
    download_url: str


class PublicLectureCatalog(BaseModel):
    lectures: list[PublicLectureInfo]


class PublicLectureTranscript(BaseModel):
    public_id: str
    markdown: str = Field(description="Slaididega ühendatud Markdown-transkript.")
    slide_filenames: list[str] = Field(
        description="Markdownis viidatud slaidipiltide failinimed nende esinemise järjekorras."
    )


def create_mcp_server(
    service_provider: Callable[[], Any],
    base_url: str,
) -> MCPServer[None]:
    server = MCPServer(
        name="ttu-loeng",
        title="TTU avalikud loengutranskriptid",
        description="Avalikult jagatud loengute transkriptide ja slaididega ZIP-pakettide kataloog.",
        version="1.0.0",
    )

    @server.tool(
        name="list_public_lectures",
        title="Loetle avalikud loengud",
        description=(
            "Tagastab kõik aktiivsed loengud, mille avalik jagamine on sisse lülitatud. "
            "Loengud on kursuse ja loomuliku loengunumbri järgi järjestatud. "
            "Kuva title täpselt muutmata; ära teisenda numbreid tähtedeks ega loo uut numeratsiooni."
        ),
    )
    def list_public_lectures() -> PublicLectureCatalog:
        return PublicLectureCatalog(
            lectures=[
                PublicLectureInfo(**asdict(item))
                for item in build_public_lecture_catalog(
                    service_provider().list_public_lectures(),
                    base_url,
                )
            ]
        )

    @server.tool(
        name="get_public_lecture",
        title="Loe avaliku loengu metaandmed",
        description="Tagastab avaliku loengu metaandmed, transkripti ressursi URI ja ZIP-allalaadimislingi.",
    )
    def get_public_lecture(public_id: str) -> PublicLectureInfo:
        try:
            lecture = service_provider().get_public_lecture(public_id)
        except KeyError as exc:
            raise ToolError("Avalikku loengut ei leitud.") from exc
        return PublicLectureInfo(**asdict(public_lecture_catalog_item(lecture, base_url)))

    @server.tool(
        name="get_lecture_transcript",
        title="Loe avaliku loengu transkript",
        description=(
            "Tagastab public_id järgi avaliku loengu Markdown-transkripti ja selles "
            "viidatud slaidipiltide failinimed. Pildi lugemiseks kasuta get_lecture_slide tööriista."
        ),
    )
    def get_lecture_transcript(public_id: str) -> PublicLectureTranscript:
        try:
            markdown = service_provider().public_transcript(public_id)
        except KeyError as exc:
            raise ToolError("Avaliku loengu transkripti ei leitud.") from exc
        return PublicLectureTranscript(
            public_id=public_id,
            markdown=markdown,
            slide_filenames=list(dict.fromkeys(MARKDOWN_IMAGE_RE.findall(markdown))),
        )

    @server.tool(
        name="get_lecture_slide",
        title="Loe avaliku loengu slaidipilt",
        description=(
            "Tagastab public_id ja get_lecture_transcript tööriista antud failinime järgi "
            "ühe slaidi tegeliku MCP pildisisuna."
        ),
    )
    def get_lecture_slide(public_id: str, filename: str) -> Image:
        try:
            path = service_provider().public_slide_image(public_id, filename)
        except KeyError as exc:
            raise ToolError("Avaliku loengu slaidipilti ei leitud.") from exc
        return Image(path=path)

    @server.resource(
        "lecture://{public_id}/transcript",
        name="public_lecture_transcript",
        title="Avaliku loengu transkript",
        description="Slaididega ühendatud Markdown-transkript. Lugemine kasutab veebirakenduse slaidiversiooni cache'i.",
        mime_type="text/markdown",
    )
    def public_lecture_transcript(public_id: str) -> str:
        try:
            return service_provider().public_transcript(public_id)
        except KeyError as exc:
            raise ResourceNotFoundError("Avaliku loengu transkripti ei leitud.") from exc

    return server
