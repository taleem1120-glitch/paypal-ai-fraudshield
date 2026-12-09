"""Check the routes used by the Forge pilot against the remote's public OpenAPI document."""
import json
import sys

MAX_SCHEMA_BYTES = 1024 * 1024
REQUIRED = {
    "/cases": "get",
    "/forge/cases/pilot": "post",
    "/forge/cases/{case_id}/receipts": "get",
    "/forge/cases/{case_id}/receipts/{digest}/verify": "post",
    "/forge/cases/{case_id}/receipts/{digest}/report-verify": "post",
}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def main():
    raw = sys.stdin.buffer.read(MAX_SCHEMA_BYTES + 1)
    if len(raw) > MAX_SCHEMA_BYTES:
        sys.exit("Remote API description exceeds 1 MiB.")
    try:
        schema = json.loads(raw, object_pairs_hook=unique_object)
    except (ValueError, RecursionError):
        sys.exit("Remote did not return a valid OpenAPI document.")
    if not isinstance(schema, dict) or not isinstance(schema.get("paths"), dict):
        sys.exit("Remote API description is missing its paths.")
    for path, method in REQUIRED.items():
        routes = schema["paths"].get(path)
        if not isinstance(routes, dict) or not isinstance(routes.get(method), dict):
            sys.exit(f"Remote is missing {method.upper()} {path}.")
    print("Remote declares the Jira and Confluence evidence operations.")


if __name__ == "__main__":
    main()
