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

## 3. Use LeadDesk from your phone (new in version 4)

Your phone becomes the remote control: start searches, call leads, log what happened and get alerts —
while the laptop does the heavy work and keeps all the data. It is a web app you install from the browser
(no Play Store needed), works on Android and iPhone, and keeps working offline with the last data it saw.

**Why a free Cloudflare account is involved (and what it does not do)**
Your laptop is the server: every search, score, email and lead stays on it. But home internet in India (Jio, Airtel…)
does not let a phone on 4G/5G call into a laptop directly — there is no public address to call. So a small program
from Cloudflare (*cloudflared*) runs **on your laptop** and dials *out* to Cloudflare, which only passes your phone's
messages through. No domain needed, nothing to buy, no port opened on your router.

**One-time setup (about 10 minutes) — on the laptop: Settings → 📱 Phone app**

Choose how phones get in (top of the page):
- **No card needed** (default) — no Zero Trust at all. Only phones you pair from this laptop get in: Cloudflare
  turns away every request without a paired phone's key before it reaches the laptop, and LeadDesk checks the key
  again itself.
- **Plus Cloudflare email login** — an extra login page in front (Cloudflare emails you a code about once a month).
  Needs Cloudflare Zero Trust, whose Free plan asks for card details (₹0 charged). You can switch later.

1. **Free Cloudflare account.** Sign up at dash.cloudflare.com and confirm your email. (Email-login option only:
   also open **Zero Trust** once and pick the **Free** plan.)
2. **Setup key.** Click **Open Cloudflare with the key pre-filled**, add the two permissions marked ➕
   (*Cloudflare Tunnel → Edit*, *Connectivity Directory → Admin*), then **Create Token** and copy it.
3. **Paste the key, press Connect.** LeadDesk does the rest by itself in 1–3 minutes: downloads Cloudflare's
   connector, creates a private tunnel to this laptop, gives you a free address `leaddesk-phone.<yours>.workers.dev`,
   and checks the address like a stranger would. The key is used once and **not kept** — delete it in Cloudflare
   afterwards if you like.
4. **Pair your phone.** Press **Pair a phone**, scan the QR code, tap **Connect** (email-login option: enter the
   code Cloudflare emails you first). Then install it: Chrome menu → **Install app** (iPhone: Safari → Share → **Add to
   Home Screen**, then pair inside the app — alerts only work from the Home Screen app on iPhone).
5. **Keep it reachable.** Turn on alerts on the phone; on the laptop choose **Stop Windows from sleeping: always**
   and **Start LeadDesk when I log in**. Keep the laptop plugged in and set Windows *Lid close action → When
   plugged in: Do nothing*. The connector starts and stops together with LeadDesk.

*Other ways (advanced, on the same page):* your own domain with Cloudflare Tunnel, or Tailscale (its free plan is
for personal, non-business use).

**What the phone app does**
- **Home** — the laptop's live status (online, battery, the search running now with progress, “needs you”
  when a site asks for a human check), today's follow-ups, new A-grade leads, replies, calls; switch email
  sending on/off.
- **Find** — build a search with the same keywords, cities and options as the laptop; *Top 10 new* keywords;
  city groups (Delhi NCR, spice hubs, Gulf, UK…); add a new keyword or city on the spot. **Save** a search
  and switch on **Auto-pilot** to have the laptop run it by itself (e.g. every Monday 9:00).
- **Searches** — live progress, the laptop's log, stop a search, then *Call these* or *Share Excel* for the new leads.
- **Leads** — search and filter (grade, follow-up due, has mobile, never contacted, starred, abroad), sort,
  share the list as an Excel file to WhatsApp/email. Each lead: call, WhatsApp (templates), email from your
  own mailbox, map directions, star, stage, follow-ups, notes, edit, history and *why this score*.
- **Call mode** — a calling queue (due follow-ups first, then the best never-called leads). Big number,
  one-tap dial, the Hinglish call script; when you come back from the call LeadDesk **asks what happened**
  (it even shows the call length) and books the next follow-up for you.
- **Follow-ups** — late / today / next 7 days; call, WhatsApp, mark done or move with one tap; *Call all due now*.
- **Add leads** — type one in, **pick from your phone contacts** (Android), paste any text, or **share** text from
  WhatsApp / IndiaMART straight into LeadDesk (Android: Share → LeadDesk).
- **Voice notes** — tap the mic on any notes box and speak, in English or Hindi.
- **Alerts** — search finished/stopped, a search needs you on the laptop, email replies, follow-ups at the
  time you set, a morning summary, email sending paused, laptop battery low, security events. Quiet hours
  at night. Each phone picks its alerts.
- **Works offline** — opens with the last data it saw; calls and notes you log without connection are kept on
  the phone and sent once the laptop is reachable (each only once, never twice).
- **App lock** — optional 4-digit PIN.

**How it is kept safe**
- LeadDesk still listens only on the laptop itself; phones use a separate phone-only port that is never treated as
  the laptop's own browser. The Cloudflare connector dials *outwards*: no port is opened on your router and your
  home IP is never shown.
- *No-card option:* Cloudflare turns away every data request without a paired phone's key before it reaches the
  laptop; LeadDesk accepts phones only through its own phone-only port and checks the key again.
  *Email-login option:* Cloudflare asks for your login first, and LeadDesk checks Cloudflare's digital signature
  again on every request (team + application tag), so a mis-set rule can't open it up.
- Each phone has its own 256-bit key; only a fingerprint of it is stored. Sign out a lost phone in one click.
- Phones can never open backups, restore, settings, delete leads, import files or the laptop screens.
- Repeated wrong attempts block that network for 30 minutes and alert you; every phone request is in the
  **access log** on the Phone app page. Alerts are end-to-end encrypted from your laptop to your phone.
- Bonus fix for the laptop itself: other websites open in your browser can no longer send changes to LeadDesk.

---

## 4. What's inside

Built from what the leading lead-generation, CRM and cold-email tools offer (HubSpot, Zoho CRM, Pipedrive,
Apollo, Instantly, Lemlist, LeadSquared), trimmed to what a one-person B2B sales desk actually uses —
plus things those tools don't do for an Indian hing business.

**What's new in version 4** — the phone app (section 3), auto-pilot searches, push alerts, a security
gate for remote use, and protection of the laptop app against requests from other websites.
**4.1:** phone access without a domain (free workers.dev address, set up in one go), and the local AI now detects your
graphics card (e.g. GTX 1650), recommends a model that fits it and has a speed test.
**4.2:** phone access with **no card** (no Zero Trust needed), and step-by-step Ollama setup below.
**4.3.2:** the original LeadDesk icon is back (also on the laptop tab and the `LeadDesk` shortcut made by `start.bat`); on the phone a quick tap no longer selects text, press and hold to select; the **Stop** button works again and **Pick All** no longer looks already picked.
**4.3.0: new look, following Apple's design guide.** Phone: big titles, floating tab bar that shrinks while you scroll
(tap it again to jump to the top), sheets you can swipe down, side bar when the phone is turned sideways, dark mode.
Laptop: floating sidebar (icons only in narrow windows), quieter tables, Ctrl+F jumps to search, Ctrl+, opens
Settings, Enter/Esc work in every box, deleted tasks can be undone for 6 seconds, clean printing.
**4.2.9: searches stay inside the chosen state; business type from the real category.**
- A search keeps only businesses whose own address (PIN code first, then the state named in it) is in the states you
  picked. Google's nearby results across the border (Delhi, Noida, Zirakpur…) are left out and listed in the log.
  Road names like "Old Delhi Road" or "Delhi Gate" no longer count as the state. Each lead's city and state come from its
  own address, not from the city searched.
- Business type comes from the Google category, then the name; the keyword searched is used only when both say nothing.
  New types: "Grocery & kirana shops" and "Flour, rice & oil mills (atta chakki)". Atta chakkis, market squares,
  packaging / engineering / detergent / pan-masala firms no longer get high grades.
- Phone Leads: new **State** and **Business type** filters. Phone buttons wrap long labels instead of spilling out.
- Checked on every screen at 320 / 360 / 412 px phones and 1024 / 1366 px laptops, plus a slow-connection test.
- Existing leads get their state, city and business type re-checked once, then are re-graded.

**4.2.8: only hing buyers get good grades; faster searches; search sessions.**
- **Is it a hing buyer?** Every lead is first judged from its own Google category, name and description — never from the
  keyword searched (Google pads results with nearby businesses of other trades). Another trade (cement, ready-mix
  concrete, furniture, pharmacy, clinic, salon, steel…) → grade D with the reason shown. Unclear (“Pharmaceutical
  company”, no type listed) → at most C. A general “Manufacturer / Wholesaler” found by a food search → at most B until a
  call confirms. Override on any lead: **Hing buyer? Yes / No**. Filter: Leads → More filters → “Unclear — check”.
- Reviews and stars now count for at most 11 points (was 20): research shows they are a weak signal for B2B buyers.
  Grade cut-offs scaled to match: A 58+, B 40+, C 25+. Every lead is re-graded once after the update.
- **Faster Google Maps searches:** places already in your list are not opened again (they are counted as “found
  again”); places whose result card shows another trade are skipped; no more waiting ~6 s for each Maps page to go quiet.
- **Search sessions:** each search remembers the leads it found. Leads page (laptop) → “All leads till date” / a search;
  phone Leads → first chip. Duplicates across searches are merged into one lead and listed as “found again”.
- **Phone:** the running search shows on Home and at the top of Find with progress, “See its leads” and **Stop**.

**4.2.7: effort by grade (research playbook).** A leads: 6 tries — Day 1 morning, Day 1 afternoon, Day 3,
Day 5 morning, Day 7, Day 9 — then 60 days' rest (or until 1 September), then 2 more tries, then stop. B leads: 4 tries
(Day 1, 2 morning, 4, 6). C leads: 2 tries (Day 1, Day 3 morning). D leads: never called, printed or messaged.
Main calling time 3–5:30 pm, backup 10–11 am (Indian pickup is lowest 11 am–3 pm); Saturdays mornings only; no Sundays
or the lead's weekly closing day (set it on the lead). One WhatsApp intro after the 2nd missed call. "Busy" is redialled
~2 h later without using a try. The plan is fixed by the grade at the first call; enquiries (tag "enquiry") get the A
plan. Sheets show each lead's grade, its boxes, when to call and a one-line reason for calling; tick M / A for when you
called, and the result entry uses it, so the time-of-day results are real.

**4.2.6: the call plan + Today's calls.** Research on ~3.5 million leads: 93% of leads that became customers
were first reached by the 6th call attempt, and only 7% after that. So every lead that doesn't pick up follows a plan:
try 1 Day 1 morning, try 2 Day 1 afternoon, then Day 2, Day 4, Day 7, Day 14 (moving between 11 am and 4 pm, no
Sundays) → rest 60 days → one more try → stop ("leave this contact"). Talking to someone starts the count again.
Every lead shows where it is ("Try 3 of 6 · due Thu", "Resting till…", "Stopped"). New **Call sheets** page: print
**Today's calls** (follow-ups due + fresh leads, shared between callers, each row showing its try), every printed sheet
gets a number, and **Enter results** lets you tick what came back on paper — the next calls are booked automatically.
Change the plan on the same page.

**4.2.5: printable call sheets for your sales team.** Leads → **🖨 Call sheets** (or tick leads → 🖨 Call sheet) makes a
PDF to print and hand out: leads grouped by category, best first, with boxes to tick for 3 tries and the result (Interested,
Wants sample / rates, Call back, No answer / busy, Not interested, Wrong number), the next call date and notes.
Three layouts — **Standard** (A4 sideways, about 8 a page, for everyday calling), **Detailed** (5 a page with contact
person, all numbers, address, rating and the last call) and **Minimal** (about 25 a page: name, city, phone) — in
English, Hindi or both. Type caller names to share the leads out fairly, each caller on their own pages. Won, Lost,
do-not-call and leads without a phone are left out. **Select all shown** keywords on Find (laptop) and **All** (phone).

**4.2.4:** **Keep going until good leads run out** is on the laptop's Find leads page too (next to Start search).
Switching it on while a state is shown selects all its places. Results per search can be typed up to 200 on the laptop.

**4.2.3:** fixes the phone's Leads screen ("Could not load" on the phone link) and the filter chips under the
search bar. On the phone you can now type any number of results per search (5–200), tap **Pick all** on a buyer type,
and switch on **Keep going until good leads run out**: the laptop searches every place you picked, biggest first,
and stops by itself after 25 searches in a row bring no new A, B or C lead (a keyword that finds nothing good in its
first 8 places is dropped).

**4.2.2 (calmer phone app):** the phone app no longer zooms in and out, flickers or jumps: screens only redraw
when something changed, saving keeps your place, and Find is now 3 simple steps (what to look for → where → Start) with
the extra settings in one Options box. Data to the phone is compressed (Find loads about 7× less) and Find opens
instantly from the phone's saved copy. On Android, close and reopen the app once after updating.

**4.2.1 (merged with 3.1):** state-wise cities and fair Google Maps scoring —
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
It runs on your graphics card when you have one: on a **GTX 1650 (4 GB)** use `qwen2.5:3b` or `llama3.2:3b` — they
fit fully on the card. Settings → Local AI shows your card and has a **Test speed** button. No API keys, no tokens to buy.

*Setting up Ollama (Windows, about 10 minutes, free):*
1. Update the graphics driver: NVIDIA app or nvidia.com → GeForce GTX 1650 → latest Game Ready / Studio driver.
2. Download **OllamaSetup.exe** from ollama.com/download and run it (no administrator rights needed; needs
   Windows 10 22H2 or newer). Ollama then runs in the background (llama icon near the clock).
3. Open **Command Prompt** and run `ollama pull qwen2.5:3b` (about 2 GB, one time). Test it with
   `ollama run qwen2.5:3b "Write one line about hing"` — type `/bye` to leave.
4. LeadDesk → **Settings** → tick **Show advanced settings** → **Local AI**: tick **Enable local AI**, keep the
   address `http://localhost:11434` and the model `qwen2.5:3b`, **Save**, then **Test speed** — it should say
   “running fully on your graphics card”.
5. Use it: put `{{ ai_line }}` in an email template for a personal first line from each lead's website, and use
   **✨ Rewrite with local AI** when writing an email. If AI is off or Ollama is closed, emails simply go out without it.

**Dashboard**: leads by grade/segment/source/city, pipeline value and won kg/month, 14-day activity chart,
call outcomes, hottest leads to work next.

**Backup / restore** of everything in one click.

---

## 5. A simple weekly rhythm

| When | What |
|---|---|
| Monday morning | *Find leads*: 1–2 segments × 3–5 cities. Let it run while you work. |
| Daily, 11 am–1 pm & 3–5 pm | *Call mode* on grade A/B + due follow-ups. Aim for 25–40 dials. |
| After each “interested” | WhatsApp the rate list (template) and log the sample request. |
| Daily (automatic) | Email sequence works through A/B leads with email; check *Replies*. |
| Friday | *Pipeline* review: move deals, set values; download a *Backup*. |

---

## 6. Selling abroad — read this first

- **Target importers and distributors first.** Shops, restaurants and temples abroad almost never import a few
  kilos from India; they buy from a local importer. One importer can supply hundreds of shops, so the export
  keywords put *Importers & food distributors* at the top. When you call a shop, ask who supplies their hing —
  that name is your real lead.
- **Paperwork for exporting spices.** Indian spice exporters need an IEC (Import Export Code) and Spices Board
  registration (CRES) in addition to FSSAI, and each destination has its own food-import rules (for example,
  US FDA food facility registration). Check these before quoting prices abroad.
- **Calling abroad:** the call script reminds you to call 10:00–16:00 *their* time. WhatsApp is usually the
  cheapest first touch for overseas leads.

## 7. Good to know (please read)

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

## 8. Troubleshooting

| Problem | Fix |
|---|---|
| `start.bat` says Python not found | Reinstall Python and tick “Add python.exe to PATH”. |
| “Could not start a browser” | Settings → Lead finding → Browser: choose Edge or Chrome; or run `python -m playwright install chromium`. |
| A search finds 0 results | Open the log (Find leads → click the job). If the site showed a check, solve it in the window and re-run. Try the 📥 bookmark on that site. |
| Email test fails (Gmail) | Use an App password, not your normal password; SMTP smtp.gmail.com port 587. |
| Port 5577 busy | Set environment variable `LEADDESK_PORT=5600` before starting. |
| Phone: “Laptop not reachable” | The laptop is off, asleep or LeadDesk is closed. Settings → Phone app → keep awake *always* + start with Windows. |
| Phone: “Sign in again” | Email-login option: your Cloudflare login (1 month) ended — tap *Sign in* and enter the code Cloudflare emails you. No-card option: the phone was signed out on the laptop — pair it again. |
| Phone setup: “Zero Trust is not switched on” | You picked the email-login option. Choose **No card needed** instead, or open Zero Trust once in Cloudflare. |
| Phone setup: “missing a permission” | Edit the setup key in Cloudflare and add the permission LeadDesk names, then press Connect again (safe to repeat). |
| Phone app page: “Connector is not running” | Press *Restart connector*. If it keeps stopping, allow `cloudflared.exe` in your antivirus/firewall. |
| Local AI test: “running on the processor” | Install the latest NVIDIA driver, restart Ollama, and use a 3B model (a 7B model does not fit in 4 GB). |
| Phone: no alerts | Phone app → More → Notifications on; iPhone needs the Home Screen app (iOS 16.4+). Try *Send a test alert*. |
| Phone lost | Laptop → Settings → Phone app → *Sign out* next to that phone. |

---

## 9. Folder layout

```
LeadDesk/
  app.py              web server + API (Flask)
  mobile_api.py       the phone app's server side (/m and /api/m)
  core/remote.py      the security gate for phones · push.py alerts · notifier.py alerts & auto-pilot · qr.py · power.py
  core/cloudflare.py  one-go phone access without a domain (tunnel + workers.dev + login rule, runs the connector)
  core/gpu.py         graphics card detection and the local-AI speed test
  core/               database, scoring, de-duplication, email engine, background jobs, keyword & city library
                      (world.py = countries, global cities, export keywords and templates)
  scrapers/           Google Maps / IndiaMART / TradeIndia / JustDial / web search, website enrichment,
                      crosscheck.py (verify Google leads on IndiaMART / JustDial)
  static/             the app you see in the browser (HTML/CSS/JS, works offline); static/m = the phone app
  tests/              offline tests: page parsers, follow-up logic, phone security gate, push encryption, alerts
  data/               your database, browser profile and backups (created on first run)
```
