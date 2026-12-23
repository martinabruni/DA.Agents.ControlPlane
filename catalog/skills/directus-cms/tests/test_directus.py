import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "directus.py"
SPEC = importlib.util.spec_from_file_location("directus_helper", SCRIPT)
cms = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cms)


class HelperTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.entries = {"dev": {"url": "https://cms.example.test", "token": "fixture-only-dev-token"}}
        self.save_config()

    def save_config(self):
        (self.root / cms.CONFIG_NAME).write_text(
            json.dumps({"environments": self.entries}), encoding="utf-8"
        )

    def client(self):
        return cms.Client(self.root, "dev")

    def test_inventory_exposes_only_environment_names(self):
        self.entries["prod"] = {"url": "", "token": ""}
        self.save_config()
        result = cms.inventory(self.root)
        self.assertEqual(result, {"available": ["dev"], "incomplete": ["prod"]})
        self.assertNotIn("fixture-only", json.dumps(result))
        self.assertNotIn("example.test", json.dumps(result))

    def test_single_environment_is_selected(self):
        self.assertEqual(cms.Client(self.root).environment, "dev")

    def test_project_root_is_resolved_when_client_is_created(self):
        with patch.object(cms.Path, "cwd", return_value=self.root):
            self.assertEqual(cms.Client().environment, "dev")

    def test_linked_skill_uses_the_active_git_project(self):
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        nested = self.root / "src"
        nested.mkdir()
        skills = self.root / ".agents" / "skills"
        skills.mkdir(parents=True)
        link = skills / "directus-cms"
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(SCRIPT.parents[1]), str(link))
            self.addCleanup(link.rmdir)
        else:
            link.symlink_to(SCRIPT.parents[1], target_is_directory=True)
            self.addCleanup(link.unlink)

        linked_script = link / "scripts" / "directus.py"
        self.assertEqual(linked_script.resolve(), SCRIPT)

        def cli(cwd, *arguments):
            result = subprocess.run(
                [sys.executable, "-B", str(linked_script), *arguments], cwd=cwd,
                text=True, capture_output=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        expected = {"available": ["dev"], "incomplete": []}
        self.assertEqual(cli(self.root, "environments"), expected)
        self.assertEqual(cli(nested, "environments"), expected)
        self.assertEqual(cli(SCRIPT.parent, "--root", str(self.root), "environments"), expected)

        (self.root / cms.CONFIG_NAME).unlink()
        self.assertEqual(cli(nested, "init")["created"], cms.CONFIG_NAME)
        self.assertTrue((self.root / cms.CONFIG_NAME).is_file())
        self.assertFalse((nested / cms.CONFIG_NAME).exists())

    def test_multiple_environments_require_selection(self):
        self.entries["prod"] = {"url": "https://prod.example.test", "token": "fixture-only-prod-token"}
        self.save_config()
        with self.assertRaisesRegex(cms.DirectusError, "Select"):
            cms.Client(self.root)
        self.assertEqual(cms.Client(self.root, "prod").environment, "prod")

    def test_unavailable_requested_environment_never_falls_back(self):
        with self.assertRaisesRegex(cms.DirectusError, "unavailable"):
            cms.Client(self.root, "prod")

    def test_missing_config_and_invalid_json_fail_without_contents(self):
        path = self.root / cms.CONFIG_NAME
        path.unlink()
        with self.assertRaisesRegex(cms.DirectusError, "missing"):
            cms.inventory(self.root)
        path.write_text('{"token": "fixture-secret"', encoding="utf-8")
        with self.assertRaisesRegex(cms.DirectusError, "valid JSON"):
            cms.inventory(self.root)

    def test_incomplete_or_placeholder_credentials_are_not_available(self):
        for token in ("", " ", "YOUR_TOKEN", "REPLACE_ME", "<token>"):
            self.entries["dev"]["token"] = token
            self.save_config()
            self.assertEqual(cms.inventory(self.root)["available"], [])

    def test_insecure_or_credential_bearing_urls_are_rejected(self):
        for url in (
            "http://cms.example.test", "https://user:pass@example.test",
            "https://example.test?access_token=fixture", "https://example.test/#fragment",
            "file:///tmp/cms", "https://example.test:invalid", "https://example.test\\other",
        ):
            with self.subTest(url=url):
                self.assertFalse(cms.valid_url(url))
        self.assertTrue(cms.valid_url("http://127.0.0.1:8055"))
        self.assertTrue(cms.valid_url("https://example.test/directus"))

    def test_write_gate_prevents_all_network_calls(self):
        client = self.client()
        with patch.object(client._opener, "open") as send:
            for method in ("POST", "PATCH", "PUT", "DELETE"):
                with self.assertRaisesRegex(cms.DirectusError, "Write blocked"):
                    client.request("/items/pages/1", method=method, body={"title": "new"})
            send.assert_not_called()

    def test_confirmed_patch_uses_internal_auth_and_json_body(self):
        client = self.client()
        response = io.BytesIO(b'{"data":{"id":1,"title":"new"}}')
        with patch.object(client._opener, "open", return_value=response) as send:
            result = client.request(
                "/items/pages/1", method="PATCH", body={"title": "new"}, confirm_write=True
            )
        request = send.call_args.args[0]
        self.assertEqual(request.get_method(), "PATCH")
        self.assertEqual(request.get_header("Authorization"), "Bearer fixture-only-dev-token")
        self.assertEqual(json.loads(request.data), {"title": "new"})
        self.assertEqual(result["data"]["title"], "new")

    def test_unsafe_paths_and_auth_queries_are_rejected_before_network(self):
        client = self.client()
        with patch.object(client._opener, "open") as send:
            for path in (
                "https://other.test/items", "//other.test/items", "/../users",
                "/%2e%2e/users", "/items\\pages", "/files?access_token=bad", "/files#other",
            ):
                with self.subTest(path=path), self.assertRaises(cms.DirectusError):
                    client.request(path)
            with self.assertRaises(cms.DirectusError):
                client.request("/files", {"access_token": "fixture"})
            send.assert_not_called()

    def test_errors_never_echo_response_or_connection_secrets(self):
        client = self.client()
        for error in (
            HTTPError("https://private.test", 403, "fixture-secret", {}, io.BytesIO(b"fixture-secret")),
            URLError("fixture-secret"),
        ):
            with patch.object(client._opener, "open", side_effect=error):
                with self.assertRaises(cms.DirectusError) as raised:
                    client.request("/files")
            self.assertNotIn("fixture-secret", str(raised.exception))
            self.assertNotIn("private.test", str(raised.exception))

    def test_response_redacts_secrets_from_all_environments(self):
        self.entries["prod"] = {"url": "https://prod.example.test", "token": "fixture-only-prod-token"}
        self.save_config()
        client = self.client()
        body = {
            "data": {
                "token": "unrelated-server-token",
                "nested": [{"password": "password"}],
                "text": "fixture-only-dev-token and fixture-only-prod-token https://prod.example.test",
            }
        }
        with patch.object(client._opener, "open", return_value=io.BytesIO(json.dumps(body).encode())):
            output = json.dumps(client.request("/items/pages"))
        for secret in ("unrelated-server-token", "fixture-only-dev-token", "fixture-only-prod-token",
                       "https://prod.example.test"):
            self.assertNotIn(secret, output)
        self.assertIn("[REDACTED]", output)

    def test_pagination_handles_server_cap_and_continues_until_empty(self):
        client = self.client()
        with patch.object(client, "request", side_effect=[
            {"data": [{"id": 1}, {"id": 2}]}, {"data": [{"id": 3}]}, {"data": []},
        ]) as request:
            result = client.paginate("/files")
        self.assertEqual(result["count"], 3)
        self.assertEqual([call.args[1]["offset"] for call in request.call_args_list], [0, 2, 3])
        self.assertTrue(all(call.args[0] == "/files" for call in request.call_args_list))

    def test_pagination_rejects_singletons_repeats_and_conflicting_query(self):
        client = self.client()
        for responses in ([{"data": {"id": 1}}], [{"data": [{"id": 1}]}] * 2):
            with patch.object(client, "request", side_effect=responses):
                with self.assertRaises(cms.DirectusError):
                    client.paginate("/files")
        for query in ({"limit": -1}, {"offset": 1}, {"page": 2}, ["invalid"]):
            with self.assertRaises(cms.DirectusError):
                client.paginate("/files", query)

    def test_output_is_environment_scoped_and_does_not_overwrite(self):
        for relative in ("..\\escape.json", str(self.root / "absolute.json")):
            with self.assertRaises(cms.DirectusError):
                cms.output_path(self.root, "dev", relative)
        path = cms.output_path(self.root, "dev", "export\\files.json")
        self.assertEqual(path, self.root / ".artifacts" / "directus" / "dev" / "export" / "files.json")
        path.write_text("existing", encoding="utf-8")
        with self.assertRaises(cms.DirectusError):
            cms.output_path(self.root, "dev", "export\\files.json")
        self.assertEqual(path.read_text(), "existing")

    def test_asset_download_and_failed_download_cleanup(self):
        client = self.client()
        path = self.root / "asset.bin"
        with patch.object(client._opener, "open", return_value=io.BytesIO(b"binary-asset")):
            client.download("asset-id", path)
        self.assertEqual(path.read_bytes(), b"binary-asset")
        path.unlink()
        with patch.object(client._opener, "open", return_value=io.BytesIO(b"partial")):
            with patch.object(cms.shutil, "copyfileobj", side_effect=OSError("fixture-secret")):
                with self.assertRaises(cms.DirectusError):
                    client.download("asset-id", path)
        self.assertFalse(path.exists())

    def test_asset_permission_error_preserves_http_status(self):
        client = self.client()
        error = HTTPError("https://private.test", 403, "denied", {}, io.BytesIO(b"private"))
        with patch.object(client._opener, "open", side_effect=error):
            with self.assertRaisesRegex(cms.DirectusError, "HTTP 403"):
                client.download("asset-id", self.root / "asset.bin")

    def test_upload_is_confirmed_streamed_and_preserves_explicit_id(self):
        client = self.client()
        asset = self.root / "asset.bin"
        asset.write_bytes(b"binary-content")
        requests = []

        def send(request, **kwargs):
            data = request.data.read()
            requests.append((request, data))
            self.assertEqual(int(request.get_header("Content-length")), len(data))
            return io.BytesIO(b'{"data":{"id":"asset-id"}}')

        with patch.object(client._opener, "open", side_effect=send):
            client.upload_file("asset-id", asset, mime_type="image/png", confirm_write=True)
            client.upload_file("asset-id", asset, existing=True, confirm_write=True)
        first, payload = requests[0]
        self.assertEqual(first.get_method(), "POST")
        self.assertTrue(first.full_url.endswith("/files"))
        self.assertLess(payload.index(b'name="id"'), payload.index(b'name="file"'))
        self.assertIn(b"asset-id", payload)
        self.assertIn(b"binary-content", payload)
        self.assertIn(b"Content-Type: image/png", payload)
        self.assertNotIn(b"fixture-only-dev-token", payload)
        second, _ = requests[1]
        self.assertEqual(second.get_method(), "PATCH")
        self.assertTrue(second.full_url.endswith("/files/asset-id"))

    def test_upload_blocks_unconfirmed_invalid_mime_or_changed_id(self):
        client = self.client()
        asset = self.root / "asset.bin"
        asset.write_bytes(b"content")
        with patch.object(client._opener, "open") as send:
            with self.assertRaisesRegex(cms.DirectusError, "Upload blocked"):
                client.upload_file("asset-id", asset)
            with self.assertRaisesRegex(cms.DirectusError, "MIME"):
                client.upload_file("asset-id", asset, mime_type="image/png\r\nother", confirm_write=True)
            send.assert_not_called()
        with patch.object(client._opener, "open", return_value=io.BytesIO(b'{"data":{"id":"new-id"}}')):
            with self.assertRaisesRegex(cms.DirectusError, "preserve"):
                client.upload_file("asset-id", asset, confirm_write=True)

    def test_check_omits_user_data_and_validates_identity(self):
        args = cms.parser().parse_args(["--root", str(self.root), "check", "--environment", "dev"])
        with patch.object(cms.Client, "request", return_value={"data": {"id": "private-user-id"}}):
            self.assertEqual(cms.run(args), {"environment": "dev", "authenticated": True})
        with patch.object(cms.Client, "request", return_value={"data": None}):
            with self.assertRaises(cms.DirectusError):
                cms.run(args)

    def test_init_never_overwrites_existing_configuration(self):
        args = cms.parser().parse_args(["--root", str(self.root), "init"])
        with self.assertRaises(FileExistsError):
            cms.run(args)
        (self.root / cms.CONFIG_NAME).unlink()
        cms.run(args)
        self.assertEqual(cms.inventory(self.root)["available"], [])

    def test_cli_error_exit_is_nonzero_and_safe(self):
        (self.root / cms.CONFIG_NAME).write_text("fixture-secret", encoding="utf-8")
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["directus.py", "--root", str(self.root), "environments"]):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                self.assertEqual(cms.main(), 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertNotIn("fixture-secret", stderr.getvalue())
        self.assertIn("error", json.loads(stderr.getvalue()))

    def test_cli_transport_blocks_redirect_and_downloads_files(self):
        requests = []

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                requests.append((self.path, self.headers.get("Authorization")))
                if self.path == "/redirect":
                    self.send_response(302)
                    self.send_header("Location", "/trap")
                    self.end_headers()
                    return
                self.send_response(200)
                self.end_headers()
                if self.path.startswith("/assets/"):
                    self.wfile.write(b"binary-asset")
                else:
                    self.wfile.write(b'{"data":[{"id":1}]}')

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.entries["dev"]["url"] = f"http://127.0.0.1:{server.server_port}"
        self.save_config()

        def cli(*arguments):
            return subprocess.run(
                [sys.executable, "-B", str(SCRIPT), "--root", str(self.root), *arguments],
                text=True, capture_output=True, check=False,
            )

        result = cli("request", "--path", "/files", "--output", "files.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads((self.root / ".artifacts" / "directus" / "dev" / "files.json").read_text()),
            {"data": [{"id": 1}]},
        )
        result = cli("request", "--path", "/redirect")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("HTTP 302", result.stderr)
        result = cli("download", "--id", "asset-id", "--output", "asset.bin")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / ".artifacts" / "directus" / "dev" / "asset.bin").read_bytes(), b"binary-asset")
        self.assertNotIn("/trap", [path for path, _ in requests])
        self.assertTrue(all(auth == "Bearer fixture-only-dev-token" for _, auth in requests))
        self.assertNotIn("fixture-only-dev-token", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
