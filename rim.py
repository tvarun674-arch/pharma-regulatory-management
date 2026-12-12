import sqlite3,json
from datetime import date
from contextlib import contextmanager
from engine import readiness
class RIM:
    def __init__(self,path):
        self.path=path
        with self.db() as c:
            c.executescript("""CREATE TABLE IF NOT EXISTS products(id TEXT PRIMARY KEY,name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS rules(country TEXT PRIMARY KEY,required TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS submissions(id INTEGER PRIMARY KEY,product TEXT NOT NULL REFERENCES products(id),country TEXT NOT NULL REFERENCES rules(country),state TEXT NOT NULL,approval TEXT,renewal TEXT);
CREATE TABLE IF NOT EXISTS documents(sub INTEGER REFERENCES submissions(id),path TEXT,version INTEGER,body TEXT,approved INTEGER DEFAULT 0,PRIMARY KEY(sub,path,version));
CREATE TABLE IF NOT EXISTS commitments(id INTEGER PRIMARY KEY,sub INTEGER REFERENCES submissions(id),description TEXT,due TEXT,closed INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS correspondence(id INTEGER PRIMARY KEY,sub INTEGER REFERENCES submissions(id),direction TEXT,body TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,sub INTEGER,action TEXT,detail TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);""")
            for country,required in {"US":["M1/admin","M2/summary","M3/quality","M4/nonclinical","M5/clinical"],"IN":["M1/local","M2/summary","M3/quality"],"EU":["M1/regional","M2/summary","M3/quality","M5/clinical"]}.items():
                c.execute("INSERT OR IGNORE INTO rules VALUES(?,?)",(country,json.dumps(required)))
    @contextmanager
    def db(self):
        c=sqlite3.connect(self.path);c.row_factory=sqlite3.Row;c.execute("PRAGMA foreign_keys=ON")
        try:
            with c: yield c
        finally: c.close()
    def log(self,c,sub,action,detail):
        c.execute("INSERT INTO audit(sub,action,detail) VALUES(?,?,?)",(sub,action,json.dumps(detail)))
    def get(self,c,sub):
        row=c.execute("SELECT * FROM submissions WHERE id=?",(sub,)).fetchone()
        if not row: raise ValueError("Unknown submission")
        return row
    def product(self,id,name):
        if not all(isinstance(x,str) and x.strip() for x in (id,name)): raise ValueError("Product fields required")
        with self.db() as c: c.execute("INSERT INTO products VALUES(?,?)",(id,name))
        return {"id":id}
    def rule(self,country,required):
        if not isinstance(country,str) or not country.strip() or not isinstance(required,list) or not required or any(not self.valid_path(p) for p in required): raise ValueError("Invalid requirements")
        with self.db() as c:
            c.execute("INSERT INTO rules VALUES(?,?) ON CONFLICT(country) DO UPDATE SET required=excluded.required",(country,json.dumps(sorted(set(required)))))
            self.log(c,None,"rules",{"country":country,"required":required})
        return {"country":country}
    @staticmethod
    def valid_path(p):
        return isinstance(p,str) and len(p.split("/"))>=2 and p.split("/")[0] in ("M1","M2","M3","M4","M5") and all(x and x not in (".","..") for x in p.split("/"))
    def submission(self,product,country):
        with self.db() as c:
            sub=c.execute("INSERT INTO submissions(product,country,state) VALUES(?,?,'draft')",(product,country)).lastrowid
            self.log(c,sub,"create",{})
        return {"id":sub}
    def document(self,sub,path,body):
        if not self.valid_path(path) or not isinstance(body,str) or not body.strip(): raise ValueError("Invalid document")
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            if self.get(c,sub)["state"]!="draft": raise ValueError("Draft required")
            v=c.execute("SELECT COALESCE(MAX(version),0)+1 FROM documents WHERE sub=? AND path=?",(sub,path)).fetchone()[0]
            c.execute("INSERT INTO documents VALUES(?,?,?,?,0)",(sub,path,v,body))
            self.log(c,sub,"document",{"path":path,"version":v})
        return {"version":v}
    def approve_document(self,sub,path,version):
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            if self.get(c,sub)["state"]!="draft": raise ValueError("Draft required")
            if not c.execute("UPDATE documents SET approved=1 WHERE sub=? AND path=? AND version=? AND version=(SELECT MAX(version) FROM documents WHERE sub=? AND path=?)",(sub,path,version,sub,path)).rowcount: raise ValueError("Latest version required")
            self.log(c,sub,"approve_document",{"path":path,"version":version})
        return {"approved":True}
    def check(self,c,sub):
        s=self.get(c,sub)
        required=json.loads(c.execute("SELECT required FROM rules WHERE country=?",(s["country"],)).fetchone()[0])
        docs=[{"type":d["path"],"approved":bool(d["approved"])} for d in c.execute("SELECT d.* FROM documents d WHERE sub=? AND version=(SELECT MAX(version) FROM documents WHERE sub=d.sub AND path=d.path)",(sub,))]
        return readiness(required,docs)
    def transition(self,sub,target,approval=None,renewal=None):
        with self.db() as c:
            c.execute("BEGIN IMMEDIATE")
            s=self.get(c,sub)
            if (s["state"],target) not in {("draft","submitted"),("submitted","review"),("review","draft"),("review","approved"),("approved","expired")}: raise ValueError("Invalid transition")
            if target in ("submitted","approved") and not self.check(c,sub)["ready"]: raise ValueError("Missing approved documents")
            if target=="approved":
                if not approval or not renewal or date.fromisoformat(renewal)<=date.fromisoformat(approval): raise ValueError("Invalid approval/renewal dates")
                c.execute("UPDATE submissions SET approval=?,renewal=? WHERE id=?",(approval,renewal,sub))
            c.execute("UPDATE submissions SET state=? WHERE id=?",(target,sub))
            self.log(c,sub,"transition",{"from":s["state"],"to":target})
        return {"state":target}
    def commitment(self,sub,description,due):
        date.fromisoformat(due)
        if not isinstance(description,str) or not description.strip(): raise ValueError("Description required")
        with self.db() as c:
            i=c.execute("INSERT INTO commitments(sub,description,due) VALUES(?,?,?)",(sub,description,due)).lastrowid
            self.log(c,sub,"commitment",{"id":i})
        return {"id":i}
    def close(self,id):
        with self.db() as c:
            row=c.execute("SELECT * FROM commitments WHERE id=? AND closed=0",(id,)).fetchone()
            if not row: raise ValueError("Unknown open commitment")
            c.execute("UPDATE commitments SET closed=1 WHERE id=?",(id,))
            self.log(c,row["sub"],"close_commitment",{"id":id})
        return {"closed":id}
    def correspondence(self,sub,direction,body):
        if direction not in ("incoming","outgoing") or not isinstance(body,str) or not body.strip(): raise ValueError("Invalid correspondence")
        with self.db() as c:
            i=c.execute("INSERT INTO correspondence(sub,direction,body) VALUES(?,?,?)",(sub,direction,body)).lastrowid
            self.log(c,sub,"correspondence",{"id":i})
        return {"id":i}
    def report(self):
        with self.db() as c:
            result={t:[dict(x) for x in c.execute("SELECT * FROM "+t)] for t in ("products","rules","submissions","documents","commitments","correspondence","audit")}
            today=date.today().isoformat()
            for s in result["submissions"]:
                s.update(self.check(c,s["id"]))
                s["renewal_due"]=bool(s["renewal"] and s["renewal"]<=today)
            for x in result["commitments"]: x["overdue"]=not x["closed"] and x["due"]<today
            return result
