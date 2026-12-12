import json,os,sqlite3
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from rim import RIM
def handler(v):
    class Handler(BaseHTTPRequestHandler):
        def reply(self,status,data,kind="application/json"):
            self.send_response(status);self.send_header("Content-Type",kind);self.end_headers()
            self.wfile.write((json.dumps(data) if kind=="application/json" else data).encode())
        def do_GET(self):
            if self.path=="/": return self.reply(200,PAGE,"text/html; charset=utf-8")
            if self.path=="/report": return self.reply(200,v.report())
            self.reply(404,{"error":"Unknown endpoint"})
        def do_POST(self):
            routes={k:getattr(v,k) for k in ("product","rule","submission","document","approve_document","transition","commitment","close","correspondence")}
            try:
                op=self.path.lstrip("/")
                if op not in routes: return self.reply(404,{"error":"Unknown endpoint"})
                n=int(self.headers.get("Content-Length","0"))
                if not 0<n<=1000000: raise ValueError("Invalid size")
                self.reply(200,routes[op](**json.loads(self.rfile.read(n))))
            except (ValueError,TypeError,KeyError,sqlite3.IntegrityError) as e: self.reply(400,{"error":str(e)})
    return Handler
PAGE="""<!doctype html><meta charset=utf-8><title>Regulatory Workspace</title><style>body{font:15px system-ui;background:#edf2f7;color:#18334c;max-width:1100px;margin:30px auto;padding:20px}section{background:white;padding:20px;margin:15px 0;border-radius:8px}textarea{width:95%;height:140px}button,select{padding:10px;margin:6px}button{background:#176b78;color:white;border:0}table{width:100%;text-align:left}td,th{padding:8px;border-bottom:1px solid #ddd}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><h1>Regulatory Information Workspace</h1><p>Illustrative country rules; synthetic records only.</p><section><h2>Submission portfolio</h2><p id=stats></p><button onclick="load()">Refresh</button><button onclick="download()">Export report</button><table><thead><tr><th>ID</th><th>Product</th><th>Country</th><th>State</th><th>Missing documents</th><th>Renewal</th></tr></thead><tbody id=rows></tbody></table></section><section><h2>Regulatory operations</h2><select id=op></select><textarea id=data></textarea><button onclick="submitOp()">Execute</button><pre id=out></pre></section><section><h2>Documents, commitments, correspondence and audit</h2><pre id=details></pre></section><script>const el=x=>document.getElementById(x);const samples={product:{id:'P1',name:'Sample medicine'},rule:{country:'IN',required:['M1/local','M3/quality']},submission:{product:'P1',country:'IN'},document:{sub:1,path:'M1/local',body:'Synthetic dossier'},approve_document:{sub:1,path:'M1/local',version:1},transition:{sub:1,target:'submitted'},commitment:{sub:1,description:'Follow-up report',due:'2027-12-31'},close:{id:1},correspondence:{sub:1,direction:'incoming',body:'Illustrative authority query'}};for(const k of Object.keys(samples)){const o=document.createElement('option');o.value=k;o.textContent=k;el('op').append(o)}function sample(){el('data').value=JSON.stringify(samples[el('op').value],null,2)}el('op').onchange=sample;sample();let report;async function api(p,d){const r=await fetch(p,d===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(d)});const j=await r.json();if(!r.ok)throw Error(JSON.stringify(j));return j}async function load(){try{report=await api('/report');el('stats').textContent=report.products.length+' products | '+report.submissions.length+' submissions | '+report.commitments.filter(x=>x.overdue).length+' overdue commitments';el('rows').replaceChildren();for(const s of report.submissions){const tr=document.createElement('tr');for(const x of [s.id,s.product,s.country,s.state,s.missing.join(', '),s.renewal||'—']){const td=document.createElement('td');td.textContent=x;tr.append(td)}el('rows').append(tr)}el('details').textContent=JSON.stringify({documents:report.documents,commitments:report.commitments,correspondence:report.correspondence,audit:report.audit,rules:report.rules},null,2)}catch(e){el('out').textContent=e.message}}async function submitOp(){try{el('out').textContent=JSON.stringify(await api('/'+el('op').value,JSON.parse(el('data').value)),null,2);await load()}catch(e){el('out').textContent=e.message}}function download(){if(!report)return;const u=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=u;a.download='regulatory-report.json';a.click();URL.revokeObjectURL(u)}load()</script>"""
if __name__=="__main__":
    ThreadingHTTPServer((os.environ.get("HOST","127.0.0.1"),int(os.environ.get("PORT","8000"))),handler(RIM(os.environ.get("APP_DB","rim.db")))).serve_forever()
