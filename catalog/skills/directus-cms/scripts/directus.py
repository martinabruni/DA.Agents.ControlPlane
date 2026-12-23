"""Directus transport: credentials stay inside this process, not CLI arguments."""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import unquote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


CONFIG_NAME = "directus.environments.local.json"
NAME = re.compile(r"[a-z][a-z0-9-]{0,39}\Z")
SECRET_KEYS = {"token", "access_token", "refresh_token", "password", "secret", "authorization"}


class DirectusError(Exception):
    """A safe-to-display error; never include server bodies or credentials."""


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def project_root(root=None):
    if root is not None:
        return Path(root).expanduser().resolve()

    cwd = Path.cwd()
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"], cwd=cwd,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, encoding="utf-8",
            check=False,
        )
    except OSError:
        return cwd
    if result.returncode == 0:
        return Path(result.stdout.strip()).resolve()
    return cwd


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, ValueError):
        raise DirectusError("Cannot read valid JSON from the specified local file.") from None


def valid_url(value):
    if not isinstance(value, str) or any(c.isspace() for c in value):
        return False
    try:
        parsed = urlsplit(value)
        parsed.port
        return bool(
            parsed.hostname
            and not parsed.username
            and not parsed.password
            and not parsed.query
            and not parsed.fragment
            and "\\" not in value
            and (
                parsed.scheme == "https"
                or (parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"})
            )
        )
    except ValueError:
        return False


def valid_token(value):
    return (
        isinstance(value, str)
        and bool(value.strip())
        and not any(c.isspace() for c in value)
        and not value.upper().startswith(("YOUR_", "REPLACE_", "INSERT_", "<"))
    )


def configuration(root):
    path = root / CONFIG_NAME
    if not path.exists():
        raise DirectusError("Configuration missing. Run init and fill the local file manually.")
    value = read_json(path)
    entries = value.get("environments") if isinstance(value, dict) else None
    if not isinstance(entries, dict) or any(
        not NAME.fullmatch(name) or not isinstance(entry, dict)
        for name, entry in entries.items()
    ):
        raise DirectusError("Invalid configuration. Use the bundled example structure.")
    return entries


def available(entry):
    return valid_url(entry.get("url")) and valid_token(entry.get("token"))


def inventory(root):
    entries = configuration(root)
    return {
        "available": [name for name, entry in entries.items() if available(entry)],
        "incomplete": [name for name, entry in entries.items() if not available(entry)],
    }


def sanitize(value, private_values=()):
    if isinstance(value, dict):
        return {
            key: "[REDACTED]" if key.lower() in SECRET_KEYS else sanitize(item, private_values)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [sanitize(item, private_values) for item in value]
    if isinstance(value, str):
        for private in sorted(private_values, key=len, reverse=True):
            if private:
                value = value.replace(private, "[REDACTED]")
    return value


def output_path(root, environment, relative):
    base = (root / ".artifacts" / "directus" / environment).resolve()
    if not base.is_relative_to(root.resolve()):
        raise DirectusError("Artifact directory resolves outside the repository.")
    path = Path(relative)
    destination = (base / path).resolve()
    if path.is_absolute() or destination == base or not destination.is_relative_to(base):
        raise DirectusError("Output must be a relative file inside the selected environment artifacts.")
    if destination.exists():
        raise DirectusError("Output already exists. Choose a new file or export subdirectory.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    return destination


class Client:
    def __init__(self, root=None, environment=None):
        entries = configuration(project_root(root))
        names = [name for name, entry in entries.items() if available(entry)]
        if environment is None:
            if len(names) != 1:
                raise DirectusError("Select one of the available environments before requesting data.")
            environment = names[0]
        if environment not in names:
            raise DirectusError("Selected environment is unavailable. Configure its URL and token manually.")
        self.environment = environment
        self._url = entries[environment]["url"].rstrip("/")
        self._token = entries[environment]["token"]
        self._private = tuple(
            value
            for entry in entries.values()
            for key in ("url", "token")
            if isinstance(value := entry.get(key), str) and value
        )
        self._opener = build_opener(NoRedirect())

    def clean(self, value):
        return sanitize(value, self._private)

    def _request(self, path, query=None, method="GET", body=None, confirm_write=False,
                 *, raw_body=None, content_type=None, content_length=None):
        if method not in {"GET", "POST", "PATCH", "PUT", "DELETE"}:
            raise DirectusError("Unsupported method.")
        if method != "GET" and not confirm_write:
            raise DirectusError("Write blocked. Obtain user confirmation, then supply --confirm-write.")
        if method == "GET" and (body is not None or raw_body is not None):
            raise DirectusError("GET requests do not accept a body.")
        try:
            parsed = urlsplit(path)
        except ValueError:
            raise DirectusError("Invalid API path.") from None
        decoded = unquote(path)
        if (
            not path.startswith("/")
            or path.startswith("//")
            or parsed.scheme
            or parsed.netloc
            or parsed.query
            or parsed.fragment
            or "\\" in decoded
            or any(c.isspace() for c in decoded)
            or any(part in {".", ".."} for part in decoded.split("/"))
        ):
            raise DirectusError("Use an API path only; supply query parameters through --query-file.")
        if query is None:
            query = {}
        if not isinstance(query, dict) or any(key.lower() in SECRET_KEYS for key in query):
            raise DirectusError("Query must be an object without authentication parameters.")
        suffix = "?" + urlencode(query) if query else ""
        payload = raw_body if raw_body is not None else (
            json.dumps(body).encode("utf-8") if body is not None else None
        )
        headers = {
            "Authorization": "Bearer " + self._token,
            "Content-Type": content_type or "application/json",
        }
        if content_length is not None:
            headers["Content-Length"] = str(content_length)
        request = Request(
            self._url + path + suffix,
            data=payload,
            method=method,
            headers=headers,
        )
        try:
            return self._opener.open(request, timeout=60)
        except HTTPError as error:
            status = error.code
            error.close()
            hint = {
                401: "Authentication rejected; update the local token manually.",
                403: "Permission denied for this endpoint; do not change permissions automatically.",
            }.get(status, "Request rejected; no automatic write retry was attempted.")
            raise DirectusError(f"HTTP {status}. {hint}") from None
        except (URLError, OSError, ValueError):
            raise DirectusError("Connection failed. Check local configuration, network and TLS.") from None

    def request(self, path, query=None, method="GET", body=None, confirm_write=False, *, redact=True):
        """Keep redaction enabled for agent output; replicas consume raw data internally."""
        try:
            with self._request(path, query, method, body, confirm_write) as response:
                data = response.read()
            value = json.loads(data) if data else None
            return self.clean(value) if redact else value
        except (UnicodeError, ValueError):
            raise DirectusError("The endpoint did not return valid JSON.") from None
        except OSError:
            raise DirectusError("Response interrupted; operation outcome must be checked before retrying.") from None

    def paginate(self, path, query=None):
        if query is not None and not isinstance(query, dict):
            raise DirectusError("Query must be a JSON object.")
        query = dict(query or {})
        if any(key in query for key in ("offset", "page", "limit")):
            raise DirectusError("Pagination manages limit/offset itself; remove them from the query.")
        query.setdefault("sort", "id")
        records = []
        previous = None
        while True:
            page = self.request(path, {**query, "limit": 100, "offset": len(records)})
            batch = page.get("data") if isinstance(page, dict) else None
            if not isinstance(batch, list):
                raise DirectusError("Pagination requires a list endpoint with a data array.")
            if not batch:
                return {"data": records, "count": len(records)}
            if batch == previous:
                raise DirectusError("Server repeated a page; export is incomplete.")
            records.extend(batch)
            previous = batch

    def download(self, asset_id, destination):
        if not re.fullmatch(r"[A-Za-z0-9_-]+", asset_id):
            raise DirectusError("Invalid asset identifier.")
        created = False
        try:
            with self._request("/assets/" + asset_id) as response:
                with destination.open("xb") as output:
                    created = True
                    shutil.copyfileobj(response, output)
        except DirectusError:
            if created:
                destination.unlink(missing_ok=True)
            raise
        except OSError:
            if created:
                destination.unlink(missing_ok=True)
            raise DirectusError("Asset download failed; no complete output was saved.") from None

    def upload_file(self, asset_id, source, *, existing=False, mime_type="application/octet-stream",
                    confirm_write=False):
        if not confirm_write:
            raise DirectusError("Upload blocked. Obtain user confirmation first.")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", asset_id):
            raise DirectusError("Invalid asset identifier.")
        if not re.fullmatch(r"[A-Za-z0-9_.+-]+/[A-Za-z0-9_.+-]+", mime_type):
            raise DirectusError("Invalid asset MIME type.")
        boundary = uuid.uuid4().hex
        with tempfile.TemporaryFile() as payload:
            if not existing:
                payload.write(
                    (f'--{boundary}\r\nContent-Disposition: form-data; name="id"\r\n\r\n'
                     f"{asset_id}\r\n").encode("ascii")
                )
            payload.write(
                (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="asset"\r\n'
                 f"Content-Type: {mime_type}\r\n\r\n").encode("ascii")
            )
            with Path(source).open("rb") as asset:
                shutil.copyfileobj(asset, payload)
            payload.write(f"\r\n--{boundary}--\r\n".encode("ascii"))
            length = payload.tell()
            payload.seek(0)
            path = "/files/" + asset_id if existing else "/files"
            try:
                with self._request(
                    path, method="PATCH" if existing else "POST", confirm_write=True,
                    raw_body=payload, content_type=f"multipart/form-data; boundary={boundary}",
                    content_length=length,
                ) as response:
                    value = json.loads(response.read())
            except (OSError, ValueError):
                raise DirectusError("Upload interrupted or returned invalid JSON; check outcome before retrying.") from None
        data = value.get("data") if isinstance(value, dict) else None
        if not isinstance(data, dict) or str(data.get("id")) != asset_id:
            raise DirectusError("Upload did not preserve the asset ID; stop and inspect the destination.")
        return self.clean(value)


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    result.add_argument("--root", type=Path, help="Target project root (default: active Git root, or current directory outside Git).")
    commands = result.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    commands.add_parser("environments")
    for command in ("check", "request", "download"):
        sub = commands.add_parser(command)
        sub.add_argument("--environment")
        if command == "request":
            sub.add_argument("--path", required=True)
            sub.add_argument("--method", choices=["GET", "POST", "PATCH", "PUT", "DELETE"], default="GET")
            sub.add_argument("--query-file", type=Path)
            sub.add_argument("--body-file", type=Path)
            sub.add_argument("--paginate", action="store_true")
            sub.add_argument("--confirm-write", action="store_true")
            sub.add_argument("--output")
        if command == "download":
            sub.add_argument("--id", required=True)
            sub.add_argument("--output", required=True)
    return result


def run(args):
    root = project_root(args.root)
    if args.command == "init":
        example = Path(__file__).resolve().parents[1] / "assets" / "directus.environments.example.json"
        with (root / CONFIG_NAME).open("x", encoding="utf-8") as output:
            output.write(example.read_text(encoding="utf-8"))
        return {"created": CONFIG_NAME, "next": "Fill URL/token manually, then run environments."}
    if args.command == "environments":
        return inventory(root)
    client = Client(root, args.environment)
    if args.command == "check":
        data = client.request("/users/me", {"fields": "id"})
        if not isinstance(data, dict) or not isinstance(data.get("data"), dict) or not data["data"].get("id"):
            raise DirectusError("Identity verification failed; connection is not confirmed.")
        return {"environment": client.environment, "authenticated": True}
    if args.command == "download":
        destination = output_path(root, client.environment, args.output)
        client.download(args.id, destination)
        return {"environment": client.environment, "output": str(destination.relative_to(root))}
    query = read_json(args.query_file) if args.query_file else {}
    if not isinstance(query, dict):
        raise DirectusError("Query must be a JSON object.")
    body = read_json(args.body_file) if args.body_file else None
    if args.paginate and (args.method != "GET" or body is not None):
        raise DirectusError("Pagination is read-only and does not accept a body.")
    destination = output_path(root, client.environment, args.output) if args.output else None
    value = (
        client.paginate(args.path, query)
        if args.paginate
        else client.request(args.path, query, args.method, body, args.confirm_write)
    )
    if destination:
        with destination.open("x", encoding="utf-8") as output:
            json.dump(value, output, indent=2, ensure_ascii=True)
        return {"environment": client.environment, "output": str(destination.relative_to(root))}
    return {"environment": client.environment, "response": value}


def main():
    args = parser().parse_args()
    try:
        print(json.dumps(run(args), ensure_ascii=True))
        return 0
    except DirectusError as error:
        print(json.dumps({"error": str(error)}), file=sys.stderr)
    except OSError:
        print(json.dumps({"error": "Local file operation failed; check paths and existing outputs."}), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
