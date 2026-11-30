#!/usr/bin/env python3
"""Read-only, dependency-free validation before either AWS installer changes anything.

Never source a settings file as shell code; never print values or credentials.
The application also validates APP_ENV=production at runtime.
"""
import argparse
import base64
import ipaddress
import re
import shlex
import ssl
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit


def validate_database_tls(database_url: str) -> list[str]:
    """Check URL TLS settings and the local CA without opening a connection.

    Loopback PostgreSQL URLs remain available for isolated infrastructure tests.
    URL query overrides are refused before that exemption so a loopback hostname
    cannot conceal a different libpq host or service. Errors never include values.
    """
    try:
        if not database_url or any(ord(character) < 32 or ord(character) == 127 for character in database_url):
            raise ValueError
        parsed = urlsplit(database_url)
        hostname = parsed.hostname
        _ = parsed.port
        if not hostname or parsed.fragment:
            raise ValueError
        pairs = parse_qsl(parsed.query, keep_blank_values=True, strict_parsing=True)
    except (ValueError, UnicodeError):
        return ["DATABASE_URL must be a valid PostgreSQL URL with an explicit hostname."]

    if any(name.casefold() in {"host", "hostaddr", "service"} for name, _ in pairs):
        return ["DATABASE_URL cannot override host, hostaddr or service through query parameters."]
    try:
        loopback = hostname == "localhost" or ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        loopback = False
    if loopback:
        if parsed.scheme not in {"postgresql", "postgresql+psycopg2"}:
            return ["DATABASE_URL must use a supported PostgreSQL driver."]
        return []
    if parsed.scheme != "postgresql+psycopg2":
        return ["Non-loopback DATABASE_URL must use postgresql+psycopg2."]

    query: dict[str, list[str]] = {}
    for name, value in pairs:
        if name.casefold() in {"sslmode", "sslrootcert"} and name != name.casefold():
            return ["DATABASE_URL TLS parameter names must use their canonical lowercase spelling."]
        query.setdefault(name, []).append(value)
    errors: list[str] = []
    if query.get("sslmode") != ["verify-full"]:
        errors.append("Non-loopback DATABASE_URL must specify exactly one sslmode=verify-full.")
    certificates = query.get("sslrootcert", [])
    if len(certificates) != 1 or not certificates[0] or not Path(certificates[0]).is_absolute():
        errors.append("Non-loopback DATABASE_URL must specify exactly one absolute sslrootcert path.")
    if errors:
        return errors
    try:
        certificate = Path(certificates[0])
        if not certificate.is_file():
            raise OSError
        ssl.create_default_context(cafile=str(certificate))
    except (OSError, ValueError):
        return ["DATABASE_URL sslrootcert must name a readable, valid local CA certificate file."]
    return []


def validate(path: Path) -> list[str]:
    errors: list[str] = []
    values: dict[str, str] = {}
    try:
        lines = path.read_text().splitlines()
    except (OSError, UnicodeError):
        return ["Settings file cannot be read."]
    for number, line in enumerate(lines, 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        key, separator, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not separator or not re.fullmatch(r"[A-Z][A-Z0-9_]*", key):
            errors.append(f"Invalid setting syntax on line {number}.")
            continue
        if key in values:
            errors.append(f"Duplicate setting: {key}.")
        if value.startswith(("'", '"')):
            if len(value) < 2 or value[-1] != value[0]:
                errors.append(f"Unterminated quoted setting: {key}.")
                continue
            value = value[1:-1]
        else:
            value = re.split(r"\s+#", value, maxsplit=1)[0].rstrip()
        values[key] = value
        if "<" in value or ">" in value:
            errors.append(f"Unfilled placeholder: {key}.")

    required = ("DATABASE_URL", "MONGO_URI", "S3_BUCKET", "AWS_REGION", "JWT_SECRET",
                "WIFI_ENCRYPTION_KEY", "CORS_ORIGINS", "SES_FROM_EMAIL")
    for key in required:
        if not values.get(key):
            errors.append(f"Required setting is blank or missing: {key}.")
    if values.get("DATABASE_URL"):
        errors.extend(validate_database_tls(values["DATABASE_URL"]))
    if values.get("APP_ENV") != "production":
        errors.append("APP_ENV must be production.")
    jwt = values.get("JWT_SECRET", "")
    if (len(jwt.encode()) < 32 or len(set(jwt)) < 8 or
            any(word in jwt.lower() for word in ("default", "dev-only", "change-me", "changeme", "replace-me", "your-secret"))):
        errors.append("JWT_SECRET must be a newly generated random secret of at least 32 bytes.")
    key = values.get("WIFI_ENCRYPTION_KEY", "")
    try:
        decoded = base64.b64decode(key.encode("ascii"), altchars=b"-_", validate=True)
        valid_key = len(decoded) == 32 and len(set(decoded)) >= 8 and len(key) == 44
    except (ValueError, UnicodeError):
        valid_key = False
    if not valid_key:
        errors.append("WIFI_ENCRYPTION_KEY must be a newly generated Fernet key (32 random bytes, URL-safe base64).")
    origins = values.get("CORS_ORIGINS", "").split(",")
    for origin in origins:
        origin = origin.strip()
        try:
            parsed = urlsplit(origin)
            allowed = (parsed.scheme == "https" or
                       (parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost", "::1"}))
            valid_origin = (allowed and bool(parsed.hostname) and parsed.username is None and
                            parsed.password is None and parsed.path == "" and
                            not parsed.query and not parsed.fragment and "*" not in origin)
            _ = parsed.port
        except ValueError:
            valid_origin = False
        if not valid_origin:
            errors.append("CORS_ORIGINS must contain explicit HTTPS origins or HTTP loopback origins for SSH.")
            break
    for key in ("DEV_FAKE_EMAIL", "DEV_FAKE_BACKUP"):
        if values.get(key, "").lower() != "false":
            errors.append(f"{key} must explicitly be false for this AWS production configuration.")
    if values.get("S3_ENDPOINT_URL") or values.get("S3_PUBLIC_ENDPOINT_URL"):
        errors.append("AWS deployment requires blank S3 endpoint overrides; use the separate local demo for MinIO.")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edge-settings", action="store_true", help="Check a private edge settings file instead")
    parser.add_argument("env_file", type=Path)
    args = parser.parse_args()
    errors = validate_edge(args.env_file) if args.edge_settings else validate(args.env_file)
    if errors:
        for error in errors:
            print(f"Configuration blocked: {error}")
        return 1
    print("PASS production settings syntax and secret checks (no network or deployment).")
    return 0


def _read_edge_settings(path: Path) -> tuple[dict[str, str], list[str]]:
    """Read a conservative shared subset of Compose/systemd environment files.

    Never source a file or expand variables. Duplicates and export directives are
    refused because the two launchers do not interpret them consistently. Only
    whole-value quoting is accepted. Comments must occupy their own lines: inline
    comments, export directives and embedded shell quoting/escaping have different
    Compose/systemd interpretations and cannot be accepted as portable settings.
    """
    try:
        lines = path.read_text().splitlines()
    except (OSError, UnicodeError):
        return {}, ["Private edge settings cannot be read."]
    values: dict[str, str] = {}
    seen: set[str] = set()
    errors: list[str] = []
    for number, line in enumerate(lines, 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, separator, value = line.partition("=")
        key, value = key.strip(), value.strip()
        if not separator or not re.fullmatch(r"[A-Z][A-Z0-9_]*", key):
            errors.append(f"Invalid edge setting syntax on line {number}; use KEY=value without export.")
            continue
        if key in seen:
            errors.append(f"Duplicate edge setting: {key}.")
            continue
        seen.add(key)
        if value.startswith(("'", '"')):
            quote = value[0]
            closing = value.find(quote, 1)
            if closing < 0:
                errors.append(f"Unterminated quoted edge setting: {key}.")
                continue
            trailing = value[closing + 1:].strip()
            if trailing:
                if trailing.startswith("#"):
                    errors.append(f"Inline comments are not allowed in edge setting: {key}; use a separate comment line.")
                else:
                    errors.append(f"Unexpected content after quoted edge setting: {key}.")
                    continue
            value = value[1:closing]
        else:
            comment = re.search(r"\s+#", value)
            if comment:
                errors.append(f"Inline comments are not allowed in edge setting: {key}; use a separate comment line.")
                value = value[:comment.start()].rstrip()
        if "\\" in value or "\x00" in value:
            errors.append(f"Ambiguous escaping in edge setting: {key}.")
            continue
        values[key] = value
    return values, errors


def validate_edge(path: Path) -> list[str]:
    values, errors = _read_edge_settings(path)
    relevant = ("EDGE_CLIENT", "EDGE_CAR_ID", "EDGE_DEVICE_ID", "EDGE_CAMERA_DEVICE_ID",
                "EDGE_DEVICE_KEY", "EDGE_CAMERA_DEVICE_KEY", "DEMO_DATA_ARGS", "DEMO_DATA_REFRESH_ACK")
    for name in relevant:
        if "$" in values.get(name, "") or "`" in values.get(name, ""):
            errors.append(f"Variable or command expansion is not allowed in edge setting: {name}.")
    selector = values.get("EDGE_CLIENT", "replay_client") or "replay_client"
    if selector not in {"replay_client", "demo_client"}:
        errors.append("EDGE_CLIENT must be replay_client or demo_client.")
    for name in ("EDGE_CAR_ID", "EDGE_DEVICE_ID", "EDGE_CAMERA_DEVICE_ID"):
        if not values.get(name, "").isascii() or not values.get(name, "").isdigit() or int(values[name]) < 1:
            errors.append(f"{name} must be a positive private device/car ID.")
    for name in ("EDGE_DEVICE_KEY", "EDGE_CAMERA_DEVICE_KEY"):
        key = values.get(name, "")
        if not re.fullmatch(r"[A-Za-z0-9_-]{24,}", key) or "dev-device-key" in key:
            errors.append(f"{name} must be a private registered device key, not the public development key.")
    raw_args = values.get("DEMO_DATA_ARGS", "")
    try:
        # Inline comments are rejected by _read_edge_settings. A # inside a quoted
        # environment value is a literal runtime argument, also refused below.
        arguments = shlex.split(raw_args, comments=False, posix=True)
    except ValueError:
        arguments = []
        errors.append("DEMO_DATA_ARGS has malformed argument quoting.")
    if arguments != raw_args.split() or "#" in raw_args:
        errors.append("DEMO_DATA_ARGS must use plain argument tokens without embedded quoting or escaping.")
    # argparse accepts abbreviated long options. Refuse those here so --ref cannot
    # request a rewrite while bypassing the explicit --refresh acknowledgement.
    options = {"--demo-only", "--minutes", "--offline", "--keep-alerts", "--refresh", "--live"}
    if any(token.startswith("-") and token not in options for token in arguments):
        errors.append("DEMO_DATA_ARGS must use only supported, unabbreviated option names.")
    if "--demo-only" not in arguments:
        errors.append("DEMO_DATA_ARGS must include --demo-only.")
    if "--refresh" in arguments and values.get("DEMO_DATA_REFRESH_ACK") != "I_UNDERSTAND_DEMO_DATA_REWRITE":
        errors.append("DEMO_DATA_ARGS --refresh requires DEMO_DATA_REFRESH_ACK=I_UNDERSTAND_DEMO_DATA_REWRITE in edge settings.")
    return errors


if __name__ == "__main__":
    raise SystemExit(main())
