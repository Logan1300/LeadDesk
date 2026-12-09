"""Is this business a possible hing buyer?  Decided from what the business IS (its Google category, name and
description) — never from the keyword we searched, because Google Maps pads results with nearby businesses of
other kinds ("instant mix manufacturer" in Rohtak also returns ready-mix CONCRETE suppliers).

Verdicts
    buyer   food / spice / grocery / catering / hotel business, or a herbal-ayurvedic maker  -> graded normally
    likely  a general trade listing ("Manufacturer", "Wholesaler", "Exporter"...) found by a food search,
            nothing in it says food yet                                                     -> at most grade B
    check   nothing says food, or a food-adjacent business that rarely uses hing             -> at most grade C
    not     clearly another trade (cement, furniture, pharmacy, clinic, salon, steel...)      -> grade D

You can override any lead: "Hing buyer? Yes / No" on the lead.  Rules are applied in this order:
your override -> category says another trade -> name says another trade -> food words -> general trade -> unclear.
"""
import re

# ---------------------------------------------------------------- words that say "food business"
FOOD = (r"\b(hing|hingwal[ae]|heeng|asafoet\w*|masala\w*|masale|spices?|mirch|namkeen|bhujia|farsan|snacks?|khakh?ra|papad|pickles?|"
        r"achaa?r|chutney|food\w*|grocer\w*|grocery|kirana|provision|fmcg|dry ?fruits?|caterer\w*|catering|"
        r"banquet\w*|tiffin|canteen|mess|restaurant\w*|dhaba|bhojan\w*|thali|rasoi|sweets?|mithai|halwai|"
        r"mishth?an|misthan|dal|pulses|besan|atta|chakki|flour|rice|oil mills?|condiments?|seasonings?|herbal\w*|herbs?|"
        r"ayurved\w*|churna|chooran|hajm\w*|pansari|gandhi (store|stores|pansari|kirana)|supermarket|hypermarket|"
        r"department(al)? stores?|general stores?|cash (and|&) carry|hotels?|resorts?|dhaba|panipuri|chaat|bhojnalaya|langar|"
        r"temple|mandir|gurudwara|gurdwara|ashram|iskcon|kitchen)\b")
# food words that are too common in other trades to prove anything when they are the only food word
WEAK_FOOD = {"kitchen", "hotel", "hotels", "rice", "flour", "oil mill", "oil mills", "herb", "herbs", "gandhi",
             "provision", "temple", "mandir", "atta", "dal", "pulses", "besan", "chakki"}

# ---------------------------------------------------------------- another trade (never buys hing)
OTHER_TRADE = re.compile(
    r"\b(cement|concrete|rmc|ready ?mix(?! (food|masala))|bricks?|tiles?|marble|granite|stone crusher|plywood|lumber|"
    r"timber|wood ?(supplier|worker)|woodworker|carpenter|hardware|sanitary|bathroom|plumb\w*|building materials?|"
    r"construction|builders?|infra\w*|real estate|realty|propert(y|ies)|housing|apartment|interior\w*|furniture|"
    r"modular|countertops?|kitchen (furniture|remodel\w*|cabinets?|appliances?|equipment|supply|accessories|chimney)|"
    r"remodel\w*|appliances?|electronics?|electricals?|electrical|electric(ians?)?|hvac|air condition\w*|paints?|"
    r"steel|iron|metals?|alumin(i)?um|fabricat\w*|machining|plating|machinery|machines?|equipment|tools?|"
    r"chemicals?|fertili[sz]ers?|pesticides?|agricultural seeds?|seeds? (store|shop|supplier|company|farm)|animal feed|feed manufacturer|cattle feed|poultry|veterinary|"
    r"pharmacy|pharmacies|chemists?|drug ?stores?|drugstore|medical (store|supply|supplies|clinic|center|centre|"
    r"group|services|equipment|hall)|medicos?|hospitals?|clinics?|doctors?|physicians?|dentists?|dental|"
    r"physiotherap\w*|chiropract\w*|sexolog\w*|cancer|nursing|diagnostic\w*|patholog\w*|surgical|optical\w*|"
    r"nutritionists?|dietitians?|health (consultant|counselor|counsellor)|wellness cent(er|re)|vitamins?|"
    r"supplements?|sports nutrition|practitioners?|cosmetics?|beauty|salon|parlou?r|spa|gym|fitness|"
    r"cloth(es|ing)|garments?|textiles?|fabrics?|boutique|tailors?|carpets?|bedding|jute|sewing|footwear|shoes|"
    r"jewel\w*|gifts?|crafts?|florists?|toys?|stationery|print(ing)? ?(shop|press)?|printers?|advertising|"
    r"packaging|packers|containers?|disposables?|plastics?|polymers?|"
    r"consultants?|consultancy|employment|placement|recruit\w*|manpower|"
    r"schools?|colleges?|universit(y|ies)|institutes?|academy|coaching|classes|culinary|educational|"
    r"government|museum|night ?club|club|band|orchestra|photograph\w*|tour|travels?|transport\w*|logistics|"
    r"courier|cargo|movers|storage|cold storage|cleaning|laundry|security services|"
    r"event (management|planners?)|party planners?|wedding (planners?|photograph\w*|chapel)|tent ?house|"
    r"mobile (phones?|shop)|computers?|software|it services|automobiles?|auto ?parts|motors?|tyres?|garage|"
    r"petrol|fuel|gas agency|solar|batter(y|ies)|oil refinery|sugar (factory|mill)|tobacco|paan|"
    r"pizza|burger|hamburger|ice ?cream|cakes?|cookies?|brew\w*|pub|gastropub|bar & grill|liquor|wine|beer|"
    r"italian|chinese|korean|lebanese|japanese|thai|mexican|continental|pan-asian|cafe|café|coffee|"
    r"animal cafe|chicken|mutton|meat|fish|seafood|eggs?|dairy|milk)\b", re.I)

# Of the words above, these do NOT rule a lead out when its name has a strong food word
# (a "Steel & Spices Traders" is rare; "Sharma Sweets & Dairy" or "Royal Cafe & Restaurant" is common)
SOFT_OTHER = {"cafe", "café", "coffee", "dairy", "milk", "cakes", "cake", "cookies", "ice cream", "icecream",
              "chinese", "continental", "italian", "pizza", "burger", "chicken", "mutton", "meat", "fish", "eggs",
              "egg", "bar & grill", "pub", "tour", "travels", "storage", "cold storage", "warehouse", "warehousing",
              "packaging", "packers", "classes", "institutes", "institute", "academy", "club", "band", "equipment",
              "machines", "machinery", "seeds", "tools", "gifts", "gift", "containers", "disposables", "plastics",
              "consultants", "consultant", "event management", "tent house", "tenthouse", "supplements",
              "vitamins", "wellness centre", "wellness center", "nutritionists", "dietitians", "beauty",
              "cosmetics", "spa", "medical hall", "clinics", "clinic", "transport", "logistics"}

# general trade listings: say nothing about WHAT they trade
GENERAL_TRADE = re.compile(r"^(manufacturer|wholesaler|supplier|suppliers|exporter|importer|import export company|"
                           r"trading company|traders?|distributor|distribution service|company|"
                           r"wholesale market|agent|dealer|stockist|commission agent|agricultural product wholesaler|"
                           r"warehouse)$", re.I)

# category words that rule a lead out even next to a food word ("Food machinery supplier", "Ayurvedic clinic",
# "Kitchen furniture store", "Hotel management institute", "Restaurant supply store")
# places rather than businesses (a market square, an industrial area): out, unless the name says food
PLACE_CAT = re.compile(r"^(market|bazar|bazaar|business park|industrial (area|estate)|shopping (mall|centre|center)|"
                       r"produce market|farmers'? market|wholesale market|vegetable wholesale market|mall)$", re.I)
CAT_HARD = re.compile(r"\b(equipment|machinery|machines?|furniture|remodel\w*|institute|school|college|training|"
                      r"office supply|"
                      r"consultants?|supply store|rental|appliances?|packaging|containers?|clinic|practitioner|"
                      r"doctor|hospital|pharmacy|drug ?store|cosmetics?|beauty)\b", re.I)
# foreign-cuisine places: no hing in the menu
FOREIGN = re.compile(r"\b(pizza|hamburger|burger|italian|korean|lebanese|japanese|sushi|thai|mexican|steak|"
                     r"brewpub|pub|bar & grill|cured ham|ham bar|wine bar)\b", re.I)
# a category with one of these is a real food trade whatever else it says
STRONG_CAT = re.compile(r"restaurant|caterer|catering|sweet|grocer|spice|masala|food (manufacturer|products?|"
                        r"processing|producer|store|broker|service|seasoning)|food & beverage|fmcg|wholesale food|"
                        r"tiffin|banquet|dhaba|dry fruit|snack|condiment|cash and carry|supermarket|"
                        r"department store|general store|kirana|frozen food|panipuri|thali|bhojan", re.I)

# food-adjacent places that rarely buy hing in bulk: keep them, but at most grade C
LOW_USE = re.compile(r"\b(bakery|bakeries|confectioner\w*|chocolate|tea|chai|juice|beverages?|fruits?|vegetables?|"
                     r"produce|organic|health food|honey|farm|farmers|soup kitchen|food bank|guest ?house|"
                     r"homestay|lodge|self-catering|wedding venue|event venue|wedding service|community cent\w*|"
                     r"religious|shopping mall|accommodation|chinese|cafe|café|coffee|pizza|meal delivery)\b", re.I)

_FOOD = re.compile(FOOD, re.I)
AYUR = re.compile(r"\b(ayurved\w*|herbal\w*|herbs?|churna|chooran|hajm\w*|digest\w*|aushadh\w*|vaidya|pansari|"
                  r"unani|hing|asafoet\w*)\b", re.I)


# words in a NAME that rule a business out even when the name also has a food word
# ("Sunpack Solutions", "Fill Pack Industries", "Grain Milling Technology", "Noor Pan Masala", "XYZ Engineers")
NAME_HARD = re.compile(r"(packaging|packers|pack ?tech|engineer\w*|engineering|detergent|\bsoaps?\b|machin\w*|"
                       r"equipment|plastics?|polymers?|chemicals?|pan masala|gutkha|zarda|tobacco)", re.I)
# ...these only when nothing in the name or category says food ("Sodexo Food Solutions", "Agro Tech Foods",
# "Gold Coin Masala Pack", "Gupta Paan & Namkeen" are food businesses)
NAME_SOFT_OUT = re.compile(r"(pack\b|technolog\w*|\btech\b|ecotech|\bpaan\b|material solutions|\bsolutions\b)", re.I)


MILL_WORDS = {"atta", "chakki", "flour", "rice", "oil mill", "oil mills", "dal", "besan", "pulses"}


def name_strong_early(name):
    return bool(_strong(_food_words(name)))


def _food_words(text):
    return [m.group(0).lower() for m in _FOOD.finditer(text or "")]


def _strong(words):
    return [w for w in words if w not in WEAK_FOOD]


def _other(text, soft_ok=False):
    """The first other-trade word in text (or None). soft_ok: ignore the 'soft' ones."""
    for m in OTHER_TRADE.finditer(text or ""):
        w = m.group(0).lower()
        if soft_ok and w in SOFT_OTHER:
            continue
        return m.group(0)
    return None


def judge(name="", category="", description="", keyword="", override=None):
    """Returns (verdict, reason). verdict: buyer | likely | check | not."""
    name, category, description = name or "", (category or "").strip(), description or ""
    if override in (1, "1", True):
        return "buyer", "You marked this as a hing buyer"
    if override in (0, "0", False):
        return "not", "You marked this as not a hing buyer"
    nf, cf = _food_words(name), _food_words(category)
    hn = NAME_HARD.search(name)
    if not hn and not name_strong_early(name):
        hn = re.search(r"\bpaan\b|\bpan shop", name, re.I)        # a paan shop, whatever Google calls it
        if not hn and not STRONG_CAT.search(category):
            hn = NAME_SOFT_OUT.search(name)
    if hn:
        return "not", f"The name says “{hn.group(0).strip()}” — not a buyer of hing"
    name_strong = _strong(nf)
    cat_label = f"Google lists it as “{category}”"

    # 1. the category names another trade (a pharmacy, a cement supplier, a furniture store...) or a place
    if PLACE_CAT.match(category):
        return ("check", f"{cat_label}, though the name says “{name_strong[0]}”") if name_strong else \
            ("not", f"{cat_label} — a market place, not a business")
    h = CAT_HARD.search(category)
    if h and not (re.search(r"ayurved|herbal|unani", category, re.I) and h.group(0).lower() in ("pharmacy", "drug store")):
        return "not", f"{cat_label} — not a buyer of hing"
    f = FOREIGN.search(category)
    if f:
        return ("check", f"{cat_label}, though the name says “{name_strong[0]}”") if name_strong else \
            ("not", f"{cat_label} — foreign food, no hing on the menu")
    o = _other(category)
    if o and not cf:
        if name_strong and o.lower() in SOFT_OTHER:
            return "check", f"{cat_label}, though the name says “{name_strong[0]}”"
        if LOW_USE.search(category):
            return "check", f"{cat_label} — uses little hing"
        if name_strong:
            return "check", f"{cat_label}, though the name says “{name_strong[0]}”"
        return "not", f"{cat_label} — not a food business"
    # 2. the name names another trade and nothing says food
    o = _other(name, soft_ok=bool(name_strong))
    if o and not _strong(cf) and not name_strong:
        return "not", f"The name says “{o}” — not a food business"
    # 3. pharma: only herbal / ayurvedic makers (digestives, churna, hing goli) are buyers
    if re.search(r"pharma", category, re.I):
        if AYUR.search(f"{name} {description}"):
            return "buyer", "Ayurvedic / herbal maker (digestives, churna)"
        return "check", f"{cat_label} — buys hing only if it makes ayurvedic digestives"
    # 4. food-adjacent places that rarely use hing in bulk (bakery, tea, fruit, rice mill, herbal store...)
    if category and (LOW_USE.search(category) or re.search(r"\b(rice|flour|mill|chakki|grain|medicine store)\b", category, re.I)) \
            and not STRONG_CAT.search(category):
        if name_strong and not LOW_USE.search(name):
            return "buyer", f"The name says “{name_strong[0]}”"
        return "check", f"{cat_label} — uses little hing"
    # 5. food words in the category or name
    if _strong(cf):
        return "buyer", f"{cat_label}"
    if cf and not nf:          # only weak words ("Hotel", "Rice mill", "Hindu temple")
        return "buyer", f"{cat_label}"
    if name_strong:
        return "buyer", f"The name says “{name_strong[0]}”"
    mill = [w for w in nf if w in MILL_WORDS]
    if mill:
        return "check", f"The name says “{mill[0]}” — a flour / grain mill uses little hing"
    if nf:   # only words like "hotel", "kitchen", "herbs" in the name: probably food, not proven
        if keyword and _strong(_food_words(keyword)):
            return "likely", f"The name says “{nf[0]}” and it turned up for “{keyword}”"
        return "check", f"The name says “{nf[0]}” — not clearly a food business"
    # 6. description / website words (IndiaMART and JustDial listings often have no category)
    df = _strong(_food_words(description))
    if df and not _other(description[:300]):
        return "buyer", f"Its listing mentions “{df[0]}”"
    # 7. a general trade listing found by a food search
    if category and GENERAL_TRADE.match(category):
        if keyword and _strong(_food_words(keyword)):
            return "likely", f"{cat_label} and turned up for “{keyword}” — nothing yet says it trades food"
        return "check", f"{cat_label} — nothing says it trades food"
    if not category:
        if keyword and _strong(_food_words(keyword)) and re.search(r"\b(traders?|trading|enterprises?|industries|"
                                                                   r"udyog|agenc(y|ies)|company|co\.?|corporation|"
                                                                   r"brothers|& sons|exports?|imports?|impex)\b", name, re.I):
            return "likely", f"Turned up for “{keyword}”; the name is a trading firm’s — nothing yet says food"
        return "check", "No business type listed and nothing in the name says food"
    return "check", f"{cat_label} — not clearly a food business"


def card_category(card_text, name=""):
    """The category from a Google Maps result card ("Name | 4.3 | (120) | Spices Wholesaler | · | address"):
    the first piece after the name / rating / review count. "" when that piece is not clearly a category."""
    for p in (card_text or "").split("|"):
        p = p.strip(" \u00b7\u22c5\u2022")
        if not p or p == name:
            continue
        if re.fullmatch(r"[0-5](\.\d)?|\(?[\d,.]+[kK]?\)?|no reviews|sponsored|ad|\W+", p, re.I):
            continue
        if re.fullmatch(r"\d-star hotel|(wholesale |produce |farmers'? |vegetable wholesale )?market|shopping mall", p, re.I):
            return p
        # an address or opening time in the category slot means the card shows no category
        if len(p) > 50 or not re.search(r"[A-Za-z]", p) or re.search(r"\d", p) or re.search(
                r"\b(road|rd|marg|nagar|sector|street|colony|bazar|chowk|gali|near|opp|behind|open|opens|closes|"
                r"closed|hospital|college|highway|bypass|market|mandi|complex|plaza|mall)\b", p, re.I):
            return ""
        return p
    return ""
