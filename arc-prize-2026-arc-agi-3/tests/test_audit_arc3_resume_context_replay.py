"""Tests for resume-context replay accounting."""

from __future__ import annotations

import unittest

from src.audit_arc3_resume_context_replay import (
    prune_messages,
    shorten_control_messages,
)


class ResumeContextReplayTests(unittest.TestCase):
    def test_prune_removes_only_tagged_control_messages(self) -> None:
        messages = [
            {"role": "system", "content": "system"},
            {
                "role": "user",
                "content": "resume",
                "_arc3_control": "resume",
            },
            {
                "role": "tool",
                "content": "durable tool result",
            },
        ]
        self.assertEqual(
            prune_messages(messages),
            [messages[0], messages[2]],
        )

    def test_short_resume_removes_duplicate_images(self) -> None:
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "long resume"},
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/png;base64,---"},
                    },
                ],
                "_arc3_control": "resume",
            }
        ]
        shortened = shorten_control_messages(messages)
        self.assertEqual(len(shortened[0]["content"]), 1)
        self.assertEqual(shortened[0]["content"][0]["type"], "text")
        self.assertNotIn("image_url", shortened[0]["content"][0])


if __name__ == "__main__":
    unittest.main()
