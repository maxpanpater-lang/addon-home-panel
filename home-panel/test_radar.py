import io,json,unittest
from unittest.mock import Mock,patch
import radar

class RadarTest(unittest.TestCase):
    def setUp(self):
        radar.cached=None
        radar.last=float('-inf')
        self.api=Mock(return_value=dict(latitude=10.034,longitude=20.042))
        self.msg=dict(consent=True,source='ha')
        self.opener=patch('radar.urllib.request.build_opener')
        self.request=self.opener.start().return_value.open
        self.addCleanup(self.opener.stop)
        self.request.side_effect=lambda *a,**kw:io.BytesIO(json.dumps({'ac':[dict(lat=10,lon=20)]}).encode())

    def test_denied(self):
        for choice in [False,None,1,'true']:
            self.assertEqual(radar.lookup(dict(self.msg,consent=choice),self.api)[0],403)
        self.assertEqual(radar.lookup(dict(consent=True,source='manual',lat=91,lon=1),self.api)[0],400)
        self.api.assert_not_called()
        self.request.assert_not_called()

    @patch('radar.time.monotonic',side_effect=[0,5,59.9,60])
    def test_shared_rate_and_precision(self,clock):
        code,data=radar.lookup(self.msg,self.api)
        self.assertEqual(code,200)
        req=self.request.call_args.args[0]
        self.assertEqual(req.full_url,'https://api.adsb.lol/v2/point/10.0/20.0/100')
        self.assertFalse(req.has_header('Authorization'))
        msg=dict(source='manual',lat=10,lon=20,consent=True)
        other=radar.lookup(msg,self.api)[1]
        self.assertNotEqual(data['planes'][0]['km'],other['planes'][0]['km'])
        self.assertEqual(radar.lookup(dict(msg,lat=12),self.api)[0],429)
        self.assertEqual(self.request.call_count,1)
        self.assertEqual(radar.lookup(self.msg,self.api)[0],200)
        self.assertEqual(self.request.call_count,2)

    def test_failure_throttled(self):
        self.request.side_effect=TimeoutError()
        self.assertEqual(radar.lookup(self.msg,self.api)[0],503)
        self.assertEqual(radar.lookup(self.msg,self.api)[0],429)
        self.request.assert_called_once()

    def test_closest(self):
        rows=[dict(hex=str(i),lat=i/100,lon=0) for i in range(7,0,-1)]
        rows.extend([rows[1],dict(lat=0,lon=0,alt_baro='ground'),dict(lat=0,lon=0,seen_pos=105),{}])
        self.assertEqual([x['flight'] for x in radar.nearest(rows,0,0)],list('12345'))
