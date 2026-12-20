import io,json,unittest
from unittest.mock import patch
import advisor


class Advice(unittest.TestCase):
    def setUp(self):
        advisor.last=-float('inf')
        advisor.catalog=()
        advisor.last_check=-float('inf')
        self.rows=[dict(id='sensor.private_pc_'+str(i),name='Private phone',state='Secret',area='Bedroom',device='Private id',kind='temperature') for i in range(2)]
        self.msg=dict(consent=True,action='analyze',ids=[x['id'] for x in self.rows],mode='cloud')
        self.opts=dict(openai_key='test-only')
        self.msg['revision']=advisor.fingerprint(advisor.prepare(self.rows,self.opts,'cloud'))
        p=patch('advisor.urllib.request.build_opener')
        self.http=p.start().return_value.open
        self.addCleanup(p.stop)

    def reply(self,groups):
        msg=dict(content=json.dumps(dict(groups=groups)))
        body=dict(choices=[dict(message=msg,finish_reason='stop')]) if self.msg['mode']=='cloud' else dict(message=msg)
        self.http.return_value=io.BytesIO(json.dumps(body).encode())
        return advisor.recommend(self.msg,self.rows,self.opts)

    def test_denial(self):
        for arg in [dict(consent=False),dict(ids=[]),dict(mode='local')]:
            self.assertNotEqual(advisor.recommend(dict(self.msg,**arg),self.rows,self.opts)[0],200)
        self.http.assert_not_called()

    def test_data_minimization(self):
        self.assertEqual(self.reply([[0,1]]),(200,{'groups':[[0,1]]}))
        req=self.http.call_args.args[0]
        self.assertEqual(req.full_url,'https://api.openai.com/v1/chat/completions')
        for word in ('private','bedroom','secret','test-only','sensor.'):
            self.assertNotIn(word,req.data.decode().lower())
        self.assertEqual(self.reply([])[0],429)
        self.http.assert_called_once()

    def test_untrusted_group(self):
        for groups in ([[0,0]],[[0,2]],[[False,1]],[[0,'1']],[[1,0],[1,0]]):
            advisor.last=-float('inf')
            self.assertEqual(self.reply(groups)[0],502)

    def test_lan(self):
        for u in ['http://127.0.0.1:11434','http://example.org','https://10.1.1.1:11434/path']:
            with self.assertRaises(ValueError): advisor.endpoint({'ollama_url':u},'local')
        self.msg['mode']='local'
        self.opts['ollama_url']='http://192.168.3.4:11434'
        self.msg["revision"]=advisor.fingerprint(advisor.prepare(self.rows,self.opts,"local"))
        self.assertEqual(self.reply([[1,0]])[0],200)
        self.assertFalse(self.http.call_args.args[0].has_header('Authorization'))


    def test_preview(self):
        code,data=advisor.recommend(dict(self.msg,action='preview',consent=False),self.rows,self.opts)
        self.assertEqual(code,200)
        self.http.assert_not_called()
        self.assertEqual(data['revision'],self.msg['revision'])
        self.assertNotIn('test-only',json.dumps(data))
        self.assertTrue(data['payload']['response_format']['json_schema']['strict'])
        self.assertFalse(data['payload']['store'])
        self.rows[0]['kind']='energy'
        self.assertEqual(advisor.recommend(self.msg,self.rows,self.opts)[0],409)
        self.http.assert_not_called()

    def test_probe(self):
        self.http.return_value=io.BytesIO(json.dumps(dict(data=[{'id':i} for i in ['gpt-6-luna','gpt-4o-mini','gpt-4o-audio','other']])).encode())
        for action in ['models','test']:
            code,data=advisor.recommend(dict(action=action,mode='cloud',consent=True),[],self.opts)
            self.assertEqual(code,200)
            self.assertEqual(data['models'],['gpt-4o-mini','gpt-6-luna'])
            self.assertEqual(data['selected'],'gpt-6-luna')
        self.http.assert_called_once()
        req=self.http.call_args.args[0]
        self.assertEqual(req.full_url,'https://api.openai.com/v1/models')
        self.assertEqual(req.get_method(),'GET')
        self.assertIsNone(req.data)
        self.assertEqual(req.get_header('Authorization'),'Bearer test-only')

    def test_selection(self):
        advisor.catalog=('gpt-6-luna','gpt-4o-mini')
        msg=dict(self.msg,model='gpt-6-luna',action='preview')
        code,data=advisor.recommend(msg,self.rows,self.opts)
        self.assertEqual(code,200)
        self.assertEqual(data['payload']['model'],'gpt-6-luna')
        self.assertEqual(data['payload']['reasoning_effort'],'none')
        self.assertEqual(advisor.recommend(dict(msg,model='invalid'),self.rows,self.opts)[0],409)
        self.assertEqual(advisor.recommend(dict(msg,action='analyze'),self.rows,self.opts)[0],409)
        self.http.assert_not_called()

    def test_limits(self):
        from urllib.error import HTTPError
        for code,reason in [('insufficient_quota','quota'),('project_spend_limit_exceeded','project'),('credit_balance_exhausted','balance'),('rate_limit_exceeded','rate'),('api_key_spend_limit_exceeded','keylimit'),('organization_spend_limit_exceeded','org'),('organization_usage_limit_exceeded','usage')]:
            body=io.BytesIO(json.dumps(dict(error=dict(code=code,type='insufficient_quota',message='secret'))).encode())
            err=HTTPError('test',429,'secret',{'Retry-After':'18'},body)
            self.assertEqual(advisor.provider_failure(err),(502,dict(reason=reason,code=code,status=429,seconds=18)))

    def test_safe_errors(self):
        from urllib.error import HTTPError
        for code,reason in [(401,'auth'),(403,'access'),(404,'model'),(429,'unknown429'),(400,'format')]:
            advisor.last=-float('inf')
            self.http.side_effect=HTTPError('test',code,'test-only',{},None)
            self.assertEqual(advisor.recommend(self.msg,self.rows,self.opts),(502,{'reason':reason,'status':code}))

    def test_bad_reply(self):
        for response in [dict(choices=[]),dict(choices=[dict(finish_reason='length')]),dict(choices=[dict(finish_reason='stop',message={'refusal':'No'})])]:
            advisor.last=-float('inf')
            self.http.return_value=io.BytesIO(json.dumps(response).encode())
            self.assertEqual(advisor.recommend(self.msg,self.rows,self.opts),(502,{'reason':'invalid'}))
