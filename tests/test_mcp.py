from __future__ import annotations

import unittest
from base64 import b64decode
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from mcp.server.mcpserver.exceptions import ToolError

from lecture_notes.web.mcp_server import create_mcp_server
from lecture_notes.web.models import Lecture


class FakeLectureService:
    def __init__(self) -> None:
        self.lecture = Lecture(
            lecture_processing_id=12,
            public_id="public-lecture-id",
            submission_id=3,
            echo_canonical_section_id="course-section-id",
            course_title="Testkursus",
            lecture_title="Testloeng",
            echo_lesson_id="lesson-id",
            lecture_start_at=datetime(2026, 9, 4, 14, 45),
            duration_seconds=3600,
            recording_status="available",
            created=datetime(2026, 11, 4, 12, 0),
            default_slides_operation_id=2,
            operations=[],
        )
        self.transcript_calls: list[str] = []
        self.slide_calls: list[tuple[str, str]] = []
        self.temporary_directory = TemporaryDirectory()
        self.slide_path = Path(self.temporary_directory.name) / "slide_001.png"
        self.slide_path.write_bytes(b"public-slide")

    def close(self):
        self.temporary_directory.cleanup()

    def list_public_lectures(self):
        return [self.lecture]

    def get_public_lecture(self, public_id):
        if public_id != self.lecture.public_id:
            raise KeyError(public_id)
        return self.lecture

    def public_transcript(self, public_id):
        self.transcript_calls.append(public_id)
        if public_id != self.lecture.public_id:
            raise KeyError(public_id)
        return "# Testloeng\n\n![Slaid](images/slide_001.png)\n\nTranskript.\n"

    def public_slide_image(self, public_id, filename):
        self.slide_calls.append((public_id, filename))
        if public_id != self.lecture.public_id or filename != "slide_001.png":
            raise KeyError((public_id, filename))
        return self.slide_path


class McpServerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.service = FakeLectureService()
        self.server = create_mcp_server(
            lambda: self.service,
            "https://ttu-loeng.fun-o.eu",
        )

    def tearDown(self):
        self.service.close()

    async def test_server_advertises_read_only_catalog_tools_and_transcript_template(self):
        tools = await self.server.list_tools()
        templates = await self.server.list_resource_templates()

        self.assertEqual(
            [tool.name for tool in tools],
            [
                "list_public_lectures",
                "get_public_lecture",
                "get_lecture_transcript",
                "get_lecture_slide",
            ],
        )
        self.assertEqual(len(templates), 1)
        self.assertEqual(
            templates[0].uri_template,
            "lecture://{public_id}/transcript",
        )
        self.assertEqual(templates[0].mime_type, "text/markdown")

    async def test_public_catalog_returns_metadata_resource_and_download_link(self):
        result = await self.server.call_tool("list_public_lectures", {})

        self.assertFalse(result.is_error)
        self.assertEqual(
            result.structured_content,
            {
                "lectures": [
                    {
                        "public_id": "public-lecture-id",
                        "course_title": "Testkursus",
                        "title": "Testloeng",
                        "lecture_start_at": "2026-09-04T14:45:00Z",
                        "duration_seconds": 3600.0,
                        "transcript_uri": "lecture://public-lecture-id/transcript",
                        "download_url": "https://ttu-loeng.fun-o.eu/public/public-lecture-id/download",
                    }
                ]
            },
        )

    async def test_numbered_lectures_use_natural_order_and_unambiguous_display_titles(self):
        self.service.list_public_lectures = lambda: [
            replace(
                self.service.lecture,
                public_id="lecture-2",
                lecture_title="2. Risk Management",
                lecture_start_at=datetime(2026, 8, 31, 9, 0),
            ),
            replace(
                self.service.lecture,
                public_id="lecture-4-1",
                lecture_title="4.1. Objectives and Key Result",
                lecture_start_at=datetime(2026, 9, 12, 6, 0),
            ),
            replace(
                self.service.lecture,
                public_id="lecture-1",
                lecture_title="1. IT valitsemine ja juhtimine",
                lecture_start_at=datetime(2026, 9, 3, 15, 15),
            ),
            replace(
                self.service.lecture,
                public_id="guest",
                lecture_title="Avalik loeng AI Governance and Audit",
                lecture_start_at=datetime(2026, 9, 10, 15, 15),
            ),
            replace(
                self.service.lecture,
                public_id="lecture-4",
                lecture_title="4. Strategic Planning",
                lecture_start_at=datetime(2026, 8, 31, 9, 0),
            ),
        ]

        result = await self.server.call_tool("list_public_lectures", {})
        lectures = result.structured_content["lectures"]

        self.assertEqual(
            [lecture["title"] for lecture in lectures],
            [
                "Loeng 1 — IT valitsemine ja juhtimine",
                "Loeng 2 — Risk Management",
                "Loeng 4 — Strategic Planning",
                "Loeng 4.1 — Objectives and Key Result",
                "Avalik loeng AI Governance and Audit",
            ],
        )
        self.assertNotIn("lecture_title", lectures[3])
        self.assertNotIn("sequence_label", lectures[3])

    async def test_public_transcript_resource_uses_service_read_path(self):
        contents = await self.server.read_resource(
            "lecture://public-lecture-id/transcript"
        )

        content = list(contents)[0]
        self.assertEqual(
            content.content,
            "# Testloeng\n\n![Slaid](images/slide_001.png)\n\nTranskript.\n",
        )
        self.assertEqual(content.mime_type, "text/markdown")
        self.assertEqual(self.service.transcript_calls, ["public-lecture-id"])

    async def test_transcript_tool_returns_markdown_and_slide_filenames(self):
        result = await self.server.call_tool(
            "get_lecture_transcript",
            {"public_id": "public-lecture-id"},
        )

        self.assertFalse(result.is_error)
        self.assertEqual(
            result.structured_content,
            {
                "public_id": "public-lecture-id",
                "markdown": "# Testloeng\n\n![Slaid](images/slide_001.png)\n\nTranskript.\n",
                "slide_filenames": ["slide_001.png"],
            },
        )
        self.assertEqual(self.service.transcript_calls, ["public-lecture-id"])

    async def test_slide_tool_returns_actual_image_content(self):
        result = await self.server.call_tool(
            "get_lecture_slide",
            {"public_id": "public-lecture-id", "filename": "slide_001.png"},
        )

        self.assertFalse(result.is_error)
        self.assertEqual(result.content[0].mime_type, "image/png")
        self.assertEqual(b64decode(result.content[0].data), b"public-slide")
        self.assertEqual(
            self.service.slide_calls,
            [("public-lecture-id", "slide_001.png")],
        )

    async def test_unknown_public_lecture_is_a_tool_error(self):
        with self.assertRaisesRegex(ToolError, "Avalikku loengut ei leitud"):
            await self.server.call_tool(
                "get_public_lecture",
                {"public_id": "missing"},
            )

        with self.assertRaisesRegex(
            ToolError,
            "Avaliku loengu transkripti ei leitud",
        ):
            await self.server.call_tool(
                "get_lecture_transcript",
                {"public_id": "missing"},
            )

        with self.assertRaisesRegex(
            ToolError,
            "Avaliku loengu slaidipilti ei leitud",
        ):
            await self.server.call_tool(
                "get_lecture_slide",
                {"public_id": "public-lecture-id", "filename": "missing.png"},
            )
