# Regulatory information workspace
Independent educational prototype using synthetic records.
## Architecture
Browser -> HTTP JSON API -> RIM service -> SQLite.
Products link to submissions and configurable country rules. Document paths use M1-M5 and nested sections. New versions invalidate readiness until approved. Audit records capture workflow changes.
## Run
Python 3.10+, standard library only. Run python app.py and open http://127.0.0.1:8000. APP_DB selects database.
## API
POST /product (id,name), /rule (country,required), /submission (product,country), /document (sub,path,body), /approve_document (sub,path,version), /transition (sub,target,approval,renewal), /commitment (sub,description,due), /close (id), /correspondence (sub,direction,body). GET /report returns records and computed readiness/deadline flags.
## Tests
python -m unittest -v engine test_rim
Tests cover lifecycle, version control, readiness, persistence, commitments, correspondence, rules and HTTP.
## Limitations
Illustrative country rules are not official regulatory requirements. Rules are live rather than version-pinned to submissions. Document content is text; no actual eCTD XML publishing or authority gateway integration. Renewal tracking is date-based, not a full renewal submission workflow. No authentication, electronic signatures or formal regulatory validation. Use synthetic data only.
