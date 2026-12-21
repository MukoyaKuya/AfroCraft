#!/usr/bin/env python
"""
Generate a Postman Collection v2.1 from the Ujuzi.Space OpenAPI schema.

Reads the OpenAPI spec by importing the Django Ninja API directly (no HTTP server
required) and outputs a Postman-compatible JSON file to docs/api/.

Usage:
    python tools/generate_postman.py [--output docs/api/Ujuzi.Space.postman_collection.json]

The generated collection includes:
- All API endpoints grouped by tag (folder)
- JWT Bearer auth pre-request script that auto-injects the token
- Environment variable placeholders ({{base_url}}, {{access_token}})
- Example request bodies from OpenAPI schemas
- Response examples from OpenAPI spec

Run this after any API schema change and commit the output so the mobile team
always has an up-to-date Postman collection in the repository.
"""

import argparse
import json
import os
import sys
import uuid
from pathlib import Path

# ── Bootstrap Django ──────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
os.environ.setdefault("SECRET_KEY", "generate-postman-tool-not-for-production")
os.environ.setdefault("DEBUG", "True")

import django  # noqa: E402

django.setup()


# ── Postman collection builder ────────────────────────────────────────────────

def _example_value(schema: dict) -> object:
    """Return a sensible example value for an OpenAPI schema node."""
    if "example" in schema:
        return schema["example"]
    if "default" in schema:
        return schema["default"]
    t = schema.get("type", "string")
    fmt = schema.get("format", "")
    if t == "integer":
        return 1
    if t == "number":
        return 1.0
    if t == "boolean":
        return True
    if t == "array":
        items = schema.get("items", {})
        return [_example_value(items)]
    if t == "object":
        props = schema.get("properties", {})
        return {k: _example_value(v) for k, v in props.items()}
    if fmt == "date":
        return "2026-01-15"
    if fmt == "date-time":
        return "2026-01-15T10:00:00Z"
    if fmt == "uuid":
        return str(uuid.uuid4())
    if fmt == "email":
        return "user@example.com"
    return "string"


def _build_request_body(body_spec: dict, components: dict) -> dict | None:
    """Build a Postman raw JSON body from an OpenAPI requestBody spec."""
    if not body_spec:
        return None
    content = body_spec.get("content", {})
    json_content = content.get("application/json", {})
    schema = json_content.get("schema", {})

    # Resolve $ref if present
    if "$ref" in schema:
        ref_path = schema["$ref"].lstrip("#/").split("/")
        node = {"components": components}
        for key in ref_path:
            node = node.get(key, {})
        schema = node

    example = _example_value(schema)
    return {
        "mode": "raw",
        "raw": json.dumps(example, indent=2, default=str),
        "options": {"raw": {"language": "json"}},
    }


def _build_item(path: str, method: str, op: dict, components: dict) -> dict:
    """Convert a single OpenAPI operation to a Postman request item."""
    # ── URL ───────────────────────────────────────────────────────────────────
    # Replace {param} with :param (Postman style)
    postman_path = path.replace("{", ":").replace("}", "")
    path_parts = [p for p in postman_path.split("/") if p]

    # Extract path parameters
    path_params = [
        {
            "key": p["name"],
            "value": f":{p['name']}",
            "description": p.get("description", ""),
        }
        for p in op.get("parameters", [])
        if p.get("in") == "path"
    ]

    # Extract query parameters
    query_params = [
        {
            "key": p["name"],
            "value": p.get("schema", {}).get("example", ""),
            "description": p.get("description", ""),
            "disabled": not p.get("required", False),
        }
        for p in op.get("parameters", [])
        if p.get("in") == "query"
    ]

    url_obj = {
        "raw": f"{{{{base_url}}}}/{'/'.join(path_parts)}",
        "host": ["{{base_url}}"],
        "path": path_parts,
    }
    if path_params:
        url_obj["variable"] = path_params
    if query_params:
        url_obj["query"] = query_params

    # ── Headers ───────────────────────────────────────────────────────────────
    headers = [
        {"key": "Content-Type", "value": "application/json"},
        {"key": "Accept", "value": "application/json"},
    ]

    # ── Body ──────────────────────────────────────────────────────────────────
    body = _build_request_body(op.get("requestBody", {}), components)

    item: dict = {
        "name": op.get("summary") or f"{method.upper()} {path}",
        "request": {
            "auth": {
                "type": "bearer",
                "bearer": [{"key": "token", "value": "{{access_token}}", "type": "string"}],
            },
            "method": method.upper(),
            "header": headers,
            "url": url_obj,
            "description": op.get("description", ""),
        },
        "response": [],
    }

    if body:
        item["request"]["body"] = body

    return item


def build_postman_collection(openapi_schema: dict, collection_name: str = "Ujuzi.Space API") -> dict:
    """Convert a full OpenAPI 3.x schema to a Postman Collection v2.1 dict."""
    components = openapi_schema.get("components", {})
    paths = openapi_schema.get("paths", {})
    tags_meta = {t["name"]: t.get("description", "") for t in openapi_schema.get("tags", [])}

    # Group operations by tag → Postman folders
    folders: dict[str, list] = {}
    untagged: list = []

    for path, path_item in paths.items():
        for method, op in path_item.items():
            if method not in {"get", "post", "put", "patch", "delete"}:
                continue
            item = _build_item(path, method, op, components)
            tags = op.get("tags", [])
            if tags:
                tag = tags[0]
                folders.setdefault(tag, []).append(item)
            else:
                untagged.append(item)

    # Build folder items
    folder_items = []
    for tag, items in folders.items():
        folder_items.append({
            "name": tag,
            "description": tags_meta.get(tag, ""),
            "item": items,
        })
    folder_items.extend(untagged)

    # ── Pre-request script: auto-refresh token on expiry ─────────────────────
    pre_request_script = {
        "listen": "prerequest",
        "script": {
            "type": "text/javascript",
            "exec": [
                "// Auto-inject Bearer token from collection variable",
                "const token = pm.collectionVariables.get('access_token');",
                "if (token) {",
                "    pm.request.headers.upsert({",
                "        key: 'Authorization',",
                "        value: 'Bearer ' + token",
                "    });",
                "}",
            ],
        },
    }

    collection = {
        "info": {
            "_postman_id": str(uuid.uuid4()),
            "name": collection_name,
            "description": (
                openapi_schema.get("info", {}).get("description", "")
                + "\n\n**Authentication**: Use the `POST /auth/login` endpoint to get "
                "an `access_token`, then set the `access_token` collection variable. "
                "All requests will automatically include the Bearer header."
            ),
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
            "version": openapi_schema.get("info", {}).get("version", "1.0.0"),
        },
        "variable": [
            {
                "key": "base_url",
                "value": "https://ujuzi.com/api/v1",
                "type": "string",
                "description": "Change to http://localhost:8080/api/v1 for local dev",
            },
            {
                "key": "access_token",
                "value": "",
                "type": "string",
                "description": "Paste your JWT access token here after logging in",
            },
        ],
        "event": [pre_request_script],
        "item": folder_items,
    }

    return collection


def main():
    parser = argparse.ArgumentParser(description="Generate Postman collection from Ujuzi.Space OpenAPI schema")
    parser.add_argument(
        "--output",
        default=str(ROOT / "docs" / "api" / "Ujuzi.Space.postman_collection.json"),
        help="Output file path (default: docs/api/Ujuzi.Space.postman_collection.json)",
    )
    args = parser.parse_args()

    # ── Get OpenAPI schema from Django Ninja ──────────────────────────────────
    print("Loading OpenAPI schema from Django Ninja...")
    from api.urls import api  # noqa: PLC0415
    schema = api.get_openapi_schema()

    # ── Build collection ──────────────────────────────────────────────────────
    print(f"Building Postman collection ({len(schema.get('paths', {}))} paths)...")
    collection = build_postman_collection(schema)

    # ── Write output ──────────────────────────────────────────────────────────
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(collection, indent=2, ensure_ascii=False))

    endpoint_count = sum(
        1
        for path_item in schema.get("paths", {}).values()
        for method in path_item
        if method in {"get", "post", "put", "patch", "delete"}
    )
    folder_count = len({
        tag
        for path_item in schema.get("paths", {}).values()
        for op in path_item.values()
        if isinstance(op, dict)
        for tag in op.get("tags", [])
    })

    print(f"✅ Postman collection written to: {output_path}")
    print(f"   {endpoint_count} endpoints in {folder_count} folders")
    print(f"   Import into Postman: File → Import → {output_path.name}")


if __name__ == "__main__":
    main()
