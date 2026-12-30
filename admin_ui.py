from http.server import BaseHTTPRequestHandler, HTTPServer
import json, os, re, urllib.parse

REPO_DIR = r"C:\Users\kchor\Documents\GitHub\wordplay"
JOKES_PATH = os.path.join(REPO_DIR, "data", "jokes.json")

HTML = """<!doctype html><html><body style="font-family:sans-serif;max-width:600px;margin:2rem auto">
<h2>Add Joke</h2>
<form method="POST" action="/add">
  <div><label>Category</label><br><input name="category" style="width:100%" required></div><br>
  <div><label>Joke Text</label><br><textarea name="text" rows="4" style="width:100%" required></textarea></div><br>
  <button type="submit">Save to jokes.json</button>
</form></body></html>"""

def next_id(jokes):
    nums = [int(m.group(1)) for j in jokes if (m := re.search(r"(\d+)$", str(j.get("id", ""))))]
    return f"wp-{(max(nums, default=0) + 1):03d}"

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(HTML.encode())
    def do_POST(self):
        data = urllib.parse.parse_qs(self.rfile.read(int(self.headers.get("Content-Length", 0))).decode())
        cat = data.get("category", [""])[0].strip()
        txt = data.get("text", [""])[0].strip()
        with open(JOKES_PATH, "r", encoding="utf-8") as f:
            payload = json.load(f)
        jokes = payload["jokes"] if isinstance(payload, dict) else payload
        jokes.append({"id": next_id(jokes), "category": cat, "text": txt, "approved": True, "send_count": 0, "last_sent_date": None})
        with open(JOKES_PATH, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
            f.write("\n")
        self.send_response(303)
        self.send_header("Location", "/")
        self.end_headers()
    def log_message(self, *args): pass

HTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
