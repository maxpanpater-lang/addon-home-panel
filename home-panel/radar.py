"""Opt-in aircraft lookup. No Home Assistant credentials leave the instance."""
import json
import math
import threading
import time
import urllib.request

gate=threading.Lock()
last=-math.inf
cached=None

class DirectOnly(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None

def number(v):
    if isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v):
        return v
    return None

def nearest(rows,lat,lon):
    planes={}
    for row in rows:
        if not isinstance(row,dict): continue
        y,x=number(row.get('lat')),number(row.get('lon'))
        if y is None or x is None or abs(y)>90 or abs(x)>180: continue
        if row.get('alt_baro')=='ground' or row.get('category') in ('C1','C2','C3'): continue
        age=number(row.get('seen_pos',row.get('seen',0)))
        if age is None or age>90: continue
        a,b,d=map(math.radians,(lat,y,x-lon))
        h=math.sin((b-a)/2)**2+math.cos(a)*math.cos(b)*math.sin(d/2)**2
        km=12742*math.asin(math.sqrt(min(1,h)))
        bearing=math.degrees(math.atan2(math.sin(d)*math.cos(b),math.cos(a)*math.sin(b)-math.sin(a)*math.cos(b)*math.cos(d)))%360
        key=str(row.get('hex') or row.get('r') or (x,y))
        if key in planes and planes[key]['age']<=age: continue
        alt=number(row.get('alt_baro'))
        if alt is None: alt=number(row.get('alt_geom'))
        planes[key]=dict(km=round(km,2),bearing=round(bearing)%360,age=age,
            flight=str(row.get('flight') or '').strip()[:12] or str(row.get('r') or row.get('hex') or '—')[:12],
            model=str(row.get('t') or '—')[:12],alt=alt,knots=number(row.get('gs')),track=number(row.get('track')))
    return sorted(planes.values(),key=lambda x:x['km'])[:5]

def lookup(msg,api):
    global last,cached
    if msg.get('consent') is not True: return 403,{}
    if msg.get('source')=='ha':
        pos=api('config')
        lat,lon=number(pos.get('latitude')),number(pos.get('longitude'))
    elif msg.get('source')=='manual':
        lat,lon=number(msg.get('lat')),number(msg.get('lon'))
    else: return 400,{}
    if lat is None or lon is None or abs(lat)>90 or abs(lon)>180: return 400,{}
    key=(round(lat,1),round(lon,1))
    with gate:
        now=time.monotonic()
        if now-last<60:
            if cached and cached[0]==key: return 200,dict(planes=nearest(cached[1],lat,lon),time=cached[2])
            return 429,{'retry':math.ceil(60-(now-last))}
        last=now
        cached=None
        url='https://api.adsb.lol/v2/point/{:.1f}/{:.1f}/100'.format(*key)
        req=urllib.request.Request(url,headers={'User-Agent':'HomePanelCommunity/2.1','Accept':'application/json'})
        try:
            with urllib.request.build_opener(DirectOnly()).open(req,timeout=9) as r:
                body=json.loads(r.read(4194304))
            if not isinstance(body.get('ac'),list): raise ValueError()
            result={'planes':nearest(body['ac'],lat,lon),'time':int(time.time())}
            cached=(key,body['ac'],result['time'])
            return 200,result
        except Exception:
            return 503,{}
