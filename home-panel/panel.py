import os,json,urllib.request as http
import re,time,threading
import math
from datetime import datetime,timezone
from urllib.parse import urlencode
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer

def api(path,body=None):
    req=http.Request('http://supervisor/core/api/'+path,data=body,
        headers={'Authorization':'Bearer '+os.environ['SUPERVISOR_TOKEN'],'Content-Type':'application/json'})
    with http.urlopen(req,timeout=8) as r:
        return json.load(r)

selection=Path('/data/selection.json')
lock=threading.Lock()
metadata={}
stamp=0
discovery=False
extra=[]
domains={'weather','vacuum','light','fan','switch','climate','camera','cover','media_player'}
classes={'temperature','humidity','battery','power','energy','pressure','illuminance','carbon_dioxide','pm25','atmospheric_pressure','water'}

def eligible(x):
    i=x['entity_id']
    if not re.fullmatch(r'[a-z_]+\.[a-z0-9_]+',i): return False
    d=i.split('.')[0]
    c=x['attributes'].get('device_class')
    return (d in domains or (d=='sensor' and c in classes) or
            (d=='binary_sensor' and c in ('motion','occupancy','window','door','plug','battery_charging','connectivity')))

def registry(ids):
    global metadata,stamp
    if time.monotonic()<stamp: return metadata
    if not ids: return {}
    # Only validated object IDs enter the fixed template.
    safe=[i for i in ids if re.fullmatch(r'[a-z_]+\.[a-z0-9_]+',i)]
    template="""{% for i in IDS %}{% if loop.first %}[{% endif %}
    {{ [i,area_name(i),device_id(i),device_attr(i,'name_by_user') or device_attr(i,'name')] | to_json }}
    {% if not loop.last %},{% else %}]{% endif %}{% endfor %}""".replace('IDS',json.dumps(safe))
    try:
        result=api('template',json.dumps({'template':template}).encode())
        if isinstance(result,str): result=json.loads(result)
        metadata={i:(area,device,name) for i,area,device,name in result}
        stamp=time.monotonic()+300
    except Exception:
        stamp=time.monotonic()+60
    return metadata

def dashboard(catalog=False):
    states={x['entity_id']:x for x in api('states')} if visible or discovery else {}
    candidates={i for i,x in states.items() if discovery and eligible(x)}
    with lock:
        chosen=list(order)+[i for i in extra if i in candidates and i not in visible]
        meta=registry(sorted(candidates|visible))
    rows=[]
    for i in (sorted(candidates|visible) if catalog else chosen):
        x=states.get(i,{'state':'unavailable','attributes':{}})
        a=x['attributes']
        area,device,title=meta.get(i,(None,None,None))
        item=dict(id=i,name=a.get('friendly_name') or i,area=area,device=device,title=title,
                  kind=a.get('device_class'),fixed=i in visible,selected=i in chosen,
                  offline=x['state'] in ('unknown','unavailable'))
        if not catalog:
            item.update(state=x['state'],unit=a.get('unit_of_measurement') or '',control=i in controls)
            if i.startswith(('weather.','climate.')):
                item.update(temp=a.get('current_temperature',a.get('temperature')),tempUnit=a.get('temperature_unit','°C'),humidity=a.get('humidity'))
        rows.append(item)
    return dict(rows=rows,discovery=discovery,registry=bool(meta))

cache={}
def history(entity,hours):
    if hours not in (1,6,24) or not re.fullmatch(r'sensor\.[a-z0-9_]+',entity):
        return None
    with lock:
        if entity not in visible and not (discovery and entity in extra): return None
        key=(entity,hours)
        now=int(time.time())
        if key in cache and now-cache[key]['end']<120: return cache[key]
    start=now-hours*3600
    iso=datetime.fromtimestamp(start,timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    query=urlencode({'filter_entity_id':entity,'no_attributes':'1','minimal_response':'1'})
    series=api('history/period/'+iso+'?'+query)
    buckets={}
    for group in series:
        if not group or group[0].get('entity_id')!=entity: continue
        for row in group:
            if row.get('entity_id',entity)!=entity: continue
            try:
                t=max(start,int(datetime.fromisoformat(row['last_changed']).timestamp()))
            except (TypeError,KeyError,ValueError): continue
            try:
                v=float(row['state'])
                if not math.isfinite(v): v=None
            except (TypeError,KeyError,ValueError): v=None
            if t<=now: buckets.setdefault((t-start)*180//(hours*3600),[]).append((t,v))
    points=[]
    for batch in buckets.values():
        good=[j for j,(_,v) in enumerate(batch) if v is not None]
        keep={0,len(batch)-1}
        if good:
            keep.update([min(good,key=lambda j:batch[j][1]),max(good,key=lambda j:batch[j][1])])
        if len(good)<len(batch): keep.add(next(j for j,(_,v) in enumerate(batch) if v is None))
        points.extend(batch[j] for j in sorted(keep))
    if points and points[-1][1] is not None: points.append((now,points[-1][1]))
    result=dict(start=start,end=now,points=points)
    with lock:
        if len(cache)>=64: cache.pop(next(iter(cache)))
        cache[key]=result
    return result

class Panel(BaseHTTPRequestHandler):
    def payload(self,limit):
        if self.headers.get('Transfer-Encoding','').lower()=='chunked':
            raw=bytearray()
            while True:
                line=self.rfile.readline(128)
                size=int(line.split(b';')[0],16)
                if size<0 or len(raw)+size>=limit: raise ValueError()
                if size==0: break
                raw.extend(self.rfile.read(size))
                if self.rfile.read(2)!=b'\r\n': raise ValueError()
        else:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<limit: raise ValueError()
            raw=self.rfile.read(n)
        return json.loads(raw)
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
            if post and route=='/history' and self.headers.get('X-Panel')=='1':
                msg=self.payload(512)
                result=history(msg['id'],msg['hours'])
                return self.reply(403,{}) if result is None else self.reply(200,result)
            if not post and route=='/dashboard':
                return self.reply(200,dashboard())
            if not post and route=='/catalog' and discovery:
                return self.reply(200,dashboard(True))
            if post and route=='/select' and discovery and self.headers.get('X-Panel')=='1':
                msg=self.payload(32768)
                plus,minus=msg.get('add'),msg.get('remove')
                if not all(isinstance(v,list) and len(v)<=250 and all(isinstance(i,str) for i in v) for v in (plus,minus)):
                    return self.reply(400,{})
                allowed={x['entity_id'] for x in api('states') if eligible(x)}
                if set(plus)-allowed: return self.reply(403,{})
                with lock:
                    updated=list(dict.fromkeys(i for i in extra+plus if i not in minus and i not in visible))
                    if len(updated)>250: return self.reply(413,{})
                    tmp=selection.with_suffix('.tmp')
                    tmp.write_text(json.dumps(updated))
                    tmp.replace(selection)
                    extra[:]=updated
                return self.reply(200,{})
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
                msg=self.payload(512)
                i=msg['id']
                domain=i.split('.')[0]
                action=msg['action']
                if i not in controls or domain not in ('light','switch','fan') or action not in ('on','off'):
                    return self.reply(403,{})
                api('services/'+domain+'/turn_'+action,json.dumps({'entity_id':i}).encode())
                return self.reply(200,{})
            self.reply(404,{})
        except ValueError:
            self.reply(400,{'error':'Ungültige Anfrage'})
        except PermissionError:
            self.reply(507,{'error':'Speicher nicht beschreibbar'})
        except Exception:
            self.reply(502,{'error':'Anfrage fehlgeschlagen'})
    def do_GET(self): self.handle_panel(False)
    def do_POST(self): self.handle_panel(True)
if __name__=='__main__':
    options=json.loads(Path('/data/options.json').read_text())
    discovery=options.get('discovery') is True
    if discovery and selection.exists(): extra=json.loads(selection.read_text())
    order={key: n for n,key in enumerate(options.get('entities',[]))}
    visible=set(order)
    controls=set(options.get('controls',[])) & visible
    ThreadingHTTPServer(('0.0.0.0',8099),Panel).serve_forever()
