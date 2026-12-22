import http.server,re
class H(http.server.BaseHTTPRequestHandler):
    def h(s,c=200):
        s.send_response(c); s.send_header('Access-Control-Allow-Origin','http://localhost:3140'); s.send_header('Access-Control-Allow-Headers','content-type'); s.end_headers()
    def do_OPTIONS(s): s.h()
    def do_POST(s):
        ad=s.path.strip('/')
        if not re.fullmatch(r'[a-z0-9_]+\.(json|bin|png)',ad): return s.h(400)
        open(ad,'wb').write(s.rfile.read(int(s.headers['content-length']))); s.h(); s.wfile.write(b'ok')
    def log_message(s,*a): pass
http.server.HTTPServer(('127.0.0.1',3199),H).serve_forever()
