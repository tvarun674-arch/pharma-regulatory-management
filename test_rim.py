import unittest,tempfile,os,threading,json,urllib.request
from http.server import ThreadingHTTPServer
from rim import RIM
from app import handler
class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.r=RIM(os.path.join(self.tmp.name,"db"))
        self.r.product("P","Sample")
        self.r.rule("IN",["M1/local"])
        self.s=self.r.submission("P","IN")["id"]
    def tearDown(self): self.tmp.cleanup()
    def test_lifecycle(self):
        with self.assertRaises(ValueError): self.r.transition(self.s,"submitted")
        self.r.document(self.s,"M1/local","v1")
        self.r.approve_document(self.s,"M1/local",1)
        self.r.document(self.s,"M1/local","v2")
        self.assertFalse(self.r.report()["submissions"][0]["ready"])
        with self.assertRaises(ValueError): self.r.approve_document(self.s,"M1/local",1)
        self.r.approve_document(self.s,"M1/local",2)
        self.r.transition(self.s,"submitted")
        self.r.transition(self.s,"review")
        self.r.transition(self.s,"approved","2020-01-01","2021-01-01")
        self.assertTrue(RIM(self.r.path).report()["submissions"][0]["renewal_due"])
        with self.assertRaises(ValueError): self.r.document(self.s,"M1/local","v3")
    def test_commitments(self):
        i=self.r.commitment(self.s,"Follow up","2000-01-01")["id"]
        self.assertTrue(self.r.report()["commitments"][0]["overdue"])
        self.r.close(i)
        self.assertFalse(self.r.report()["commitments"][0]["overdue"])
        self.r.correspondence(self.s,"incoming","Query")
        self.assertEqual(len(self.r.report()["correspondence"]),1)
    def test_rules(self):
        with self.assertRaises(ValueError): self.r.rule("X",["../bad"])
        self.r.rule("IN",["M1/local","M3/quality"])
        self.assertEqual(self.r.report()["submissions"][0]["missing"],["M1/local","M3/quality"])
    def test_http(self):
        s=ThreadingHTTPServer(("127.0.0.1",0),handler(self.r))
        t=threading.Thread(target=s.serve_forever,daemon=True);t.start()
        base="http://127.0.0.1:"+str(s.server_port)
        def call(p,d=None):
            req=urllib.request.Request(base+p,data=None if d is None else json.dumps(d).encode(),headers={"Content-Type":"application/json"})
            with urllib.request.urlopen(req,timeout=3) as r: return r.status,r.read()
        try:
            self.assertEqual(call("/")[0],200)
            self.assertEqual(call("/document",{"sub":self.s,"path":"M1/local","body":"Test"})[0],200)
            self.assertEqual(len(json.loads(call("/report")[1])["documents"]),1)
        finally: s.shutdown();s.server_close();t.join()
