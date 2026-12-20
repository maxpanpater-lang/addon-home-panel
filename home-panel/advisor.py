"""One-shot group recommendations. No entity identifiers or values in model requests."""
import ipaddress
import urllib.error
import hashlib
import json
import re
import threading
import time
import urllib.parse
import urllib.request
from radar import DirectOnly

gate = threading.Lock()
last = -float('inf')
classes = set('temperature humidity battery power energy voltage current pressure illuminance carbon_dioxide pm25 moisture volume speed distance duration'.split())
domains = set('weather vacuum light fan switch climate camera cover media_player binary_sensor sensor button update'.split())

def features(rows):
    devices, rooms = {}, {}
    result = []
    for n, row in enumerate(rows):
        domain = row['id'].split('.')[0]
        metric = row.get('kind')
        text = (row['id']+' '+row['name']).lower().replace('_',' ')
        hints = [tag for tag in ('cpu','gpu','ram','memory','phone','pc','desktop','battery','akku','robot','vacuum','clean','wake','humidity','power','energy','solar','pv','temperature','light','heating','charger','network') if re.search(r'\b'+tag+r'\b',text)]
        result.append(dict(index=n,domain=domain if domain in domains else 'other',
            metric=metric if metric in classes else 'other',hints=hints,
            device=devices.setdefault(row['device'],len(devices)+1) if row.get('device') else 0,
            room=rooms.setdefault(row['area'],len(rooms)+1) if row.get('area') else 0))
    return result

def endpoint(options, mode):
    if mode=='cloud' and (options.get('openai_key') or '').strip():
        return 'https://api.openai.com/v1/chat/completions'
    if mode=='local' and options.get('ollama_url'):
        u=urllib.parse.urlsplit(options['ollama_url'])
        addr=ipaddress.ip_address(u.hostname)
        if (u.scheme in ('http','https') and u.netloc==str(addr)+':11434' and u.path in ('','/')
            and not u.query and not u.fragment and any(addr in ipaddress.ip_network(net) for net in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))):
            return u.scheme+'://'+u.netloc+'/api/chat'
    raise ValueError()

SCHEMA = {'type':'object','additionalProperties':False,'required':['groups'],
          'properties':{'groups':{'type':'array','items':{'type':'array','items':{'type':'integer'}}}}}
PROMPT = ('Group home dashboard entries by device, then related metrics in the same room. '
          'Zero for room or device means unknown. Indexes start at zero. Put the primary item first. '
          'Do not merge unrelated appliances or different rooms. Skip diagnostics and singletons. '
          'Respond with JSON containing groups of 2 to 10 indexes each. Use each index at most once. '
          'Example: {"groups":[[1,2],[0,3]]}. If none match return {"groups":[]}.')
SAMPLE = [dict(index=i,domain='sensor',metric=k,hints=[k],device=1,room=1)
          for i,k in enumerate(('temperature','humidity'))]

def model(options,mode):
    return ((options.get('openai_model') or '').strip() or 'gpt-4o-mini') if mode=='cloud' else ((options.get('ollama_model') or '').strip() or 'llama3.2')

def providers(options):
    result={}
    for mode in ('local','cloud'):
        try:
            endpoint(options,mode)
            if re.fullmatch(r'[A-Za-z0-9._:/-]{1,120}',model(options,mode)):
                result[mode]=model(options,mode)
        except (ValueError,TypeError):
            pass
    return result

def prepare(rows,options,mode,sample=False):
    data=SAMPLE if sample else features(rows)
    payload=dict(model=model(options,mode),stream=False,messages=[
        dict(role='system',content=PROMPT),dict(role='user',content=json.dumps(data,separators=(',',':')))])
    if mode=='cloud':
        if payload['model'].startswith('gpt-6-luna'): payload.update(reasoning_effort='none')
        payload.update(store=False,max_completion_tokens=120 if sample else 3200,
            response_format=dict(type='json_schema',json_schema=dict(name='home_panel_groups',strict=True,schema=SCHEMA)))
    else:
        payload.update(format=SCHEMA,options=dict(temperature=0,num_ctx=16384))
    return payload

def fingerprint(payload):
    return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()

def validate(reply,mode,count):
    if mode=='cloud':
        choice=reply['choices'][0]
        if choice.get('finish_reason')!='stop': raise ValueError()
        message=choice['message']
    else:
        message=reply['message']
    if message.get('refusal'): raise ValueError()
    obj=json.loads(message['content'])
    if type(obj)!=dict or set(obj)!= {'groups'} or type(obj['groups'])!=list: raise ValueError()
    used=set()
    for g in obj['groups']:
        if type(g)!=list or not 2<=len(g)<=10: raise ValueError()
        for i in g:
            if type(i)!=int or not 0<=i<count or i in used: raise ValueError()
            used.add(i)
    return obj

MODEL_URL='https://api.openai.com/v1/models'
model_lock=threading.Lock()
catalog=()
last_check=-float('inf')
REASONS={
    'credit_balance_exhausted':'balance','organization_spend_limit_exceeded':'org',
    'project_spend_limit_exceeded':'project','api_key_spend_limit_exceeded':'keylimit',
    'organization_usage_limit_exceeded':'usage','rate_limit_exceeded':'rate',
    'rate_limit_error':'rate','insufficient_quota':'quota','model_not_found':'model',
    'invalid_api_key':'auth','billing_hard_limit_reached':'billing',
    'context_length_exceeded':'context','tokens':'rate','requests':'rate',
    'unsupported_parameter':'format','unsupported_value':'format'
}

def provider_failure(err):
    reason={400:'format',401:'auth',403:'access',404:'model',429:'unknown429'}.get(err.code,'provider')
    result={'status':err.code}
    try:
        detail=json.loads(err.read(32768))['error']
        for field in ('code','type'):
            key=detail.get(field)
            if key in REASONS:
                reason=REASONS[key]
                result['code']=key
                break
    except Exception:
        pass
    retry=(err.headers or {}).get('Retry-After','')
    if isinstance(retry,str) and retry.isdigit() and len(retry)<7:
        result['seconds']=int(retry)
    return 502,dict(result,reason=reason)

def candidate(name):
    return (isinstance(name,str) and re.fullmatch(r'gpt-(?:4o|4\.1|[56])[a-z0-9.-]{0,80}',name)
            and not re.search(r'audio|realtime|transcri|tts|image|search|computer|codex|deep-research|chat-latest|instruct|video|pro(?:-|$)',name))

def list_models(options,force):
    global catalog,last_check
    with model_lock:
        age=time.monotonic()-last_check
        if age>=300 or (force and age>=5) or not catalog:
            req=urllib.request.Request(MODEL_URL,headers={'Authorization':'Bearer '+options['openai_key'].strip()})
            try:
                with urllib.request.build_opener(DirectOnly()).open(req,timeout=12) as res:
                    items=json.loads(res.read(1048576))['data']
                if not isinstance(items,list): raise ValueError()
                catalog=tuple(sorted({i['id'] for i in items if isinstance(i,dict) and candidate(i.get('id'))}))
                last_check=time.monotonic()
            except urllib.error.HTTPError as err:
                return provider_failure(err)
            except (TimeoutError,OSError):
                return 502,{'reason':'network'}
            except Exception:
                return 502,{'reason':'invalid'}
        preference=[(options.get('openai_model') or '').strip(),'gpt-6-luna','gpt-4.1-mini','gpt-4o-mini','gpt-5-mini']
        selected=next((m for m in preference if m in catalog),'')
        return 200,dict(connected=True,models=list(catalog),selected=selected)

def recommend(msg, rows, options):
    global last
    action=msg.get('action')
    mode=msg.get('mode')
    if mode not in ('local','cloud') or mode not in providers(options): return 403,{'reason':'setup'}
    if action not in ('preview','test','analyze','models'): return 400,{}
    if action!='preview' and msg.get('consent') is not True: return 403,{'reason':'consent'}
    if mode=='cloud':
        if action in ('test','models'): return list_models(options,action=='test')
        requested=msg.get('model')
        if requested is not None:
            if requested not in catalog: return 409,{'reason':'model'}
            options=dict(options,openai_model=requested)
    elif action=='models': return 400,{}
    sample=action=='test'
    if not sample and (not 2<=len(rows)<=250 or msg.get('ids')!=[r['id'] for r in rows]):
        return 409,{'reason':'changed'}
    payload=prepare(rows,options,mode,sample)
    if action=='preview': return 200,dict(payload=payload,revision=fingerprint(payload))
    if not sample and msg.get('revision')!=fingerprint(payload): return 409,{'reason':'changed'}
    if not gate.acquire(False): return 429,{'reason':'busy'}
    try:
        now=time.monotonic()
        if now-last<60: return 429,{'reason':'busy','seconds':max(1,int(60-(now-last)+.99))}
        last=now
        headers={'Content-Type':'application/json'}
        if mode=='cloud': headers['Authorization']='Bearer '+options['openai_key'].strip()
        req=urllib.request.Request(endpoint(options,mode),data=json.dumps(payload).encode(),headers=headers)
        with urllib.request.build_opener(DirectOnly()).open(req,timeout=45) as response:
            result=validate(json.loads(response.read(262144)),mode,2 if sample else len(rows))
        if sample: return 200,dict(connected=True,model=payload['model'])
        return 200,result
    except urllib.error.HTTPError as err:
        return provider_failure(err)
    except (TimeoutError,urllib.error.URLError,OSError):
        return 502,{'reason':'network'}
    except Exception:
        return 502,{'reason':'invalid'}
    finally:
        gate.release()
