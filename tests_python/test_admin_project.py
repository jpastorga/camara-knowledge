import unittest
from unittest.mock import patch

from scripts.admin import disable_signup


class AdminProjectTests(unittest.TestCase):
    def test_uses_the_configured_project(self):
        values = {
            "NEXT_PUBLIC_SUPABASE_URL": "https://aaaaaaaaaaaaaaaaaaaa.supabase.co",
            "SUPABASE_ACCESS_TOKEN": "fixture-only",
        }
        with (
            patch("scripts.admin.required", side_effect=values.__getitem__),
            patch(
                "scripts.admin.request", return_value={"disable_signup": True}
            ) as send,
        ):
            disable_signup()
        self.assertEqual(
            send.call_args.args[0],
            "https://api.supabase.com/v1/projects/aaaaaaaaaaaaaaaaaaaa/config/auth",
        )

    def test_rejects_non_project_urls_without_sending_a_request(self):
        with (
            patch("scripts.admin.required", return_value="https://example.org"),
            patch("scripts.admin.request") as send,
        ):
            with self.assertRaises(ValueError):
                disable_signup()
        send.assert_not_called()
