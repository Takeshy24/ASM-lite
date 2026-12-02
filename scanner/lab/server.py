import http.server,ssl,threading
class Handler(http.server.BaseHTTPRequestHandler):
 server_version="Apache/2.2.34"
 sys_version=""
 def do_GET(self):
  self.send_response(200);self.send_header("Content-Type","text/html");self.end_headers();self.wfile.write(b"<html><title>Admin login laboratory</title><p>Owned synthetic fixture</p></html>")
 def log_message(self,*a):pass
plain=http.server.HTTPServer(("0.0.0.0",80),Handler)
threading.Thread(target=plain.serve_forever,daemon=True).start()
server=http.server.HTTPServer(("0.0.0.0",443),Handler)
context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.load_cert_chain("/lab/cert.pem","/lab/key.pem")
server.socket=context.wrap_socket(server.socket,server_side=True);server.serve_forever()
