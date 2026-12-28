"""Local model-free research assistant."""
import json, sqlite3, urllib.parse, urllib.request, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "history.sqlite3"
def db():
    c = sqlite3.connect(DB)
    c.execute("CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, role TEXT, body TEXT)")
    return c

def research(query):
    url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"action":"query","generator":"search","gsrsearch":query,"gsrlimit":3,"prop":"extracts|info","exintro":1,"explaintext":1,"exsentences":3,"inprop":"url","format":"json"})
    req = urllib.request.Request(url, headers={"User-Agent":"NOT-AN-AI/1.0 (local research assistant)"})
    with urllib.request.urlopen(req, timeout=10) as response:
        data = json.load(response)
    pages = sorted(data.get("query",{}).get("pages",{}).values(), key=lambda p:p.get("index",99))
    return [{"title":p["title"],"text":p.get("extract",""),"url":p.get("fullurl","")} for p in pages]

class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, mime="application/json"):
        if isinstance(body, (dict,list)): body=json.dumps(body)
        if isinstance(body,str): body=body.encode()
        self.send_response(code); self.send_header("Content-Type",mime); self.send_header("Content-Length",str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path == "/": self.send(200,(ROOT/"index.html").read_bytes(),"text/html; charset=utf-8")
        elif self.path == "/history":
            with db() as c: self.send(200,c.execute("SELECT role,body FROM messages ORDER BY id DESC LIMIT 50").fetchall()[::-1])
        else: self.send(404,{"error":"Not found"})
    def do_POST(self):
        if self.path != "/ask": return self.send(404,{"error":"Not found"})
        try:
            n=int(self.headers.get("Content-Length",0))
            if not 0<n<=8192: return self.send(400,{"error":"Invalid message size"})
            q=json.loads(self.rfile.read(n))["message"].strip()
            if not q: return self.send(400,{"error":"Empty question"})
            with db() as c: c.execute("INSERT INTO messages(role,body) VALUES('user',?)",(q,))
            try:
                sources=research(q)
                answer="\n\n".join(p["text"] for p in sources if p["text"]) or "No matching evidence found."
            except Exception: sources=[]; answer="Research unavailable. Check your connection and retry."
            with db() as c: c.execute("INSERT INTO messages(role,body) VALUES('assistant',?)",(answer,))
            self.send(200,{"answer":answer,"sources":sources})
        except (ValueError,KeyError): self.send(400,{"error":"Invalid request"})

if __name__=="__main__":
    server=ThreadingHTTPServer(("127.0.0.1",8080),Handler)
    print("Open http://127.0.0.1:8080")
    try: server.serve_forever()
    except KeyboardInterrupt: server.server_close()
