"""LeadDesk — local lead generation & lead management for a B2B hing business.
Run:  python app.py   → opens http://localhost:5577 in your browser."""
import csv
import io
import json
import os
import re
import shutil
import sys
import threading
import webbrowser
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, Response, jsonify, request, send_file, send_from_directory

from core import callplan, db, emailer, jobs, leads, notifier, remote, scoring, seed
from core.library import SEGMENTS
from core.world import COUNTRIES
from core.utils import display_phone, wa_link

PORT = int(os.environ.get("LEADDESK_PORT", 5577))
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
app = Flask(__name__, static_folder=STATIC, static_url_path="/static")

OUTCOMES = [
    ("interested", "Interested", 1), ("sample_requested", "Wants sample", 2), ("price_asked", "Asked price", 1),
    ("call_back", "Call back later", 14), ("no_answer", "No answer", 1), ("busy", "Busy", 0.1),
    ("switched_off", "Switched off", 1), ("already_supplier", "Has supplier", 30),
    ("not_interested", "Not interested", None), ("wrong_number", "Wrong number", None),
]
OUTCOME_FOLLOWUP = {k: d for k, _, d in OUTCOMES}
SOURCE_LABELS = {"google_maps": "Google Maps", "indiamart": "IndiaMART", "tradeindia": "TradeIndia",
                 "justdial": "JustDial", "web": "Web search", "capture": "Page capture", "import": "Import",
                 "manual": "Manual", "paste": "Pasted text"}


def ok(**kw):
    return jsonify({"ok": True, **kw})


def err(msg, code=400):
    return jsonify({"ok": False, "error": msg}), code


def lead_view(r):
    if r is None:
        return None
    r = dict(r)
    for k in ("sources", "keywords_hit", "score_breakdown", "ratings"):
        try:
            r[k] = json.loads(r.get(k) or "[]")
        except Exception:
            r[k] = []
    if isinstance(r.get("ratings"), list):
        r["ratings"] = {}
    for k in ("signals", "socials"):
        try:
            r[k] = json.loads(r.get(k) or "{}")
        except Exception:
            r[k] = {}
    r["phone_display"] = display_phone(r.get("phone"))
    r["phone2_display"] = display_phone(r.get("phone2"))
    r["segment_label"] = SEGMENTS.get(r.get("segment") or "other", {}).get("label", r.get("segment"))
    r["plan"] = callplan.status(r)
    r["wa"] = wa_link(r.get("whatsapp") or (r.get("phone") if r.get("phone_type") in ("mobile", "phone") else None))
    r.pop("site_text", None) if request.args.get("full") != "1" else None
    return r


# ====================================================================== filters
SORTS = {"rating": "rating", "score": "score", "name": "name", "created": "created_at", "updated": "updated_at", "city": "city",
         "followup": "next_followup_at", "contacted": "last_contacted_at", "reviews": "reviews", "stage": "stage"}


def lead_filter(args):
    where, vals = ["1=1"], []
    s = (args.get("search") or "").strip()
    if s:
        like = f"%{s}%"
        where.append("(name LIKE ? OR contact_person LIKE ? OR phone LIKE ? OR email LIKE ? OR city LIKE ? OR "
                     "category LIKE ? OR tags LIKE ? OR website LIKE ? OR notes LIKE ?)")
        vals += [like] * 9
    if args.get("market") == "india":
        where.append("coalesce(country,'India')='India'")
    elif args.get("market") == "global":
        where.append("coalesce(country,'India')!='India'")
    if args.get("min_rating"):
        where.append("rating>=?")
        vals.append(float(args["min_rating"]))
    if args.get("min_reviews"):
        where.append("reviews>=?")
        vals.append(int(args["min_reviews"]))
    for col in ("stage", "segment", "grade", "city", "state", "source", "country"):
        v = args.get(col)
        if v:
            items = [x for x in v.split(",") if x]
            if col == "source":
                where.append("(" + " OR ".join("sources LIKE ?" for _ in items) + ")")
                vals += [f'%"{x}"%' for x in items]
            else:
                where.append(f"{col} IN ({','.join('?' * len(items))})")
                vals += items
    if args.get("tag"):
        where.append("(',' || replace(tags,' ','') || ',') LIKE ?")
        vals.append(f"%,{args['tag'].replace(' ', '')},%")
    if args.get("has_email") == "1":
        where.append("email IS NOT NULL AND email!='' AND email_status!='bounced'")
    if args.get("has_email") == "0":
        where.append("(email IS NULL OR email='')")
    if args.get("has_phone") == "1":
        where.append("phone IS NOT NULL AND phone!=''")
    if args.get("mobile") == "1":
        where.append("phone_type='mobile'")
    if args.get("has_website") == "0":
        where.append("(website IS NULL OR website='')")
    if args.get("not_enriched") == "1":
        where.append("enriched_at IS NULL")
    if args.get("dnc") == "1":
        where.append("do_not_contact=1")
    elif args.get("dnc") != "all":
        where.append("do_not_contact=0")
    if args.get("starred") == "1":
        where.append("starred=1")
    if args.get("min_score"):
        where.append("score>=?")
        vals.append(int(args["min_score"]))
    if args.get("followup") == "due":
        where.append("next_followup_at IS NOT NULL AND next_followup_at<=?")
        vals.append(datetime.now().strftime("%Y-%m-%d 23:59:59"))
    if args.get("never_contacted") == "1":
        where.append("last_contacted_at IS NULL")
    if args.get("relevance"):                              # buyer | likely | check | not
        rv = [x for x in str(args["relevance"]).split(",") if x in ("buyer", "likely", "check", "not")]
        if rv:
            where.append(f"relevance IN ({','.join('?' * len(rv))})")
            vals.extend(rv)
    if str(args.get("session") or "").isdigit():          # leads first found in this search session
        where.append("first_job_id=?")
        vals.append(int(args["session"]))
    if str(args.get("again") or "").isdigit():            # leads this session found again (already in the list)
        where.append("id IN (SELECT lead_id FROM lead_jobs WHERE job_id=? AND how='again')")
        vals.append(int(args["again"]))
    if args.get("ids"):
        ids = [int(i) for i in str(args["ids"]).split(",") if i.strip().isdigit()]
        where.append(f"id IN ({','.join(str(i) for i in ids) or '0'})")
    return " AND ".join(where), vals


def order_by(args):
    col = SORTS.get(args.get("sort") or "score", "score")
    d = "ASC" if (args.get("dir") or "desc").lower() == "asc" else "DESC"
    nulls = f"{col} IS NULL, " if col in ("next_followup_at", "last_contacted_at", "reviews", "rating") else ""
    return f"ORDER BY {nulls}{col} {d}, id DESC"


# ====================================================================== pages
@app.route("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.route("/capture")
def capture_page():
    return send_from_directory(STATIC, "capture.html")


@app.before_request
def security_gate():
    """Every request passes the security gate first (see core/remote.py): phone requests need the Cloudflare login,
    a paired device key and an allowed screen; requests other websites send through your browser are refused."""
    return remote.gate()


@app.after_request
def compress(resp):
    """Squeeze text answers (lists of leads, cities, the app's own files) for the phone's slower connection."""
    try:
        if (resp.status_code != 200 or resp.direct_passthrough or resp.is_streamed or "Content-Encoding" in resp.headers
                or "gzip" not in (request.headers.get("Accept-Encoding") or "")
                or resp.mimetype not in ("application/json", "text/javascript", "application/javascript", "text/css", "text/html")):
            return resp
        data = resp.get_data()
        if len(data) < 1400:
            return resp
        import gzip as _gz
        resp.set_data(_gz.compress(data, 5))
        resp.headers["Content-Encoding"] = "gzip"
        resp.headers["Vary"] = "Accept-Encoding"
    except Exception:
        pass
    return resp


@app.after_request
def security_after(resp):
    return remote.after(resp)


@app.after_request
def cors(resp):
    # allow the bookmarklet capture page and the browser's private-network checks
    if request.path.startswith("/api/capture"):
        resp.headers["Access-Control-Allow-Origin"] = "*"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type"
        resp.headers["Access-Control-Allow-Private-Network"] = "true"
    return resp


# ====================================================================== meta
@app.get("/api/meta")
def meta():
    from scrapers.sources import SOURCES
    return ok(
        stages=leads.STAGES,
        segments=[{"key": k, **v} for k, v in SEGMENTS.items()],
        sources=[{"key": k, "label": s.label} for k, s in SOURCES.items()],
        source_labels=SOURCE_LABELS,
        cities=[{"city": c["name"], "canonical": c["city"], "state": c["region"], "country": c["country"], "tier": c["tier"],
                 "id": c["id"]} for c in db.q("SELECT * FROM cities WHERE active=1 ORDER BY tier, name")],
        countries=sorted({c["country"] for c in db.q("SELECT DISTINCT country FROM cities")} | set(COUNTRIES)),
        lead_states=[r["state"] for r in db.q("SELECT state, count(*) n FROM leads WHERE state IS NOT NULL AND state!='' "
                                                  "AND coalesce(country,'India')='India' GROUP BY state ORDER BY state")],
        lead_countries=[r["country"] for r in db.q("SELECT country, count(*) n FROM leads WHERE country IS NOT NULL GROUP BY country ORDER BY n DESC")],
        outcomes=[{"key": k, "label": l, "followup_days": d} for k, l, d in OUTCOMES],
        profile=emailer.profile(),
        port=PORT, version=mobile_api.VERSION,
        template_vars=["lead.name", "lead.city", "lead.contact_person", "lead.category", "greet_name", "first_name",
                       "city", "hook", "segment_label", "me.company", "me.sender_name", "me.phone", "me.website",
                       "me.products", "optout", "prev_subject", "ai_line", "today"],
    )


# ====================================================================== dashboard
@app.get("/api/dashboard")
def dashboard():
    q = db.q
    today = datetime.now().strftime("%Y-%m-%d")
    wk = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
    d = {}
    d["total"] = q("SELECT count(*) n FROM leads WHERE do_not_contact=0", one=True)["n"]
    d["new_7d"] = q("SELECT count(*) n FROM leads WHERE created_at>=?", (wk,), one=True)["n"]
    d["by_stage"] = q("SELECT stage k, count(*) n, coalesce(sum(deal_value),0) v FROM leads WHERE do_not_contact=0 GROUP BY stage")
    d["by_grade"] = q("SELECT grade k, count(*) n FROM leads WHERE do_not_contact=0 GROUP BY grade")
    d["by_segment"] = q("SELECT segment k, count(*) n, sum(CASE WHEN stage='Won' THEN 1 ELSE 0 END) won FROM leads WHERE do_not_contact=0 GROUP BY segment ORDER BY n DESC")
    d["by_country"] = q("SELECT coalesce(country,'India') k, count(*) n FROM leads WHERE do_not_contact=0 GROUP BY k ORDER BY n DESC LIMIT 12")
    d["by_city"] = q("SELECT city k, count(*) n FROM leads WHERE do_not_contact=0 AND city IS NOT NULL GROUP BY city ORDER BY n DESC LIMIT 12")
    srcs = {}
    for r in q("SELECT sources FROM leads"):
        for s in json.loads(r["sources"] or "[]"):
            srcs[s] = srcs.get(s, 0) + 1
    d["by_source"] = sorted([{"k": k, "n": v} for k, v in srcs.items()], key=lambda x: -x["n"])
    d["with_email"] = q("SELECT count(*) n FROM leads WHERE email IS NOT NULL AND do_not_contact=0", one=True)["n"]
    d["with_mobile"] = q("SELECT count(*) n FROM leads WHERE phone_type='mobile' AND do_not_contact=0", one=True)["n"]
    d["calls_today"] = q("SELECT count(*) n FROM activities WHERE type='call' AND date(created_at)=?", (today,), one=True)["n"]
    d["calls_7d"] = q("SELECT count(*) n FROM activities WHERE type='call' AND created_at>=?", (wk,), one=True)["n"]
    d["emails_today"] = emailer.sent_today()
    d["emails_7d"] = q("SELECT count(*) n FROM email_log WHERE status='sent' AND sent_at>=?", (wk,), one=True)["n"]
    d["replies_7d"] = q("SELECT count(*) n FROM activities WHERE type='reply' AND created_at>=?", (wk,), one=True)["n"]
    d["tasks_due"] = q("SELECT count(*) n FROM tasks WHERE done=0 AND due_at<=?", (today + " 23:59:59",), one=True)["n"]
    d["tasks_overdue"] = q("SELECT count(*) n FROM tasks WHERE done=0 AND due_at<?", (today + " 00:00:00",), one=True)["n"]
    d["won_value"] = q("SELECT coalesce(sum(deal_value),0) v FROM leads WHERE stage='Won'", one=True)["v"]
    d["pipeline_value"] = q("SELECT coalesce(sum(deal_value),0) v FROM leads WHERE stage IN ('Interested','Sample Sent','Negotiation')", one=True)["v"]
    d["monthly_kg_won"] = q("SELECT coalesce(sum(monthly_volume_kg),0) v FROM leads WHERE stage='Won'", one=True)["v"]
    d["hot"] = [lead_view(r) for r in q("SELECT * FROM leads WHERE do_not_contact=0 AND stage IN ('New','Contacted','Follow-up','Interested') ORDER BY score DESC LIMIT 10")]
    days = []
    for i in range(13, -1, -1):
        day = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
        days.append({
            "day": day,
            "calls": q("SELECT count(*) n FROM activities WHERE type='call' AND date(created_at)=?", (day,), one=True)["n"],
            "emails": q("SELECT count(*) n FROM email_log WHERE status='sent' AND date(sent_at)=?", (day,), one=True)["n"],
            "leads": q("SELECT count(*) n FROM leads WHERE date(created_at)=?", (day,), one=True)["n"],
        })
    d["daily"] = days
    outcomes = q("SELECT outcome k, count(*) n FROM activities WHERE type='call' AND outcome IS NOT NULL AND created_at>=? GROUP BY outcome",
                 ((datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d"),))
    d["call_outcomes_30d"] = outcomes
    d["sending_enabled"] = emailer.email_settings().get("sending_enabled")
    d["email_alert"] = (db.get_setting("email_alert") or {}).get("msg")
    d["email_limit_today"] = emailer.effective_limit()
    d["browser_ok"] = (db.get_setting("browser_test") or {}).get("ok")
    d["email_configured"] = bool(emailer.email_settings().get("username"))
    d["active_enrollments"] = q("SELECT count(*) n FROM enrollments WHERE status='active'", one=True)["n"]
    d["running_jobs"] = q("SELECT count(*) n FROM jobs WHERE status IN ('queued','running','paused')", one=True)["n"]
    return ok(**d)


# ====================================================================== leads
@app.get("/api/leads")
def list_leads():
    where, vals = lead_filter(request.args)
    page = max(1, int(request.args.get("page", 1)))
    per = min(500, int(request.args.get("per_page", 50)))
    total = db.q(f"SELECT count(*) n FROM leads WHERE {where}", vals, one=True)["n"]
    rows = db.q(f"SELECT * FROM leads WHERE {where} {order_by(request.args)} LIMIT ? OFFSET ?", vals + [per, (page - 1) * per])
    if request.args.get("ids_only") == "1":
        return ok(ids=[r["id"] for r in db.q(f"SELECT id FROM leads WHERE {where} {order_by(request.args)}", vals)])
    return ok(rows=[lead_view(r) for r in rows], total=total, page=page, per_page=per)


@app.post("/api/leads")
def create_lead():
    data = request.get_json(force=True) or {}
    lid, how = leads.upsert(data, "manual")
    if not lid:
        return err("A business name is required")
    return ok(id=lid, result=how)


@app.get("/api/leads/<int:lid>")
def get_lead(lid):
    r = db.q("SELECT * FROM leads WHERE id=?", (lid,), one=True)
    if not r:
        return err("Not found", 404)
    v = lead_view(r)
    v["activities"] = db.q("SELECT * FROM activities WHERE lead_id=? ORDER BY created_at DESC, id DESC LIMIT 300", (lid,))
    v["tasks"] = db.q("SELECT * FROM tasks WHERE lead_id=? ORDER BY done, due_at", (lid,))
    v["enrollments"] = db.q("SELECT e.*, s.name seq_name FROM enrollments e JOIN sequences s ON s.id=e.sequence_id WHERE lead_id=?", (lid,))
    v["has_site_text"] = bool(r.get("site_text"))
    return ok(lead=v)


EDITABLE = {"name", "contact_person", "designation", "phone", "phone2", "email", "email2", "website", "whatsapp",
            "address", "city", "state", "pincode", "gstin", "category", "segment", "tags", "deal_value",
            "monthly_volume_kg", "product_interest", "price_quoted", "lost_reason", "notes", "do_not_contact",
            "starred", "next_followup_at", "email_status", "description", "country", "rating", "reviews", "weekly_off",
            "relevant"}


@app.patch("/api/leads/<int:lid>")
def patch_lead(lid):
    data = request.get_json(force=True) or {}
    from core.utils import canonical_country, domain_of, normalize_phone, company_website
    upd = {}
    cur = db.q("SELECT country, ratings, rating, reviews FROM leads WHERE id=?", (lid,), one=True) or {}
    for k, cast in (("rating", float), ("reviews", int)):  # ignore unchanged rating fields from the edit form
        if k in data:
            try:
                v = cast(data[k]) if data[k] not in (None, "") else None
            except Exception:
                v = None
            if (v or None) == (cur.get(k) or None):
                data.pop(k)
            else:
                data[k] = v
    country = canonical_country(data.get("country")) or cur.get("country") or "India"
    if "country" in data:
        data["country"] = country
    for k, v in data.items():
        if k not in EDITABLE:
            continue
        if isinstance(v, str):
            v = v.strip() or None
        if k in ("phone", "phone2") and v:
            n, t = normalize_phone(v, country)
            v = n or v
            if k == "phone":
                upd["phone_type"] = t
        if k == "website" and v:
            v = company_website(v) or v
            upd["domain"] = domain_of(v)
        if k in ("email", "email2") and v:
            v = v.lower()
            if k == "email" and "email_status" not in data:
                upd["email_status"] = "found"
        upd[k] = v
    if "rating" in upd or "reviews" in upd:  # manual rating edit is kept as its own source
        try:
            rt = json.loads(cur.get("ratings") or "{}")
        except Exception:
            rt = {}
        rt["manual"] = {"rating": upd.get("rating", cur.get("rating")), "reviews": int(upd.get("reviews", cur.get("reviews")) or 0)}
        upd["ratings"] = json.dumps(rt)
    if upd:
        upd["updated_at"] = db.now()
        db.update("leads", lid, upd)
    if data.get("stage"):
        leads.set_stage(lid, data["stage"], data.get("stage_note"))
    if "do_not_contact" in upd and upd["do_not_contact"]:
        db.x("UPDATE enrollments SET status='unsubscribed' WHERE lead_id=? AND status='active'", (lid,))
    scoring.rescore(lid)
    return get_lead(lid)


@app.delete("/api/leads/<int:lid>")
def delete_lead(lid):
    leads.delete_leads([lid])
    return ok()


def _ids_from(data):
    if data.get("all_matching"):
        where, vals = lead_filter(data.get("filters") or {})
        return [r["id"] for r in db.q(f"SELECT id FROM leads WHERE {where}", vals)]
    return [int(i) for i in data.get("ids") or []]


@app.post("/api/leads/bulk")
def bulk():
    data = request.get_json(force=True) or {}
    ids, act, val = _ids_from(data), data.get("action"), data.get("value")
    if not ids:
        return err("No leads selected")
    n = len(ids)
    if act == "stage":
        for i in ids:
            leads.set_stage(i, val)
    elif act in ("tag", "untag"):
        for i in ids:
            cur = db.q("SELECT tags FROM leads WHERE id=?", (i,), one=True)
            tags = [t.strip() for t in (cur["tags"] or "").split(",") if t.strip()]
            for t in [x.strip() for x in (val or "").split(",") if x.strip()]:
                if act == "tag" and t not in tags:
                    tags.append(t)
                if act == "untag" and t in tags:
                    tags.remove(t)
            db.update("leads", i, {"tags": ", ".join(tags)})
    elif act == "segment":
        for i in ids:
            db.update("leads", i, {"segment": val})
            scoring.rescore(i)
    elif act in ("dnc", "undnc"):
        for i in ids:
            db.update("leads", i, {"do_not_contact": 1 if act == "dnc" else 0})
            if act == "dnc":
                db.x("UPDATE enrollments SET status='stopped' WHERE lead_id=? AND status='active'", (i,))
            scoring.rescore(i)
    elif act == "star":
        for i in ids:
            db.update("leads", i, {"starred": 1 if val else 0})
    elif act == "delete":
        leads.delete_leads(ids)
    elif act == "crosscheck":
        jid = jobs.create_job("crosscheck", {"ids": ids, "options": {"crosscheck_indiamart": True,
                                                                     "crosscheck_justdial": bool(val), "crosscheck_segments": []}})
        return ok(job_id=jid, count=n)
    elif act == "enrich":
        jid = jobs.create_job("enrich", {"ids": ids})
        return ok(job_id=jid, count=n)
    elif act == "enroll":
        added, skipped = emailer.enroll(int(val), ids)
        return ok(added=added, skipped=skipped)
    elif act == "rescore":
        for i in ids:
            scoring.rescore(i)
    elif act == "merge":
        leads.merge_leads(ids[0], ids[1:])
    else:
        return err("Unknown action")
    return ok(count=n)


UNANSWERED = ("no_answer", "switched_off", "busy")
ANSWERED = ("interested", "sample_requested", "price_asked", "call_back", "already_supplier", "not_interested")
MAX_UNANSWERED = 5
CALL_SLOTS = (10, 16)  # Indian pickup: best 15:00–17:30, backup 10:00–11:00; avoid 11:00–15:00 (see core/callplan.py)


def next_working_day(d, days=1):
    """d + days, skipping Sundays (most Indian businesses are closed on Sunday)."""
    d = d + timedelta(days=days)
    while d.weekday() == 6:
        d += timedelta(days=1)
    return d


def followup_time(outcome, now=None):
    """When to try again after a call outcome. Unanswered calls alternate between the morning and afternoon slot."""
    now = now or datetime.now()
    if outcome == "busy":
        t = now + timedelta(hours=2)
        return t if t.hour < 18 else next_working_day(now).replace(hour=CALL_SLOTS[0], minute=0, second=0)
    if outcome in ("no_answer", "switched_off"):
        if now.hour < 13 and now.weekday() != 6:  # tried in the morning → try again this afternoon
            return now.replace(hour=CALL_SLOTS[1], minute=0, second=0)
        return next_working_day(now).replace(hour=CALL_SLOTS[0], minute=0, second=0)
    days = OUTCOME_FOLLOWUP.get(outcome)
    if not days:
        return None
    return next_working_day(now, int(days)).replace(hour=CALL_SLOTS[1], minute=0, second=0)   # main window: afternoon


def _norm_dt(fu):
    fu = str(fu).replace("T", " ")[:19]
    if len(fu) == 10:
        fu += " 11:00:00"
    elif len(fu) == 16:
        fu += ":00"
    return fu


@app.post("/api/leads/<int:lid>/activity")
def add_activity(lid):
    """Log a call / WhatsApp / note / meeting / sample, with automatic stage + follow-up handling."""
    if not record_activity(lid, request.get_json(force=True) or {}):
        return err("Not found", 404)
    return get_lead(lid)


def record_activity(lid, data):
    from core.utils import normalize_phone
    lead = db.q("SELECT * FROM leads WHERE id=?", (lid,), one=True)
    if not lead:
        return False
    typ, outcome, body = data.get("type", "note"), data.get("outcome") or None, (data.get("body") or "").strip() or None
    at = data.get("at")   # when the call really happened (results typed in later from a paper sheet)
    at = datetime.strptime(str(at)[:19], "%Y-%m-%d %H:%M:%S") if at else datetime.now()
    at_s = at.strftime("%Y-%m-%d %H:%M:%S")
    db.log_activity(lid, typ, outcome=outcome, subject=data.get("subject"), body=body, when=at_s)
    upd = {"updated_at": db.now()}
    if typ in ("call", "whatsapp", "meeting", "email"):
        upd["last_contacted_at"] = max(at_s, lead.get("last_contacted_at") or "")
    # the call plan: call_attempts = unanswered tries in a row; answered calls start the count again (core/callplan.py)
    plan_fu = plan_title = None
    send_wa = False
    if typ == "call" and outcome in UNANSWERED:
        pu, plan_fu, plan_title, send_wa = callplan.on_unanswered(lead, outcome, now=at)
        upd.update(pu)
    elif typ in ("call", "meeting") and (outcome in ANSWERED or outcome is None):
        upd.update(callplan.on_answered())
    if outcome == "wrong_number":
        if lead.get("phone2"):
            upd["phone"], upd["phone2"] = lead["phone2"], None
            upd["phone_type"] = normalize_phone(lead["phone2"], lead.get("country"))[1]
        else:  # no other number: park the bad one in notes so the lead leaves the call queue
            upd["phone"], upd["phone_type"] = None, None
            upd["notes"] = ((lead.get("notes") or "") + f"\nWrong number: {lead.get('phone')}").strip()
        upd["call_attempts"], upd["plan_status"] = 0, ""
    for k in ("monthly_volume_kg", "deal_value", "product_interest", "price_quoted", "contact_person", "email"):
        if data.get(k) not in (None, ""):
            upd[k] = data[k]
    db.update("leads", lid, upd)

    # stage automation
    stage = data.get("stage")
    if not stage:
        if outcome in ("interested", "sample_requested", "price_asked") and lead["stage"] in ("New", "Contacted", "Follow-up"):
            stage = "Interested"
        elif outcome == "not_interested" and lead["stage"] != "Won":
            stage = "Lost"
        elif outcome == "call_back" and lead["stage"] in ("New", "Contacted"):
            stage = "Follow-up"
        elif typ == "sample" and lead["stage"] not in ("Negotiation", "Won"):
            stage = "Sample Sent"
        elif lead["stage"] == "New" and typ in ("call", "whatsapp", "meeting"):
            stage = "Contacted"
    if outcome == "not_interested":
        db.update("leads", lid, {"lost_reason": body or "Not interested"})
    if stage:
        leads.set_stage(lid, stage)

    # a call / WhatsApp / meeting completes the call-type tasks that were due (not "send sample" etc.)
    if typ in ("call", "whatsapp", "meeting"):
        db.x("UPDATE tasks SET done=1, done_at=? WHERE lead_id=? AND done=0 AND type='call' AND due_at<=?",
             (db.now(), lid, datetime.now().strftime("%Y-%m-%d 23:59:59")))

    # follow-up
    fu, title = data.get("followup_at"), data.get("followup_title")
    if not fu and data.get("auto_followup", True) and outcome:
        if outcome in UNANSWERED:
            fu, title = plan_fu, title or plan_title
        else:
            fu = followup_time(outcome)
        fu = fu.strftime("%Y-%m-%d %H:%M:%S") if fu else None
    if send_wa and (lead.get("whatsapp") or lead.get("phone_type") == "mobile") and not db.q(
            "SELECT id FROM tasks WHERE lead_id=? AND done=0 AND type='whatsapp'", (lid,), one=True):
        # research playbook: one plain, named WhatsApp introduction after the 2nd missed call
        db.insert("tasks", {"lead_id": lid, "title": "WhatsApp intro — 2 calls missed (one plain message: who you are, ask a good time)",
                            "type": "whatsapp", "due_at": at_s, "created_at": db.now()})
    if upd.get("plan_status") == "stopped":   # no answer after every try: leave this contact (no more reminders)
        db.x("UPDATE tasks SET done=1, done_at=? WHERE lead_id=? AND done=0 AND type='call'", (db.now(), lid))
    if outcome == "sample_requested" and not db.q(
            "SELECT id FROM tasks WHERE lead_id=? AND done=0 AND type='sample'", (lid,), one=True):
        db.insert("tasks", {"lead_id": lid, "title": "Send sample", "type": "sample", "due_at": db.now(), "created_at": db.now()})
    if fu:
        fu = _norm_dt(fu)
        title = title or {"call_back": "Call back", "no_answer": "Retry call", "busy": "Retry call",
                          "switched_off": "Retry call", "interested": "Follow up — interested",
                          "price_asked": "Send rates & follow up", "sample_requested": "Follow up on sample",
                          "already_supplier": "Check in again (has a supplier)"}.get(outcome, "Follow up")
        # the new follow-up replaces any other open call follow-ups for this lead
        db.x("UPDATE tasks SET done=1, done_at=? WHERE lead_id=? AND done=0 AND type='call'", (db.now(), lid))
        db.insert("tasks", {"lead_id": lid, "title": title, "type": "call", "due_at": fu, "created_at": db.now()})
    nxt = db.q("SELECT min(due_at) d FROM tasks WHERE lead_id=? AND done=0", (lid,), one=True)["d"]
    db.update("leads", lid, {"next_followup_at": nxt})
    scoring.rescore(lid)
    return True


@app.delete("/api/activities/<int:aid>")
def del_activity(aid):
    a = db.q("SELECT lead_id FROM activities WHERE id=?", (aid,), one=True)
    db.x("DELETE FROM activities WHERE id=?", (aid,))
    if a:
        scoring.rescore(a["lead_id"])
    return ok()


@app.post("/api/leads/<int:lid>/enrich")
def enrich_one(lid):
    from scrapers.enrich import enrich_lead
    logs = []
    try:
        enrich_lead(lid, None, logs.append)
    except Exception as e:
        logs.append(f"error: {e}")
    r = get_lead(lid).get_json()
    r["log"] = logs
    return jsonify(r)


@app.get("/api/leads/<int:lid>/render")
def render_for_lead(lid):
    lead = db.q("SELECT * FROM leads WHERE id=?", (lid,), one=True)
    t = db.q("SELECT * FROM templates WHERE id=?", (int(request.args.get("template_id", 0)),), one=True)
    if not lead or not t:
        return err("Not found", 404)
    try:
        subj, body = emailer.render(t["subject"], t["body"], lead)
    except Exception as e:
        return err(f"Template error: {e}")
    wa = wa_link(lead.get("whatsapp") or (lead.get("phone") if lead.get("phone_type") in ("mobile", "phone") else None), body) \
        if t["channel"] == "whatsapp" else None
    return ok(subject=subj, body=body, wa=wa, channel=t["channel"])


@app.post("/api/leads/<int:lid>/email")
def email_lead(lid):
    data = request.get_json(force=True) or {}
    lead = db.q("SELECT * FROM leads WHERE id=?", (lid,), one=True)
    if not lead:
        return err("Not found", 404)
    if data.get("to"):
        lead["email"] = data["to"].strip()
    try:
        emailer.send_to_lead(lead, data.get("subject") or "", data.get("body") or "")
    except Exception as e:
        return err(str(e))
    return ok()


@app.post("/api/leads/<int:lid>/ai_rewrite")
def ai_rewrite(lid):
    data = request.get_json(force=True) or {}
    lead = db.q("SELECT * FROM leads WHERE id=?", (lid,), one=True)
    if not emailer.ai_settings()["enabled"]:
        return err("Local AI is turned off. Enable it in Settings → Local AI.")
    res = emailer.ai_rewrite(lead, data.get("subject", ""), data.get("body", ""), data.get("instruction") or "Make it more personal and concise")
    if not res:
        return err("The local AI model did not respond. Is Ollama running?")
    return ok(subject=res[0], body=res[1])


# ====================================================================== import / export / capture
EXPORT_COLS = ["id", "name", "contact_person", "designation", "phone", "phone2", "email", "email2", "email_status",
               "website", "address", "city", "state", "country", "pincode", "gstin", "category", "segment", "stage", "score",
               "grade", "tags", "rating", "reviews", "deal_value", "monthly_volume_kg", "product_interest",
               "price_quoted", "last_contacted_at", "next_followup_at", "sources", "source_url", "notes", "created_at"]


@app.get("/api/callsheet")
def callsheet():
    """Printable call sheets (PDF) for the sales team — the Leads page's filters or ticked leads, grouped by category."""
    from core import callsheet as cs
    where, vals = lead_filter(request.args)
    fmt = request.args.get("fmt") if request.args.get("fmt") in cs.FORMATS else "standard"
    lang = request.args.get("lang") if request.args.get("lang") in cs.LANGS else "en"
    callers = [c.strip()[:40] for c in (request.args.get("callers") or "").split(",") if c.strip()][:20]
    today = request.args.get("today") == "1"
    if today:
        per = max(1, min(200, int(request.args.get("per_caller") or 30)))
        rows, left_out = cs.select_today(where, vals, len(callers) or 1, per)
    else:
        rows, left_out = cs.select_leads(where, vals, order_by(request.args))
    company = (db.get_setting("profile", {}) or {}).get("company") or "LeadDesk"
    if not rows:
        return err("No leads to call today — nothing is due and no fresh leads match" if today else
                   "No leads to print — the filter is empty, or every lead has no phone / is Won, Lost, stopped or do-not-call")
    preview = request.args.get("as") == "html"
    sheet_ids = {}
    if not preview:  # number every printed sheet, so the results can be typed back in (Call sheets page)
        for caller, crow in cs.split_between(rows, callers).items():
            if crow:
                sheet_ids[caller] = db.insert("sheets", {
                    "created_at": db.now(), "caller": caller, "kind": "today" if today else "list", "fmt": fmt, "lang": lang,
                    "lead_ids": json.dumps([r["id"] for r in cs.ordered_for_caller(crow)])})
    doc = cs.build_html(rows, fmt, lang, callers, company, sheet_ids, today)
    stamp = datetime.now().strftime("%Y-%m-%d")
    name = f"{'todays-calls' if today else 'call-sheet'}_{fmt}_{lang}_{stamp}" + (f"_no{min(sheet_ids.values())}" if sheet_ids else "")
    if preview:
        return Response(doc, mimetype="text/html")
    try:
        pdf = cs.render_pdf(doc, fmt, lang)
    except Exception as e:  # no browser could make the PDF: give the printable page instead (Ctrl+P → Save as PDF)
        print("call sheet PDF failed:", e)
        hint = ('<div style="position:fixed;top:0;left:0;right:0;background:#fff3cd;padding:8px;font:14px sans-serif;z-index:9" class="noprint">'
                'Could not make the PDF automatically. Press <b>Ctrl+P</b> and choose <b>Save as PDF</b>.</div>'
                '<style>@media print{.noprint{display:none}}</style>')
        return Response(doc.replace("<body>", "<body>" + hint, 1), mimetype="text/html")
    resp = Response(pdf, mimetype="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{name}.pdf"',
                             "X-Left-Out": str(left_out), "X-Leads": str(len(rows)),
                             "X-Sheets": ",".join(str(v) for v in sheet_ids.values())})
    return resp


GRADE_OK = "(grade IN ('A','B','C') OR plan_grade IS NOT NULL OR coalesce(tags,'') LIKE '%enquiry%' OR last_contacted_at IS NOT NULL)"
SHEET_OUTCOMES = {"int": "interested", "sample": "sample_requested", "cb": "call_back", "na": "no_answer",
                  "ni": "not_interested", "wn": "wrong_number"}


@app.get("/api/sheets")
def list_sheets():
    rows = db.q("SELECT id, created_at, caller, kind, fmt, lang, lead_ids, entered_at FROM sheets ORDER BY id DESC LIMIT 60")
    for r in rows:
        r["n"] = len(json.loads(r.pop("lead_ids") or "[]"))
    end = datetime.now().strftime("%Y-%m-%d 23:59:59")
    base = "do_not_contact=0 AND coalesce(plan_status,'')!='stopped' AND stage NOT IN ('Won','Lost') AND coalesce(phone,'')!='' AND (grade IN ('A','B','C') OR plan_grade IS NOT NULL OR coalesce(tags,'') LIKE '%enquiry%' OR last_contacted_at IS NOT NULL)"
    counts = {
        "due": db.q(f"SELECT count(*) n FROM leads WHERE {base} AND next_followup_at IS NOT NULL AND next_followup_at<=?", (end,), one=True)["n"],
        "late": db.q(f"SELECT count(*) n FROM leads WHERE {base} AND next_followup_at IS NOT NULL AND next_followup_at<?",
                     (datetime.now().strftime("%Y-%m-%d 00:00:00"),), one=True)["n"],
        "fresh": db.q(f"SELECT count(*) n FROM leads WHERE {base} AND last_contacted_at IS NULL AND next_followup_at IS NULL", one=True)["n"],
        "trying": db.q(f"SELECT count(*) n FROM leads WHERE {base} AND coalesce(call_attempts,0)>0", one=True)["n"],
        "resting": db.q("SELECT count(*) n FROM leads WHERE plan_status='resting'", one=True)["n"],
        "stopped": db.q("SELECT count(*) n FROM leads WHERE plan_status='stopped'", one=True)["n"],
        "skipped_d": db.q(f"SELECT count(*) n FROM leads WHERE do_not_contact=0 AND stage NOT IN ('Won','Lost') AND NOT {GRADE_OK}", one=True)["n"],
        "fresh_by_grade": {g: db.q(f"SELECT count(*) n FROM leads WHERE {base} AND last_contacted_at IS NULL AND next_followup_at IS NULL AND grade=?",
                                   (g,), one=True)["n"] for g in "ABC"},
    }
    return ok(rows=rows, counts=counts, plans=callplan.plans(), described={g: callplan.describe(g) for g in "ABC"})


def _cs_window(r):
    from core import callsheet as cs
    return cs._window(r)


@app.get("/api/sheets/<int:sid>")
def get_sheet(sid):
    sh = db.q("SELECT * FROM sheets WHERE id=?", (sid,), one=True)
    if not sh:
        return err("No sheet with that number", 404)
    ids = json.loads(sh["lead_ids"] or "[]")
    by_id = {r["id"]: r for r in db.q(f"SELECT * FROM leads WHERE id IN ({','.join('?' * len(ids)) or '0'})", ids)}
    rows = []
    for i, lid in enumerate(ids, 1):
        r = by_id.get(lid)
        if r:
            v = lead_view(r)
            rows.append({"n": i, "id": lid, "name": v["name"], "phone": v["phone_display"], "city": v.get("city"),
                         "segment": v["segment_label"], "grade": v.get("grade"), "stage": v.get("stage"), "plan": v["plan"],
                         "window": _cs_window(r)})
        else:
            rows.append({"n": i, "id": lid, "name": "(deleted lead)", "gone": True})
    sh.pop("lead_ids")
    return ok(sheet=sh, rows=rows, outcomes=SHEET_OUTCOMES)


@app.post("/api/sheets/<int:sid>/results")
def sheet_results(sid):
    """Results ticked on a printed sheet, typed back in: each is logged like a call made from Call mode."""
    sh = db.q("SELECT * FROM sheets WHERE id=?", (sid,), one=True)
    if not sh:
        return err("No sheet with that number", 404)
    allowed = set(json.loads(sh["lead_ids"] or "[]"))
    done = 0
    for res in (request.get_json(force=True) or {}).get("results") or []:
        lid, code = int(res.get("lead_id") or 0), res.get("result")
        if lid not in allowed or code not in SHEET_OUTCOMES:
            continue
        outcome, note = SHEET_OUTCOMES[code], (res.get("note") or "").strip() or None
        tries = max(1, min(3, int(res.get("tries") or 1)))
        at = None
        if res.get("when") in ("M", "A"):
            day = (sh.get("created_at") or db.now())[:10]
            t = datetime.strptime(f"{day} {'10:30' if res['when'] == 'M' else '16:30'}:00", "%Y-%m-%d %H:%M:%S")
            at = min(t, datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
        if outcome in UNANSWERED:
            for k in range(tries):
                record_activity(lid, {"type": "call", "outcome": outcome, "body": note if k == tries - 1 else None,
                                      "subject": f"From call sheet {sid}", "at": at})
        else:
            for _ in range(tries - 1):  # earlier tries today that nobody answered
                record_activity(lid, {"type": "call", "outcome": "no_answer", "subject": f"From call sheet {sid}", "at": at})
            d = {"type": "call", "outcome": outcome, "body": note, "subject": f"From call sheet {sid}", "at": at}
            if res.get("followup_at"):
                d["followup_at"] = res["followup_at"]
            record_activity(lid, d)
        done += 1
    db.update("sheets", sid, {"entered_at": db.now()})
    return ok(saved=done)


@app.get("/api/callplan")
def get_callplan():
    return ok(plans=callplan.plans(), described={g: callplan.describe(g) for g in "ABC"})


@app.post("/api/callplan")
def set_callplan():
    """Change one grade's plan: {grade, steps: "1M 1A 3A", rest_days, retry: "1A 3M"} — or {reset: "A" / "all"}."""
    d = request.get_json(force=True) or {}
    try:
        if d.get("reset"):
            callplan.reset(None if d["reset"] == "all" else d["reset"])
        else:
            callplan.save(d.get("grade"), d.get("steps"), d.get("rest_days"), d.get("retry"))
    except (TypeError, ValueError) as e:
        return err(str(e) or "Please write tries like 1M 1A 3A")
    return ok(plans=callplan.plans(), described={g: callplan.describe(g) for g in "ABC"})


@app.get("/api/export")
def export():
    where, vals = lead_filter(request.args)
    rows = db.q(f"SELECT * FROM leads WHERE {where} {order_by(request.args)}", vals)
    fmt = request.args.get("format", "xlsx")
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(EXPORT_COLS)
        for r in rows:
            w.writerow([r.get(c) for c in EXPORT_COLS])
        return Response("﻿" + buf.getvalue(), mimetype="text/csv",
                        headers={"Content-Disposition": f"attachment; filename=leads_{stamp}.csv"})
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = "Leads"
    ws.append(EXPORT_COLS)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="7A2E0E")
    for r in rows:
        ws.append([r.get(c) for c in EXPORT_COLS])
    ws.freeze_panes = "B2"
    for col, width in zip("ABCDEFGHIJ", (6, 34, 18, 12, 15, 15, 28, 28, 10, 28)):
        ws.column_dimensions[col].width = width
    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return send_file(out, as_attachment=True, download_name=f"leads_{stamp}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


COLUMN_GUESS = {
    "name": ["name", "company", "company name", "business", "business name", "firm", "party", "party name", "customer"],
    "contact_person": ["contact", "contact person", "person", "owner", "contact name"],
    "phone": ["phone", "mobile", "phone number", "mobile number", "contact number", "number", "tel", "telephone", "phone 1"],
    "phone2": ["phone2", "phone 2", "alternate", "alternate number", "landline", "mobile 2"],
    "email": ["email", "e-mail", "email id", "mail"],
    "website": ["website", "web", "url", "site"],
    "address": ["address", "full address", "location"],
    "city": ["city", "town"], "state": ["state"], "pincode": ["pincode", "pin", "zip", "postal code"],
    "gstin": ["gst", "gstin", "gst no", "gst number"], "country": ["country"],
    "rating": ["rating", "stars"], "reviews": ["reviews", "review count", "no of reviews"], "category": ["category", "type", "business type"],
    "notes": ["notes", "remarks", "comment"], "tags": ["tags", "tag"], "stage": ["stage", "status"],
    "segment": ["segment"], "deal_value": ["deal value", "value", "amount"],
    "monthly_volume_kg": ["monthly kg", "kg/month", "monthly volume", "volume"],
}


def _map_columns(headers):
    m = {}
    for i, h in enumerate(headers):
        hl = str(h or "").strip().lower()
        for field, names in COLUMN_GUESS.items():
            if hl in names and field not in m.values():
                m[i] = field
                break
    return m


def _cell(v):
    """Excel stores phone numbers / pincodes as numbers: 9810012345.0 → '9810012345'."""
    if v is None:
        return None
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip() or None


@app.post("/api/import")
def import_file():
    f = request.files.get("file")
    if not f:
        return err("No file")
    name = f.filename.lower()
    rows = []
    if name.endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(f.read()), read_only=True, data_only=True)
        ws = wb.active
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
    else:
        text = f.read().decode("utf-8-sig", "replace")
        rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return err("The file is empty")
    mapping = _map_columns(rows[0])
    if "name" not in mapping.values():
        return err("Could not find a 'Name' / 'Company' column. Columns found: " + ", ".join(str(h) for h in rows[0]))
    tag = request.form.get("tag") or ""
    added = merged = 0
    for r in rows[1:]:
        rec = {mapping[i]: _cell(v) for i, v in enumerate(r) if i in mapping}
        if tag:
            rec["tags"] = ", ".join(filter(None, [rec.get("tags"), tag]))
        if rec.get("stage") and rec["stage"] not in leads.STAGES:
            rec.pop("stage")
        lid, how = leads.upsert(rec, "import")
        added += how == "added"
        merged += how == "merged"
    return ok(added=added, merged=merged, mapped={rows[0][i]: v for i, v in mapping.items()})


@app.post("/api/import/paste")
def import_paste():
    from scrapers.parse import text_block_entities
    from scrapers.sources import _to_lead
    data = request.get_json(force=True) or {}
    recs = text_block_entities(data.get("text") or "")
    if data.get("preview"):
        return ok(rows=[_to_lead(r, "paste", None) for r in recs][:200])
    added = merged = 0
    for r in recs:
        lead = _to_lead(r, "paste", data.get("keyword"))
        lead.pop("_source", None)
        if data.get("city") and not lead.get("city"):
            lead["city"] = data["city"]
        _, how = leads.upsert(lead, "paste")
        added += how == "added"
        merged += how == "merged"
    return ok(added=added, merged=merged, found=len(recs))


@app.route("/api/capture", methods=["POST", "OPTIONS"])
def capture():
    if request.method == "OPTIONS":
        return ok()
    from scrapers.sources import parse_capture
    data = request.get_json(force=True) or {}
    html, url = data.get("html") or "", data.get("url") or ""
    try:
        recs, src = parse_capture(html, url)
    except Exception as e:
        return err(f"Could not read this page: {e}")
    if data.get("preview"):
        return ok(rows=recs, source=src)
    if isinstance(data.get("keep"), list):
        recs = [recs[i] for i in data["keep"] if isinstance(i, int) and 0 <= i < len(recs)]
    added = merged = 0
    ids = []
    for r in recs:
        r.pop("_source", None)
        r["search_keyword"] = data.get("keyword") or None
        if data.get("keyword"):
            r["tags"] = data["keyword"]
        lid, how = leads.upsert(r, src)
        if lid:
            ids.append(lid)
        added += how == "added"
        merged += how == "merged"
    return ok(added=added, merged=merged, found=len(recs), source=src, ids=ids)


@app.get("/api/sessions")
def sessions():
    """Search sessions (one per lead search), newest first, with how many new leads each found and their grades."""
    rows = db.q("""SELECT id, status, params, progress, total, added, merged, created_at, started_at, finished_at, message
                   FROM jobs WHERE type='scrape' ORDER BY id DESC LIMIT 100""")
    grades = {}
    for r in db.q("SELECT first_job_id j, grade g, count(*) n FROM leads WHERE first_job_id IS NOT NULL GROUP BY 1, 2"):
        grades.setdefault(r["j"], {})[r["g"] or "D"] = r["n"]
    again = {r["j"]: r["n"] for r in db.q("SELECT job_id j, count(*) n FROM lead_jobs WHERE how='again' GROUP BY 1")}
    out = []
    for r in rows:
        p = json.loads(r.pop("params") or "{}")
        kws, pls = p.get("keywords") or [], p.get("places") or p.get("cities") or []
        g = grades.get(r["id"], {})
        r.update(keywords=len(kws), places=len(pls), kw_sample=kws[:3],
                 place_sample=[(x.get("label") if isinstance(x, dict) else x) for x in pls[:3]],
                 new=sum(g.values()), grades=g, again=again.get(r["id"], 0), until_dry=bool(p.get("until_dry")))
        out.append(r)
    older = db.q("SELECT count(*) n FROM leads WHERE first_job_id IS NULL", one=True)["n"]
    return ok(rows=out, other=older, total=db.q("SELECT count(*) n FROM leads", one=True)["n"])


@app.get("/api/duplicates")
def duplicates():
    groups = leads.find_duplicate_groups()
    for g in groups:
        g["leads"] = [lead_view(r) for r in db.q(f"SELECT * FROM leads WHERE id IN ({','.join(str(i) for i in g['ids'])})")]
    return ok(groups=groups)


@app.post("/api/duplicates/merge")
def dup_merge():
    data = request.get_json(force=True) or {}
    leads.merge_leads(int(data["keep"]), [int(i) for i in data.get("ids", [])])
    return ok()


# ====================================================================== tasks
@app.get("/api/tasks")
def list_tasks():
    scope = request.args.get("scope", "open")
    today_end = datetime.now().strftime("%Y-%m-%d 23:59:59")
    today_start = datetime.now().strftime("%Y-%m-%d 00:00:00")
    base = ("SELECT t.*, l.name lead_name, l.phone, l.city, l.grade, l.score, l.stage, l.phone_type, l.whatsapp "
            "FROM tasks t LEFT JOIN leads l ON l.id=t.lead_id")
    if scope == "today":
        rows = db.q(base + " WHERE t.done=0 AND t.due_at<=? ORDER BY t.due_at", (today_end,))
    elif scope == "overdue":
        rows = db.q(base + " WHERE t.done=0 AND t.due_at<? ORDER BY t.due_at", (today_start,))
    elif scope == "upcoming":
        rows = db.q(base + " WHERE t.done=0 AND t.due_at>? ORDER BY t.due_at LIMIT 300", (today_end,))
    elif scope == "done":
        rows = db.q(base + " WHERE t.done=1 ORDER BY t.done_at DESC LIMIT 200")
    else:
        rows = db.q(base + " WHERE t.done=0 ORDER BY t.due_at LIMIT 500")
    for r in rows:
        r["phone_display"] = display_phone(r.get("phone"))
        r["wa"] = wa_link(r.get("whatsapp") or (r.get("phone") if r.get("phone_type") in ("mobile", "phone") else None))
    return ok(rows=rows)


@app.post("/api/tasks")
def create_task():
    d = request.get_json(force=True) or {}
    due = (d.get("due_at") or db.now()).replace("T", " ")
    if len(due) == 10:
        due += " 11:00:00"
    elif len(due) == 16:
        due += ":00"
    tid = db.insert("tasks", {"lead_id": d.get("lead_id"), "title": d.get("title") or "Follow up",
                              "type": d.get("type") or "todo", "due_at": due, "created_at": db.now()})
    if d.get("lead_id"):
        nxt = db.q("SELECT min(due_at) d FROM tasks WHERE lead_id=? AND done=0", (d["lead_id"],), one=True)["d"]
        db.update("leads", d["lead_id"], {"next_followup_at": nxt})
    return ok(id=tid)


@app.patch("/api/tasks/<int:tid>")
def patch_task(tid):
    d = request.get_json(force=True) or {}
    upd = {}
    if "done" in d:
        upd["done"] = 1 if d["done"] else 0
        upd["done_at"] = db.now() if d["done"] else None
    if d.get("due_at"):
        due = d["due_at"].replace("T", " ")
        upd["due_at"] = due + (":00" if len(due) == 16 else "")
    if d.get("title"):
        upd["title"] = d["title"]
    db.update("tasks", tid, upd)
    t = db.q("SELECT lead_id FROM tasks WHERE id=?", (tid,), one=True)
    if t and t["lead_id"]:
        nxt = db.q("SELECT min(due_at) d FROM tasks WHERE lead_id=? AND done=0", (t["lead_id"],), one=True)["d"]
        db.update("leads", t["lead_id"], {"next_followup_at": nxt})
    return ok()


@app.delete("/api/tasks/<int:tid>")
def delete_task(tid):
    db.x("DELETE FROM tasks WHERE id=?", (tid,))
    return ok()


# ====================================================================== pipeline & calling
@app.get("/api/pipeline")
def pipeline():
    where, vals = lead_filter({**request.args, "dnc": request.args.get("dnc", "0")})
    out = []
    for st in leads.STAGES:
        rows = db.q(f"SELECT * FROM leads WHERE {where} AND stage=? ORDER BY score DESC LIMIT 150", vals + [st])
        agg = db.q(f"SELECT count(*) n, coalesce(sum(deal_value),0) v FROM leads WHERE {where} AND stage=?", vals + [st], one=True)
        out.append({"stage": st, "count": agg["n"], "value": agg["v"], "rows": [lead_view(r) for r in rows]})
    return ok(columns=out)


@app.get("/api/call_queue")
def call_queue():
    """Smart calling order: overdue/due follow-ups first, then best-scoring fresh leads."""
    where, vals = lead_filter(request.args)
    end = datetime.now().strftime("%Y-%m-%d 23:59:59")
    max_attempts = 1  # kept for older phone apps; the call plan now decides when to stop
    rows = db.q(f"""SELECT id, name, score, grade, stage, next_followup_at, call_attempts FROM leads
        WHERE {where} AND phone IS NOT NULL AND phone!='' AND stage NOT IN ('Won','Lost') AND coalesce(plan_status,'')!='stopped' AND ?>0
          AND (grade IN ('A','B','C') OR plan_grade IS NOT NULL OR coalesce(tags,'') LIKE '%enquiry%' OR last_contacted_at IS NOT NULL)
        ORDER BY CASE WHEN next_followup_at IS NOT NULL AND next_followup_at<=? THEN 0
                      WHEN last_contacted_at IS NULL THEN 1 ELSE 2 END,
                 CASE WHEN next_followup_at IS NOT NULL AND next_followup_at<=? THEN next_followup_at END,
                 score DESC LIMIT 400""", vals + [max_attempts, end, end])
    rows = [r for r in rows if not (r["next_followup_at"] and r["next_followup_at"] > end)]
    return ok(ids=[r["id"] for r in rows], count=len(rows))


@app.get("/api/call_script/<int:lid>")
def call_script(lid):
    lead = db.q("SELECT * FROM leads WHERE id=?", (lid,), one=True)
    scripts = emailer.templates_for(lead, "call_script")
    seg = lead.get("segment") or "zz"
    t = next((x for x in scripts if seg in (x.get("segment") or "").split(",")), None) or (scripts[0] if scripts else None)
    tips = (db.get_setting("call_scripts", {}) or {}).get(lead.get("segment") or "", "")
    body = ""
    if t:
        try:
            _, body = emailer.render("", t["body"], lead)
        except Exception as e:
            body = f"(script template error: {e})"
    return ok(script=body, tips=tips)


# ====================================================================== jobs
@app.get("/api/jobs")
def list_jobs():
    rows = db.q("SELECT id,type,params,status,progress,total,found,added,merged,message,created_at,started_at,finished_at FROM jobs ORDER BY id DESC LIMIT 40")
    for r in rows:
        r["params"] = json.loads(r["params"] or "{}")
    return ok(rows=rows)


@app.get("/api/jobs/<int:jid>")
def get_job(jid):
    r = db.q("SELECT * FROM jobs WHERE id=?", (jid,), one=True)
    if not r:
        return err("Not found", 404)
    r["params"] = json.loads(r["params"] or "{}")
    return ok(job=r)


@app.post("/api/jobs")
def new_job():
    d = request.get_json(force=True) or {}
    t = d.get("type")
    if t not in jobs.RUNNERS:
        return err("Unknown job type")
    p = d.get("params") or {}
    if t == "scrape" and (not p.get("sources") or not p.get("keywords")):
        return err("Pick at least one source and one keyword")
    if t == "scrape" and not (p.get("places") or p.get("cities")):
        return err("Pick at least one city")
    return ok(id=jobs.create_job(t, p))


@app.post("/api/jobs/<int:jid>/resume")
def resume_job(jid):
    """Run a stopped / interrupted search again; searches that already finished are skipped."""
    j = db.q("SELECT type, params FROM jobs WHERE id=?", (jid,), one=True)
    if not j or j["type"] != "scrape":
        return err("Only searches can be resumed")
    p = json.loads(j["params"] or "{}")
    p["skip_recent_days"] = max(int(p.get("skip_recent_days") or 0), 90)
    p["resumed_from"] = jid
    return ok(id=jobs.create_job("scrape", p))


@app.post("/api/jobs/<int:jid>/cancel")
def cancel_job(jid):
    db.x("UPDATE jobs SET status='cancelled', finished_at=? WHERE id=? AND status IN ('queued','running','paused')", (db.now(), jid))
    return ok()


@app.get("/api/searches_done")
def searches_done():
    return ok(rows=db.q("SELECT * FROM searches_done ORDER BY ran_at DESC LIMIT 500"))


# ====================================================================== keywords
@app.get("/api/keywords")
def list_keywords():
    return ok(rows=db.q("SELECT * FROM keywords ORDER BY priority, segment, keyword"))


@app.post("/api/keywords")
def add_keywords():
    d = request.get_json(force=True) or {}
    n = 0
    for k in [x.strip() for x in re.split(r"[\n,]", d.get("keywords") or "") if x.strip()]:
        exists = db.q("SELECT id, market FROM keywords WHERE keyword=?", (k.lower(),), one=True)
        market = d.get("market") or "india"
        if exists:
            if exists["market"] != market and exists["market"] != "both":
                db.x("UPDATE keywords SET market='both', active=1 WHERE id=?", (exists["id"],))
            continue
        db.x("INSERT INTO keywords(keyword, segment, priority, active, market) VALUES(?,?,?,1,?)",
             (k.lower(), d.get("segment") or "other", int(d.get("priority") or 2), market))
        n += 1
    return ok(added=n)


# ====================================================================== cities
@app.get("/api/cities")
def list_cities():
    return ok(rows=db.q("SELECT * FROM cities ORDER BY country='India' DESC, country, tier, name"))


@app.post("/api/cities")
def add_cities():
    """Add one or more cities / areas: {"names": "Leicester\nWembley, London", "country": "United Kingdom"}"""
    from core.utils import canonical_country
    d = request.get_json(force=True) or {}
    country = canonical_country(d.get("country")) or "India"
    n = 0
    for name in [x.strip() for x in re.split(r"[\n;]", d.get("names") or "") if x.strip()]:
        city = d.get("city") or (name.split(",")[-1].strip() if "," in name else name)
        try:
            db.x("INSERT INTO cities(name, city, region, country, tier, active) VALUES(?,?,?,?,?,1)",
                 (name, city, d.get("region") or "", country, int(d.get("tier") or 1)))
            n += 1
        except Exception:
            db.x("UPDATE cities SET active=1 WHERE name=? AND country=?", (name, country))
    return ok(added=n)


@app.patch("/api/cities/<int:cid>")
def patch_city(cid):
    d = request.get_json(force=True) or {}
    db.update("cities", cid, {k: v for k, v in d.items() if k in ("name", "city", "region", "country", "tier", "active")})
    return ok()


@app.delete("/api/cities/<int:cid>")
def delete_city(cid):
    db.x("DELETE FROM cities WHERE id=?", (cid,))
    return ok()


@app.patch("/api/keywords/<int:kid>")
def patch_keyword(kid):
    d = request.get_json(force=True) or {}
    db.update("keywords", kid, {k: v for k, v in d.items() if k in ("keyword", "segment", "priority", "active", "market")})
    return ok()


@app.delete("/api/keywords/<int:kid>")
def delete_keyword(kid):
    db.x("DELETE FROM keywords WHERE id=?", (kid,))
    return ok()


# ====================================================================== templates & sequences
@app.get("/api/templates")
def list_templates():
    return ok(rows=db.q("SELECT * FROM templates ORDER BY channel, id"))


@app.post("/api/templates")
def save_template():
    d = request.get_json(force=True) or {}
    rec = {k: d.get(k) for k in ("name", "channel", "segment", "subject", "body", "market")}
    rec["market"] = rec.get("market") or ""
    rec["updated_at"] = db.now()
    try:
        emailer.ENV.from_string(rec.get("subject") or "")
        emailer.ENV.from_string(rec.get("body") or "")
    except Exception as e:
        return err(f"Template syntax error: {e}")
    if d.get("id"):
        db.update("templates", int(d["id"]), rec)
        return ok(id=int(d["id"]))
    rec["created_at"] = db.now()
    return ok(id=db.insert("templates", rec))


@app.delete("/api/templates/<int:tid>")
def delete_template(tid):
    db.x("DELETE FROM templates WHERE id=?", (tid,))
    return ok()


@app.post("/api/templates/preview")
def preview_template():
    d = request.get_json(force=True) or {}
    lead = db.q("SELECT * FROM leads WHERE id=?", (int(d.get("lead_id") or 0),), one=True) or \
        db.q("SELECT * FROM leads ORDER BY score DESC LIMIT 1", one=True) or \
        {"id": 0, "name": "Sharma Masala Udyog", "city": "Jaipur", "segment": "spice_manufacturer", "contact_person": "Rakesh Sharma"}
    try:
        subj, body = emailer.render(d.get("subject") or "", d.get("body") or "", lead)
    except Exception as e:
        return err(f"Template error: {e}")
    return ok(subject=subj, body=body, lead_name=lead["name"])


@app.get("/api/sequences")
def list_sequences():
    rows = db.q("SELECT * FROM sequences ORDER BY id")
    for r in rows:
        r["steps"] = json.loads(r["steps"] or "[]")
        r["stats"] = {x["status"]: x["n"] for x in db.q("SELECT status, count(*) n FROM enrollments WHERE sequence_id=? GROUP BY status", (r["id"],))}
    return ok(rows=rows)


@app.post("/api/sequences")
def save_sequence():
    d = request.get_json(force=True) or {}
    rec = {"name": d.get("name") or "Sequence", "active": 1 if d.get("active", True) else 0,
           "steps": json.dumps(d.get("steps") or [])}
    if d.get("id"):
        db.update("sequences", int(d["id"]), rec)
        return ok(id=int(d["id"]))
    rec["created_at"] = db.now()
    return ok(id=db.insert("sequences", rec))


@app.delete("/api/sequences/<int:sid>")
def delete_sequence(sid):
    db.x("DELETE FROM enrollments WHERE sequence_id=?", (sid,))
    db.x("DELETE FROM sequences WHERE id=?", (sid,))
    return ok()


@app.get("/api/sequences/<int:sid>/enrollments")
def seq_enrollments(sid):
    rows = db.q("""SELECT e.*, l.name, l.email, l.city, l.grade FROM enrollments e JOIN leads l ON l.id=e.lead_id
                   WHERE e.sequence_id=? ORDER BY CASE e.status WHEN 'active' THEN 0 ELSE 1 END, e.next_send_at LIMIT 1000""", (sid,))
    return ok(rows=rows)


@app.post("/api/enrollments/<int:eid>/<action>")
def enrollment_action(eid, action):
    if action == "stop":
        db.update("enrollments", eid, {"status": "stopped"})
    elif action == "resume":
        db.update("enrollments", eid, {"status": "active", "next_send_at": db.now()})
    elif action == "delete":
        db.x("DELETE FROM enrollments WHERE id=?", (eid,))
    return ok()


# ====================================================================== email
@app.get("/api/email/log")
def email_log():
    rows = db.q("SELECT g.*, l.name FROM email_log g LEFT JOIN leads l ON l.id=g.lead_id ORDER BY g.id DESC LIMIT 300")
    es = emailer.email_settings()
    return ok(rows=rows, sent_today=emailer.sent_today(), limit=emailer.effective_limit(es), target=int(es["daily_limit"]),
              ramp=bool(es.get("ramp_enabled")), alert=(db.get_setting("email_alert") or {}).get("msg"))


@app.get("/api/email/replies")
def email_replies():
    rows = db.q("SELECT a.*, l.name FROM activities a JOIN leads l ON l.id=a.lead_id WHERE a.type='reply' ORDER BY a.id DESC LIMIT 200")
    return ok(rows=rows)


@app.post("/api/email/test")
def email_test():
    return ok(result=emailer.test_connection())


@app.post("/api/email/check_inbox")
def email_check():
    try:
        return ok(result=emailer.check_inbox())
    except Exception as e:
        return err(str(e))


@app.post("/api/email/send_next")
def email_send_next():
    try:
        return ok(result=emailer.tick(force=True))
    except Exception as e:
        return err(str(e))


@app.get("/api/ai/status")
def ai_status():
    from core import gpu
    return ok(**emailer.ai_status(), settings=emailer.ai_settings(), gpu=gpu.status())


@app.post("/api/ai/speedtest")
def ai_speedtest():
    from core import gpu
    return ok(**gpu.speed_test())


# ====================================================================== settings & backup
ALLOWED_SETTINGS = {"profile", "email", "scraper", "scoring", "ai", "hooks", "call_scripts"}


@app.get("/api/settings")
def get_settings():
    from core.library import HOOKS
    es = emailer.email_settings()
    es["password"] = "••••••••" if es.get("password") else ""
    hooks = dict(HOOKS)
    hooks.update(db.get_setting("hooks", {}) or {})
    return ok(profile=emailer.profile(), email=es, scraper=db.get_setting("scraper", {}), scoring=scoring.config(),
              ai=emailer.ai_settings(), hooks=hooks, call_scripts=db.get_setting("call_scripts", {}),
              presets=emailer.PRESETS, db_path=db.DB_PATH)


@app.post("/api/settings/<key>")
def set_settings(key):
    if key not in ALLOWED_SETTINGS:
        return err("Unknown settings group")
    d = request.get_json(force=True) or {}
    cur = db.get_setting(key, {}) or {}
    if key == "email" and d.get("password", "").startswith("••"):
        d.pop("password")
    cur.update(d)
    db.set_setting(key, cur)
    if key == "email" and d.get("sending_enabled"):
        emailer.set_alert(None)
    if key == "scoring":
        jobs.create_job("rescore", {})
    if key == "profile" and d.get("sender_name") and not (db.get_setting("email", {}) or {}).get("from_name"):
        e = db.get_setting("email", {}) or {}
        e["from_name"] = d["sender_name"]
        db.set_setting("email", e)
    return ok()


@app.post("/api/rescore")
def rescore_all():
    return ok(id=jobs.create_job("rescore", {}))


@app.get("/api/backup")
def backup():
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    bdir = os.path.join(os.path.dirname(db.DB_PATH), "backups")
    os.makedirs(bdir, exist_ok=True)
    path = os.path.join(bdir, f"backup_{stamp}.db")
    import sqlite3
    src = db.conn()
    dst = sqlite3.connect(path)
    src.backup(dst)
    dst.close()
    return send_file(path, as_attachment=True, download_name=f"leaddesk_backup_{stamp}.db")


@app.post("/api/restore")
def restore():
    f = request.files.get("file")
    if not f:
        return err("No file")
    tmp = os.path.join(os.path.dirname(db.DB_PATH), "restore_upload.db")
    f.save(tmp)
    import sqlite3
    try:
        c = sqlite3.connect(tmp)
        c.execute("SELECT count(*) FROM leads").fetchone()
        c.close()
    except Exception:
        return err("That file is not a LeadDesk backup")
    # keep a safety copy of the current data first
    shutil.copy(db.DB_PATH, db.DB_PATH + ".before_restore")
    src = sqlite3.connect(tmp)
    src.backup(db.conn())
    src.close()
    return ok()


# ====================================================================== phone app
import mobile_api  # noqa: E402

mobile_api.register(app, lead_view=lead_view, lead_filter=lead_filter)


def _start_phone_port():
    """Second listener, used only by the phone tunnel (Cloudflare / Tailscale). Everything on it is treated as remote."""
    from werkzeug.serving import make_server
    port = remote.remote_port()
    try:
        srv = make_server("127.0.0.1", port, app, threaded=True)
    except OSError:
        print(f"  (phone port {port} is busy — set LEADDESK_REMOTE_PORT to another number)")
        return
    threading.Thread(target=srv.serve_forever, daemon=True, name="phone-port").start()


def _already_running():
    """True if LeadDesk is already running on this port (e.g. start.bat double-clicked twice)."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", PORT))
        return False
    except OSError:
        try:
            import urllib.request
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/meta", timeout=3) as r:
                return r.status == 200
        except Exception:
            print(f"\n  Port {PORT} is used by another program. Close it, or start LeadDesk with another port:\n"
                  f"  set LEADDESK_PORT=5600   (then run start.bat again)\n")
            raise SystemExit(1)
    finally:
        s.close()


def main():
    if _already_running():
        print(f"\n  LeadDesk is already running — opening it in your browser (http://localhost:{PORT}).\n")
        webbrowser.open(f"http://localhost:{PORT}")
        return
    seed.seed()
    jobs.start()
    notifier.start()
    _start_phone_port()
    from core import cloudflare
    cloudflare.autostart()
    import atexit
    atexit.register(cloudflare.stop_connector)
    url = f"http://localhost:{PORT}"
    print(f"\n  LeadDesk is running →  {url}\n  (keep this window open; press Ctrl+C to stop)\n")
    if os.environ.get("LEADDESK_NO_BROWSER") != "1":
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()
    app.run(host="127.0.0.1", port=PORT, debug=False, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()
