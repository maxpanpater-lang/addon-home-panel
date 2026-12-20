import os,json,urllib.request as http
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer

def api(path,body=None):
    req=http.Request('http://supervisor/core/api/'+path,data=body,
        headers={'Authorization':'Bearer '+os.environ['SUPERVISOR_TOKEN'],'Content-Type':'application/json'})
    with http.urlopen(req,timeout=8) as r:
        return json.load(r)

class Panel(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def reply(self,status,data,mime='application/json'):
        raw=data if isinstance(data,bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def handle_panel(self,post):
        if self.client_address[0]!='172.30.32.2':
            return self.reply(403,{})
        route = self.path.partition('?')[0]
        if not post and route=='/':
            return self.reply(200,Path('index.html').read_bytes(),'text/html; charset=utf-8')
        try:
            if not post and route=='/states':
                rows=[]
                for x in api('states') if visible else []:
                    i=x['entity_id']
                    if i not in visible: continue
                    a=x['attributes']
                    rows.append([i,a.get('friendly_name') or i,x['state'],a.get('unit_of_measurement',''),i in controls])
                rows.sort(key=lambda row: order[row[0]])
                return self.reply(200,rows)
            if post and route=='/control' and self.headers.get('X-Panel')=='1':
                n=int(self.headers.get('Content-Length','0'))
                if not 0<n<512: return self.reply(400,{})
                msg=json.loads(self.rfile.read(n))
                i=msg['id']
                domain=i.split('.')[0]
                action=msg['action']
                if i not in controls or domain not in ('light','switch','fan') or action not in ('on','off'):
                    return self.reply(403,{})
                api('services/'+domain+'/turn_'+action,json.dumps({'entity_id':i}).encode())
                return self.reply(200,{})
            self.reply(404,{})
        except Exception:
            self.reply(502,{'error':'Anfrage fehlgeschlagen'})
    def do_GET(self): self.handle_panel(False)
    def do_POST(self): self.handle_panel(True)
if __name__=='__main__':
    options=json.loads(Path('/data/options.json').read_text())
    order={key: n for n,key in enumerate(options.get('entities',[]))}
    visible=set(order)
    controls=set(options.get('controls',[])) & visible
    ThreadingHTTPServer(('0.0.0.0',8099),Panel).serve_forever()
