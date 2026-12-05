import os
import unittest
from unittest.mock import patch
from scripts.camara.common import Supabase


class SupabaseHeadersTests(unittest.TestCase):
    def test_new_secret_is_only_sent_as_apikey(self):
        with patch.dict(
            os.environ,
            {
                "NEXT_PUBLIC_SUPABASE_URL": "https://example.supabase.co",
                "SUPABASE_SECRET_KEY": "sb_secret_fixture",
            },
        ):
            db = Supabase()
            with patch("scripts.camara.common.request", return_value=[]) as send:
                db.call("ck_snapshots")
                self.assertEqual(
                    send.call_args.kwargs["headers"], {"apikey": "sb_secret_fixture"}
                )
                db.auth("admin/users", method="GET")
                self.assertEqual(
                    send.call_args.kwargs["headers"], {"apikey": "sb_secret_fixture"}
                )

    def test_legacy_service_key_keeps_bearer_header(self):
        with patch.dict(
            os.environ,
            {
                "NEXT_PUBLIC_SUPABASE_URL": "https://example.supabase.co",
                "SUPABASE_SECRET_KEY": "legacy-jwt-fixture",
            },
        ):
            headers = Supabase().auth_headers()
            self.assertEqual(headers["Authorization"], "Bearer legacy-jwt-fixture")
