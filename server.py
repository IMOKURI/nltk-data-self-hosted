import html
import os
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import xml.etree.ElementTree as ET


DATA_ROOT = Path(os.environ.get("NLTK_DATA_ROOT", "/srv/nltk-data")).resolve()
INDEX_PATH = DATA_ROOT / "index.xml"
PORT = int(os.environ.get("PORT", "8080"))
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")


def build_base_url(handler: SimpleHTTPRequestHandler) -> str:
    if PUBLIC_BASE_URL:
        return PUBLIC_BASE_URL

    forwarded_proto = handler.headers.get("X-Forwarded-Proto")
    scheme = forwarded_proto or "http"
    host = handler.headers.get("X-Forwarded-Host") or handler.headers.get("Host")
    if not host:
        host = f"127.0.0.1:{PORT}"
    return f"{scheme}://{host}".rstrip("/")


def build_index_xml(base_url: str) -> bytes:
    root = ET.parse(INDEX_PATH).getroot()
    for package in root.findall("./packages/package"):
        subdir = package.attrib["subdir"].strip("/")
        package_id = package.attrib["id"]
        package.attrib["url"] = f"{base_url}/packages/{subdir}/{package_id}.zip"
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def count_packages() -> int:
    root = ET.parse(INDEX_PATH).getroot()
    return len(root.findall("./packages/package"))


class NltkDataHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DATA_ROOT), **kwargs)

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/healthz":
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"ok\n")
            return

        if path in {"/", "/index.html"}:
            body = self.render_homepage().encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/index.xml":
            body = build_index_xml(build_base_url(self))
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/xml; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        super().do_GET()

    def render_homepage(self) -> str:
        package_count = count_packages()
        base_url = html.escape(build_base_url(self))
        return f"""<!doctype html>
<html lang=\"en\">
  <head>
    <meta charset=\"utf-8\">
    <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">
    <title>NLTK Data Mirror</title>
    <style>
      :root {{
        color-scheme: light;
        --bg: #f6f1e8;
        --panel: rgba(255, 252, 246, 0.92);
        --text: #1f2933;
        --muted: #52606d;
        --accent: #9c3d1e;
        --accent-2: #cf6a32;
        --border: rgba(31, 41, 51, 0.12);
      }}
      * {{ box-sizing: border-box; }}
      body {{
        margin: 0;
        min-height: 100vh;
        font-family: Georgia, 'Nimbus Roman', serif;
        color: var(--text);
        background:
          radial-gradient(circle at top left, rgba(207, 106, 50, 0.18), transparent 28%),
          radial-gradient(circle at bottom right, rgba(156, 61, 30, 0.14), transparent 24%),
          linear-gradient(160deg, #efe4d2 0%, var(--bg) 48%, #e6dccd 100%);
        display: grid;
        place-items: center;
        padding: 24px;
      }}
      main {{
        width: min(860px, 100%);
        background: var(--panel);
        border: 1px solid var(--border);
        border-radius: 24px;
        padding: 32px;
        box-shadow: 0 18px 48px rgba(64, 38, 20, 0.12);
      }}
      h1 {{
        margin: 0 0 12px;
        font-size: clamp(2rem, 4vw, 3.5rem);
        line-height: 0.96;
        letter-spacing: -0.03em;
      }}
      p {{
        margin: 0 0 16px;
        font-size: 1.05rem;
        line-height: 1.65;
        color: var(--muted);
      }}
      .grid {{
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
        gap: 16px;
        margin: 28px 0;
      }}
      .card {{
        padding: 18px;
        border-radius: 18px;
        background: rgba(255, 255, 255, 0.56);
        border: 1px solid var(--border);
      }}
      .label {{
        display: block;
        font-size: 0.82rem;
        text-transform: uppercase;
        letter-spacing: 0.12em;
        color: var(--muted);
        margin-bottom: 8px;
      }}
      .value {{
        font-size: 1.2rem;
        color: var(--text);
        word-break: break-all;
      }}
      a {{ color: var(--accent); }}
      code {{
        font-family: 'DejaVu Sans Mono', 'SFMono-Regular', monospace;
        background: rgba(31, 41, 51, 0.06);
        padding: 0.12rem 0.35rem;
        border-radius: 0.35rem;
      }}
      .note {{
        border-left: 4px solid var(--accent-2);
        padding-left: 16px;
        margin-top: 24px;
      }}
    </style>
  </head>
  <body>
    <main>
      <h1>NLTK Data Mirror</h1>
      <p>This container serves a filtered mirror of the official NLTK data index and package archives. The index is rewritten per request so NLTK clients download package ZIP files from this server instead of the upstream GitHub Pages mirror.</p>
      <div class=\"grid\">
        <section class=\"card\">
          <span class=\"label\">Base URL</span>
          <div class=\"value\">{base_url}</div>
        </section>
        <section class=\"card\">
          <span class=\"label\">Packages Mirrored</span>
          <div class=\"value\">{package_count}</div>
        </section>
        <section class=\"card\">
          <span class=\"label\">Downloader Index</span>
          <div class=\"value\"><a href=\"/index.xml\">/index.xml</a></div>
        </section>
      </div>
      <p>Example: <code>nltk.downloader.Downloader(server_index_url='{base_url}/index.xml').download('punkt')</code></p>
      <p class=\"note\">If you run this behind a reverse proxy, set <code>PUBLIC_BASE_URL</code> to the externally visible URL when you need stable download links independent of inbound headers.</p>
    </main>
  </body>
</html>
"""


def main() -> None:
    server = ThreadingHTTPServer(("0.0.0.0", PORT), NltkDataHandler)
    print(f"Serving NLTK data from {DATA_ROOT} on 0.0.0.0:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
