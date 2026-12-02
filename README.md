# LeadDesk — your own lead engine for hing (asafoetida) B2B sales

LeadDesk runs **entirely on your laptop**. It finds businesses that buy hing in bulk, cleans and de-duplicates them,
scores who to call first, runs your calling sessions, sends personalised cold emails from your own mailbox,
and reminds you about every follow-up. No subscriptions and no paid APIs — it uses your internet connection only
to open websites, and your laptop does all the work. Your data stays in one file on your computer.

---

## 1. Install (Windows, about 5 minutes)

1. Install **Python 3.11 or newer** from <https://www.python.org/downloads/>.
   On the first installer screen, tick **“Add python.exe to PATH”**.
2. Unzip the `LeadDesk` folder somewhere permanent, e.g. `Documents\LeadDesk`.
3. Double-click **`start.bat`**.
   The first run installs what it needs (2–3 minutes). Then your browser opens **http://localhost:5577**.
4. Keep the black window open while you use LeadDesk. Close it to stop.

Next time, just double-click `start.bat` again.
**Updating to a new version:** close LeadDesk, unzip the new version over the old folder (replace files), and
start it again. Your leads and settings in the `data` folder are kept and upgraded automatically.
(Mac / Linux: run `./start.sh` in Terminal.)

LeadDesk drives the **Microsoft Edge** (or Chrome) that is already on your computer to search sites, so nothing
else needs downloading. If neither is found, run `python -m playwright install chromium` once.

---

## 2. Your first 20 minutes

1. **Settings → Business profile** — check company name, your name, add your phone/WhatsApp and products.
   These go into emails, WhatsApp messages and call scripts.
2. **Find leads** — first click **Test browser** (one time, ~20 seconds) to confirm searches can run on your laptop.
   Then choose **India**, click **Pick top 10** keywords, choose *Delhi NCR*, keep *Cross-check on IndiaMART* ticked, press **Start search**.
   A browser window opens and works through the searches at a human pace. You can keep working.
   - If a site asks “are you human?”, solve it in that window — the job waits for you.
   - For JustDial / IndiaMART, log in once in that window with your own account to see more phone numbers.
     The login is remembered.
3. **Leads** — sorted by score. Grade **A** = call first. Click any name for the full record and *why this score*.
4. **Call mode** — pick grades A + B and start. Each lead shows the phone (click to dial), a Hinglish call
   script for that kind of business, and one-click outcomes (keys 1–0). Follow-ups are scheduled automatically.
5. **Settings → Email** — connect Gmail (with an *App password*) or Zoho Mail, click *Test connection*.
6. **Email campaigns** — on the *Standard 4-touch* sequence click **Add leads** (grade A/B with email), then switch
   **Automatic sending** on. Emails go out one by one within your daily limit and stop when someone replies.

---

## 3. What's inside

Built from what the leading lead-generation, CRM and cold-email tools offer (HubSpot, Zoho CRM, Pipedrive,
Apollo, Instantly, Lemlist, LeadSquared), trimmed to what a one-person B2B sales desk actually uses —
plus things those tools don't do for an Indian hing business.

**What's new in version 3.1 (state-wise cities, fair Google Maps scoring)**
- **Fair scoring for Google-Maps-only searches.** A lead found only on Google Maps is no longer marked down for the
  GST number and "listed on several directories" points that only an IndiaMART / JustDial check can give: its Fit is
  judged out of what Maps can show. Leads outside India are treated the same way.
- **Reviews judged by type of business.** Factories, wholesalers and importers get few Google reviews even when they are
  big, so they reach full review points at 150 reviews; shops, hotels and restaurants need 1,000. A masala factory with
  40 reviews now outranks a sweet shop with 3,000. Both numbers are in Settings → Lead scoring.
- **Every state of India, with its cities.** Find leads → *Which cities* → **Show** has *Top cities* (unchanged) plus all
  36 states and union territories — about 1,600 cities and district towns, biggest first. Pick a state, then
  **Select all**, **Only the big cities** or **Top 25**. You can select several states. Delhi includes its wholesale
  markets and industrial areas (Okhla, Naraina, Bawana, Khari Baoli, Sadar Bazar…).
- Small towns are searched with their state added ("Lalganj, Bihar"), because many town names exist in several states.
- **Big runs go best-first and can be resumed.** Biggest cities are searched first with every keyword, then smaller towns.
  Stop any time and press **Resume** on the job — finished searches are skipped.
- Leads and Keywords & cities can be filtered by state.

### Searching every keyword in a whole state

It works, but it's big. Uttar Pradesh has about 160 cities and towns and LeadDesk has about 135 India keywords:
that's over 20,000 Google Maps searches, roughly 3–4 weeks if the laptop ran day and night. Many keywords also find the
same businesses again (they are merged, but it still costs time). A better way to cover a state:

1. **Top keywords × big cities first** (one evening): Show → the state → **Only the big cities**, keywords → **Pick top 10**.
   That's about 200 searches, and it's where most bulk hing buyers are.
2. **Top keywords × every town** (overnight or two): **Select all** in the state, same 10 keywords. Lower *Max results per
   search* to 20 — small towns rarely have more.
3. **Add more keywords in waves**, one buyer type at a time (e.g. all namkeen + pickle keywords one night, caterers and
   hotels the next). Keep *skip searches done in the last 30 days* ticked so nothing is repeated.
4. Use **Stop** / **Resume** freely — progress is never lost — and check the Leads page (filter by state, grade A/B)
   between waves to start calling while the rest runs.

**What's new in version 3 (easier, more reliable)**
- **Simpler screens:** Settings shows only Business profile, Email and Backup; tick *Show advanced settings*
  for scoring, lead finding, email hooks and local AI. Find leads keeps extra sources and options folded away
  (with sensible defaults). Leads shows 4 filters until you click *More filters*. Click anywhere on a row to open a lead.
- **Smarter call follow-ups:** an unanswered morning call is retried the same afternoon, an afternoon one the next
  morning (11:00 / 16:00 — the times business owners pick up most; lunch hours avoided). No follow-ups on Sundays.
  After 5 unanswered calls in a row a lead rests for 3 weeks instead of clogging your queue. People you have
  actually spoken to never drop out of Call mode.
- **Cleaner tasks:** a new follow-up replaces the old one (no pile-up of duplicate reminders); your own tasks
  (e.g. “Send rate list”) are never closed automatically.
- **Email that protects itself:** new mailboxes warm up automatically (15/day, rising to your limit); sending pauses
  on its own if bounces climb above 5% or the mailbox login fails, with a clear notice on the dashboard; a dropped
  internet connection no longer breaks sequences — it just retries every 15 minutes. Automated follow-up emails
  stop as soon as a lead is Interested (you're talking now). Replies from a colleague at the same company are
  recognised. The inbox check is much lighter (headers first) and never logs the same reply twice.
- **Fixes:** Excel phone numbers like 9810012345.0 now import correctly; “wrong number” with no backup number removes
  the lead from the call queue; “not interested” no longer un-wins a won customer; sending times like 9:30 work;
  starting LeadDesk twice just opens the running copy; start.bat finds Python more reliably.

**What's new in version 2**
- **Google Maps is the primary search engine.** IndiaMART / JustDial are used to *cross-check* the best Google
  leads: a match adds GST number, TrustSEAL, business type, contact person and a second rating, and the lead earns
  “found on several directories” points. (You can still search IndiaMART, TradeIndia and JustDial directly.)
- **Reputation scoring: stars + reviews.** A new 20-point part of the score uses the Google rating *and* the number
  of reviews. Review count earns points on a rising curve (10 → 100 → 1,000 reviews), because it shows how busy and
  how big a business is. Stars are smoothed, so 5.0★ from 3 reviews can't beat 4.5★ from 900, and a clearly poor
  rating loses points. Every setting is adjustable with live examples (Settings → Lead scoring).
- **Global markets.** Pick *Global (exports)* in Find leads: 45 countries, 150+ cities and diaspora neighbourhoods
  (Southall, Wembley, Edison NJ, Devon Avenue, Bur Dubai, Little India Singapore, Harris Park, Durban…), and
  40+ export keywords (spice importer, Indian food distributor, foodstuff trading, cash and carry, Indian grocery
  store, ISKCON & Swaminarayan temple kitchens…). Phone numbers, WhatsApp links, email templates, WhatsApp
  messages and the call script switch to the right country and language automatically.
- **Add any missing keyword or city** right on the Find leads page, or manage them all on the new
  **Keywords & cities** page (any city in any country; search areas separately for more results).
- Leads table shows ★ rating and review count, with filters for minimum rating, minimum reviews and country.
- Permanently closed businesses on Google Maps are skipped automatically.

**Lead generation**
- Searches **Google Maps** (primary) and optionally **IndiaMART, TradeIndia, JustDial** and the open web for every keyword × city you choose.
- **125+ ready-made keywords** across 14 buyer segments (hing processors, masala makers, namkeen, pickle/papad,
  ready-to-eat, wholesalers/HoReCa suppliers, exporters, hotels, caterers incl. Jain caterers, institutional
  kitchens, ayurvedic churna/hing-goli makers, retail chains, restaurants, sweet shops) and **70+ cities** with
  spice/namkeen hubs (Hathras, Bikaner, Ratlam, Unjha, Indore, Rajkot…). Edit or add your own anytime.
- Opens company profile pages for **GST, contact person, turnover, employees, TrustSEAL, year established**.
- **Website enrichment**: visits each company's own site (home + contact/about pages) for emails, mobile numbers,
  WhatsApp, GSTIN, social links, owner/director name. Finds the website first if it's missing.
- **“📥 Send to LeadDesk” bookmark**: while browsing IndiaMART/JustDial/TradeIndia/Maps normally, one click saves
  every business on the page. The most reliable method on sites that block automated searches.
- **Import** Excel/CSV (columns auto-detected) and **paste** copied text — your old call sheets come in too.
- Remembers which keyword/city searches were done, so re-runs skip them for 30 days.

**Data quality**
- Indian phone normalisation (mobile vs landline vs toll-free, STD codes, IndiaMART virtual numbers).
- Automatic **de-duplication & merging** across sources by phone, email, website and name + city,
  plus a duplicate finder to review and merge by hand.
- Email ranking (purchase@ / owner / info@ on the company domain first; hr@/careers@ last).
- Bounce detection and a do-not-contact list that is respected everywhere.

**Lead management (CRM)**
- Leads table with search, filters (stage, grade, segment, city, source, has email/mobile, follow-up due…),
  sorting, bulk actions (stage, tag, segment, enrich, export, email sequence, merge, delete) and Excel export.
- Full lead record: contact details, deal (monthly kg, ₹ value, product, price quoted), tags, notes, tasks,
  complete history timeline.
- **Pipeline board** (New → Contacted → Follow-up → Interested → Sample Sent → Negotiation → Won/Lost) with drag & drop.
- **Follow-ups**: due today / overdue / upcoming, snooze, done — with a badge in the sidebar.
- **Automation**: logging an outcome moves the stage, books the next follow-up (e.g. no answer → retry tomorrow
  11 am; interested → 2 days), creates “Send sample” tasks, closes due tasks and stops emails when a deal closes.

**Lead scoring (0–100, fully explained)**
- **Fit** (up to 40): segment value (you set the weights), size signals (Pvt Ltd, chains, factory, ISO/FSSAI,
  TrustSEAL), hing-relevant words on their site/listing (sambar, namkeen, Jain, no-onion…), priority cities, GST,
  found on several directories.
- **Reputation** (up to 20): star rating and number of reviews (Google first, else JustDial / IndiaMART).
- **Reachability** (up to 15): mobile/WhatsApp, company email, website, named contact.
- **Engagement** (−30 to +30): stage reached, interested/sample/price-asked/replied; minus for not interested,
  wrong number, repeated no-answers.
- Grades A/B/C/D, and every lead shows exactly which points it got and why.

**Calling**
- Call mode: smart queue (overdue follow-ups → never-called by score → rest), big click-to-dial number,
  segment-specific Hinglish script with objection handling, keyboard shortcuts, notes, monthly-kg capture.
- **WhatsApp** click-to-chat with templates (opens WhatsApp app/web with the message ready; logged on the lead).
  No WhatsApp automation, so no risk to your number.

**Cold email**
- Sends through **your own Gmail / Zoho / Outlook** mailbox (SMTP) — no email service fees.
- Templates with personalisation variables, conditions, **spintax** (`{Hi|Hello|Namaste}`) so each email differs,
  and **segment hooks** — a sentence written for each kind of buyer (masala maker vs caterer vs wholesaler).
- **Sequences**: intro + follow-ups on day 0/3/7/14, sent as replies in the same thread; the intro automatically
  matches the lead's segment.
- **Deliverability safeguards**: daily limit (default 40), random 90–240 s gaps, office-hours sending window,
  working days only, plain-text emails, opt-out line.
- **Inbox watcher (IMAP)**: detects replies (stops the sequence, creates a task, raises the score),
  “STOP” opt-outs (do-not-contact) and bounces (marks the email bad).

**Optional local AI** (free, private): with [Ollama](https://ollama.com) installed, a small model on your laptop writes
a personalised opening line from each lead's website (`{{ ai_line }}`) and can rewrite any email on request.

**Dashboard**: leads by grade/segment/source/city, pipeline value and won kg/month, 14-day activity chart,
call outcomes, hottest leads to work next.

**Backup / restore** of everything in one click.

---

## 4. A simple weekly rhythm

| When | What |
|---|---|
| Monday morning | *Find leads*: 1–2 segments × 3–5 cities. Let it run while you work. |
| Daily, 11 am–1 pm & 3–5 pm | *Call mode* on grade A/B + due follow-ups. Aim for 25–40 dials. |
| After each “interested” | WhatsApp the rate list (template) and log the sample request. |
| Daily (automatic) | Email sequence works through A/B leads with email; check *Replies*. |
| Friday | *Pipeline* review: move deals, set values; download a *Backup*. |

---

## 5. Selling abroad — read this first

- **Target importers and distributors first.** Shops, restaurants and temples abroad almost never import a few
  kilos from India; they buy from a local importer. One importer can supply hundreds of shops, so the export
  keywords put *Importers & food distributors* at the top. When you call a shop, ask who supplies their hing —
  that name is your real lead.
- **Paperwork for exporting spices.** Indian spice exporters need an IEC (Import Export Code) and Spices Board
  registration (CRES) in addition to FSSAI, and each destination has its own food-import rules (for example,
  US FDA food facility registration). Check these before quoting prices abroad.
- **Calling abroad:** the call script reminds you to call 10:00–16:00 *their* time. WhatsApp is usually the
  cheapest first touch for overseas leads.

## 6. Good to know (please read)

- **Websites change.** IndiaMART, JustDial and Google change their pages from time to time. LeadDesk reads pages in
  several independent ways (structured data, page data, result cards, plain text) so it degrades gracefully,
  but a source may occasionally return fewer results. The bookmark and paste options always work.
- **Use the sites fairly.** These directories' terms restrict automated collection. LeadDesk is built for modest,
  personal-scale use: one search at a time, human-like pauses, a visible browser, and you solve any verification
  checks yourself — it never tries to get around them. Don't run huge batches back-to-back; if a site starts
  asking for verification often, slow down (Settings → Lead finding → pauses) or use the bookmark instead.
- **Cold email etiquette.** Email only businesses, keep the opt-out line, honour STOP replies (automatic), and keep
  volumes modest. With a new or rarely-used mailbox, start at 10–15 emails/day for the first two weeks and
  raise slowly. If you send from your own domain (e.g. sales@yourcompany.in), make sure SPF and DKIM are set up
  in your domain/email provider settings.
- **Gmail needs an App password** (Google Account → Security → 2-Step Verification → App passwords).
- **Your data** is in `data/leaddesk.db`. Back it up weekly (Settings → Backup).

---

## 7. Troubleshooting

| Problem | Fix |
|---|---|
| `start.bat` says Python not found | Reinstall Python and tick “Add python.exe to PATH”. |
| “Could not start a browser” | Settings → Lead finding → Browser: choose Edge or Chrome; or run `python -m playwright install chromium`. |
| A search finds 0 results | Open the log (Find leads → click the job). If the site showed a check, solve it in the window and re-run. Try the 📥 bookmark on that site. |
| Email test fails (Gmail) | Use an App password, not your normal password; SMTP smtp.gmail.com port 587. |
| Port 5577 busy | Set environment variable `LEADDESK_PORT=5600` before starting. |

---

## 8. Folder layout

```
LeadDesk/
  app.py              web server + API (Flask)
  core/               database, scoring, de-duplication, email engine, background jobs, keyword & city library
                      (world.py = countries, global cities, export keywords and templates)
  scrapers/           Google Maps / IndiaMART / TradeIndia / JustDial / web search, website enrichment,
                      crosscheck.py (verify Google leads on IndiaMART / JustDial)
  static/             the app you see in the browser (HTML/CSS/JS, works offline)
  tests/              offline tests for the page parsers
  data/               your database, browser profile and backups (created on first run)
```
