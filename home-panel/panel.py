import os,json,urllib.request as http
import re,time,threading
import math
import radar,advisor
options={}
landscape='hills'
south=False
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
shared=Path('/data/layout.json')
events=threading.Condition()
revision=0
streaming=False
recent={}
last_refresh=0
snapshot_lock=threading.Lock()

def notify_change():
    global revision
    with events:
        revision+=1
        events.notify_all()

def listen():
    global streaming,recent,last_refresh
    from websockets.sync.client import connect
    while True:
        try:
            with connect('ws://supervisor/core/websocket',proxy=None,open_timeout=8,
                         close_timeout=2,max_size=8*1024*1024) as ws:
                def receive(): return json.loads(ws.recv(timeout=65))
                if receive()['type']!='auth_required': raise ValueError()
                ws.send(json.dumps(dict(type='auth',access_token=os.environ['SUPERVISOR_TOKEN'])))
                if receive()['type']!='auth_ok': raise ValueError()
                ws.send(json.dumps(dict(id=1,type='subscribe_events',event_type='state_changed')))
                if not receive().get('success'): raise ValueError()
                with snapshot_lock:
                    recent={x['entity_id']:x for x in api('states') if x['entity_id'] in visible or x['entity_id'] in extra or (discovery and x['entity_id']=='sun.sun')}
                    last_refresh=time.monotonic()
                    streaming=True
                notify_change()
                while True:
                    try:
                        event=receive().get('event',{}).get('data',{})
                    except TimeoutError:
                        if not ws.ping().wait(8): raise ConnectionError()
                        continue
                    i=event.get('entity_id')
                    if i not in visible and i not in extra and not (discovery and i=='sun.sun'): continue
                    with snapshot_lock:
                        if event.get('new_state'): recent[i]=event['new_state']
                        else: recent.pop(i,None)
                    notify_change()
        except Exception:
            streaming=False
            notify_change()
            time.sleep(10)

def snapshot():
    global last_refresh,recent
    with snapshot_lock:
        if not last_refresh or time.monotonic()-last_refresh>(300 if streaming else 3):
            recent={x['entity_id']:x for x in api('states') if x['entity_id'] in visible or x['entity_id'] in extra or (discovery and x['entity_id']=='sun.sun')}
            last_refresh=time.monotonic()
        return recent.copy()

def clean_layout(obj):
    allowed=visible|set(extra if discovery else [])
    if not isinstance(obj,dict): raise ValueError()
    density=obj.get('density')
    if density not in (195,241,305): raise ValueError()
    out={'density':density,'tiles':{}}
    for key in ('order','fav'):
        values=obj.get(key)
        if not isinstance(values,list) or not all(isinstance(i,str) for i in values): raise ValueError()
        out[key]=list(dict.fromkeys(i for i in values if i in allowed))
    for i,settings in obj['tiles'].items():
        if i not in allowed: continue
        if not isinstance(settings,dict): raise ValueError()
        name=settings.get('name','')
        size=settings.get('size','auto')
        power=settings.get('power','')
        if not isinstance(name,str) or len(name)>55 or size not in ('auto','small','wide','full'): raise ValueError()
        out['tiles'][i]={'name':name,'size':size,'power':power if power in allowed or power=='none' else ''}
    board=obj.get('board',{})
    if isinstance(board,dict) and board.get('mode') in ('free','fine','fixed'):
        frames={}
        for i,f in board.get('frames',{}).items():
            if i in allowed and isinstance(f,dict) and all(type(f.get(k)) in (int,float) and 0<=f[k]<=50000 for k in ('x','y','w','h','z')):
                frames[i]={k:f[k] for k in ('x','y','w','h','z')}
        out['board']=dict(mode=board['mode'],frames=frames,hidden=[i for i in board.get('hidden',[]) if i in allowed],widgets=[],shared=True)
    return out
domains={'weather','vacuum','light','fan','switch','climate','camera','cover','media_player','update'}
classes={'temperature','humidity','battery','power','energy','pressure','illuminance','carbon_dioxide','pm25','atmospheric_pressure','water'}

def eligible(x):
    i=x['entity_id']
    if not re.fullmatch(r'[a-z_]+\.[a-z0-9_]+',i): return False
    d=i.split('.')[0]
    c=x['attributes'].get('device_class')
    return (d in domains or (d=='sensor' and c in classes) or
            (d=='sensor' and re.search(r'_(filter_remaining|cleaning_time|cleaning_area|filter_life|cpu_usage|gpu_usage|ram_usage)$',i)) or
            (d=='binary_sensor' and c in ('motion','occupancy','window','door','plug','battery_charging','connectivity','problem','smoke','moisture','safety')))

def registry(ids,force=False):
    global metadata,stamp
    if not force and time.monotonic()<stamp: return metadata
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
    version=revision
    states={x['entity_id']:x for x in api('states')} if catalog else snapshot() if visible or discovery else {}
    candidates={i for i,x in states.items() if discovery and eligible(x)}
    with lock:
        chosen=list(order)+[i for i in extra if i in candidates and i not in visible]
        meta=registry(sorted(candidates|visible),catalog)
    rows=[]
    for i in (sorted(candidates|visible) if catalog else chosen):
        x=states.get(i,{'state':'unavailable','attributes':{}})
        a=x['attributes']
        area,device,title=meta.get(i,(None,None,None))
        item=dict(id=i,name=a.get('friendly_name') or i,area=area,device=device,title=title,
                  kind=a.get('device_class'),fixed=i in visible,selected=i in chosen,
                  offline=x['state'] in ('unknown','unavailable'))
        if not catalog:
            item.update(state=x['state'],unit=a.get('unit_of_measurement') or '',control=i in controls,
                        picture=i in pictures,last=x.get('last_changed'))
            if i.startswith(('weather.','climate.')):
                item.update(temp=a.get('current_temperature',a.get('temperature')),tempUnit=a.get('temperature_unit','°C'),humidity=a.get('humidity'))
        rows.append(item)
    if catalog:
        for item in rows:
            item['available_update']=item['id'].startswith('update.') and states.get(item['id'],{}).get('state')=='on'
    solar=states.get('sun.sun',{}).get('attributes',{}) if discovery else {}
    return dict(rows=rows,landscape=landscape,south=south,solar={k:solar[k] for k in ('azimuth','elevation') if isinstance(solar.get(k),(float,int))},
                providers=list(advisor.providers(options)),models=advisor.providers(options),sun=states.get('sun.sun',{}).get('state') if discovery else None,discovery=discovery,registry=bool(meta),live=streaming,revision=version)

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
        obj=json.loads(raw)
        if not isinstance(obj,dict): raise ValueError()
        return obj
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
        global last_refresh,stamp
        if self.client_address[0]!='172.30.32.2':
            return self.reply(403,{})
        route = self.path.partition('?')[0]
        if not post and route=='/':
            return self.reply(200,Path('index.html').read_bytes(),'text/html; charset=utf-8')
        try:
            if post and route=='/recommend' and self.headers.get('X-Panel')=='1':
                msg=self.payload(65536)
                rows=[] if msg.get('action') in ('test','models') else dashboard()['rows']
                return self.reply(*advisor.recommend(msg,rows,options))
            if post and route=='/flights' and self.headers.get('X-Panel')=='1':
                return self.reply(*radar.lookup(self.payload(512),api))
            if not post and route.startswith('/picture/'):
                entity=route[9:]
                if entity not in pictures or not re.fullmatch(r'camera\.[a-z0-9_]+',entity):
                    return self.reply(403,{})
                req=http.Request('http://supervisor/core/api/camera_proxy/'+entity,
                    headers={'Authorization':'Bearer '+os.environ['SUPERVISOR_TOKEN']})
                with http.urlopen(req,timeout=8) as response:
                    mime=response.headers.get_content_type()
                    if mime not in ('image/jpeg','image/webp','image/png'): return self.reply(415,{})
                    body=response.read(8388609)
                    if len(body)>8388608: return self.reply(413,{})
                    return self.reply(200,body,mime)
            if not post and route=='/layout':
                with lock:
                    layout=clean_layout(json.loads(shared.read_text())) if shared.exists() else None
                return self.reply(200,layout)
            if post and route=='/layout' and self.headers.get('X-Panel')=='1':
                msg=self.payload(131072)
                with lock:
                    tmp=shared.with_suffix('.tmp')
                    tmp.write_text(json.dumps(clean_layout(msg)))
                    tmp.replace(shared)
                return self.reply(200,{'ok':True})
            if post and route=='/changes' and self.headers.get('X-Panel')=='1':
                seen=self.payload(128)['revision']
                with events:
                    events.wait_for(lambda: revision!=seen,timeout=12 if streaming else 4)
                return self.reply(200,{'revision':revision})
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
                    stamp=0
                with snapshot_lock: last_refresh=0
                notify_change()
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
                commands={'light':{'on':'turn_on','off':'turn_off'},'switch':{'on':'turn_on','off':'turn_off'},
                          'fan':{'on':'turn_on','off':'turn_off'},
                          'vacuum':{'start':'start','pause':'pause','dock':'return_to_base'}}
                if domain=='button' and i.endswith('_wake_on_lan'): commands['button']={'wake':'press'}
                if i not in controls or action not in commands.get(domain,{}):
                    return self.reply(403,{})
                api('services/'+domain+'/'+commands[domain][action],json.dumps({'entity_id':i}).encode())
                with snapshot_lock: last_refresh=0
                notify_change()
                return self.reply(200,{})
            self.reply(404,{})
        except (ValueError,TypeError,KeyError,AttributeError):
            self.reply(400,{'error':'Invalid request'})
        except PermissionError:
            self.reply(507,{'error':'Storage unavailable'})
        except Exception:
            self.reply(502,{'error':'Request failed'})
    def do_GET(self): self.handle_panel(False)
    def do_POST(self): self.handle_panel(True)
if __name__=='__main__':
    options=json.loads(Path('/data/options.json').read_text())
    discovery=options.get('discovery') is True
    if discovery:
        try:
            geo=api('config')
            elevation=float(geo['elevation'])
            south=float(geo['latitude'])<0
            latitude=abs(float(geo['latitude']))
            landscape='hills' if elevation>500 or latitude>65 else 'beach' if elevation<20 and latitude<35 else 'field'
            del geo
        except Exception: pass
    if discovery and selection.exists(): extra=json.loads(selection.read_text())
    order={key: n for n,key in enumerate(options.get('entities',[]))}
    visible=set(order)
    controls=set(options.get('controls',[])) & visible
    pictures=set(options.get('pictures',[])) & visible
    threading.Thread(target=listen,daemon=True).start()
    ThreadingHTTPServer(('0.0.0.0',8099),Panel).serve_forever()
