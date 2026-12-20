import io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock
import panel as p

class PanelTest(unittest.TestCase):
    def setUp(self):
        root=tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        p.shared=Path(root.name)/'layout.json'
        p.selection=Path(root.name)/'selection.json'
        p.visible={'sensor.a','light.a'}
        p.order=dict.fromkeys(p.visible)
        p.extra=[]
        p.controls=set()
        p.pictures=set()
        p.discovery=True
        p.last_refresh=p.stamp=0
        p.api=Mock(return_value=[dict(entity_id=i,state='on',attributes={'device_class':'temperature','secret':'private'}) for i in ['sensor.a','sensor.b','light.a','person.test']])
    def call(self,path,obj=None,host='172.30.32.2'):
        h=object.__new__(p.Panel)
        h.path=path
        h.client_address=(host,1)
        raw=json.dumps(obj).encode()
        h.rfile=io.BytesIO(raw)
        h.headers={'Content-Length':len(raw),'X-Panel':'1'}
        h.reply=Mock()
        h.handle_panel(obj is not None)
        return h.reply.call_args.args
    def test_isolation(self):
        self.assertEqual(self.call('/dashboard',host='127.0.0.1')[0],403)
        self.assertEqual(self.call('/picture/camera.test')[0],403)
        self.assertEqual(self.call('/control',dict(id='light.a',action='on'))[0],403)
        self.assertEqual(self.call('/history',dict(id='sensor.b',hours=1))[0],403)
        self.assertNotIn('private',str(self.call('/dashboard')))
        self.assertNotIn('person.test',str(self.call('/catalog')))
    def test_selection(self):
        self.assertEqual(self.call('/select',dict(add=['person.test'],remove=[]))[0],403)
        self.assertEqual(self.call('/select',dict(add=['sensor.b'],remove=[]))[0],200)
        self.assertEqual(len(self.call('/dashboard')[1]['rows']),3)
        self.assertEqual(self.call('/select',dict(add=[],remove=['sensor.b']))[0],200)
        self.assertEqual(len(self.call('/dashboard')[1]['rows']),2)
    def test_layout(self):
        obj=dict(tiles={'sensor.a':{'size':'wide'},'person.test':{}},order=['sensor.a','person.test'],fav=[],density=241)
        self.assertEqual(self.call('/layout',obj)[0],200)
        self.assertNotIn('person.test',str(self.call('/layout')))
        self.assertEqual(self.call('/layout')[1]['tiles']['sensor.a']['size'],'wide')
        self.assertEqual(self.call('/layout',dict(obj,density=1))[0],400)
    def test_control(self):
        p.controls={'light.a'}
        self.assertEqual(self.call('/control',dict(id='light.a',action='on'))[0],200)
        self.assertEqual(p.api.call_args.args[0],'services/light/turn_on')
        self.assertEqual(self.call('/control',dict(id='light.a',action='wake'))[0],403)

if __name__=='__main__': unittest.main()
