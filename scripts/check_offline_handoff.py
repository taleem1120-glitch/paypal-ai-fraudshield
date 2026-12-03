"""Exercise the distributed HTML with Chromium and a synthetic retained receipt."""
import hashlib
import json
import os
from pathlib import Path
from uuid import UUID

from playwright.sync_api import expect, sync_playwright


def main():
    original = b'{"synthetic":true}\r\n'
    receipt = {"schema": "fraudshield-receipt-v1", "case_id": str(UUID(int=1)),
               "sha256": hashlib.sha256(original).hexdigest()}
    url = (Path(__file__).resolve().parents[1] / "tools/verify-export.html").as_uri()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        for width in (390, 1280):
            context = browser.new_context(viewport={"width": width, "height": 800}, offline=True)
            page = context.new_page()
            external_requests = []
            page.on("request", lambda request: external_requests.append(request.url)
                    if request.url.startswith(("http:", "https:")) else None)
            page.goto(url)
            result = page.get_by_role("status")
            field = page.get_by_label("Case receipt (JSON)")
            picker = page.get_by_label("Exported original (up to 1 MiB)")
            check = page.get_by_role("button", name="Compare original with receipt")
            field.fill(json.dumps(receipt))
            for data, expected in [(original, "MATCH\n"), (original[:-2] + b"\n", "MISMATCH\n"),
                                   (b"", "Select a nonempty"), (b"x" * 1048577, "Select a nonempty")]:
                picker.set_input_files({"name": "audit.json", "mimeType": "application/json", "buffer": data})
                check.click()
                expect(result).to_contain_text(expected)
                assert result.inner_text().startswith(expected)
            field.fill("{}")
            expect(result).to_be_empty()
            check.click()
            expect(result).to_contain_text("Invalid receipt")
            assert not external_requests, external_requests
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            context.close()
            print(f"{width}px: match, changed newline, empty/oversized file, invalid receipt, result reset, offline layout passed")
        browser.close()


if __name__ == "__main__":
    main()
