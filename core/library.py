"""Built-in knowledge for a hing (asafoetida) B2B business:
segments, search keywords, cities, classification rules, email hooks, call scripts and default templates.
Everything here is only a starting point — it is copied into the database on first run and editable in the app."""

# --------------------------------------------------------------------------------------
# SEGMENTS: who buys hing in bulk. weight = how much this segment adds to the Fit score (0-30)
# --------------------------------------------------------------------------------------
SEGMENTS = {
    "hing_trade":        {"label": "Hing processors / traders",          "weight": 30},
    "spice_manufacturer": {"label": "Spice & masala manufacturers",       "weight": 30},
    "namkeen_snacks":    {"label": "Namkeen & snacks manufacturers",     "weight": 28},
    "spice_wholesaler":  {"label": "Spice / kirana wholesalers & distributors", "weight": 27},
    "pickle_papad":      {"label": "Pickle, papad & chutney makers",     "weight": 25},
    "food_processing":   {"label": "Ready-to-eat & food processing",     "weight": 24},
    "food_importer":     {"label": "Importers & food distributors",      "weight": 30},
    "exporter_importer": {"label": "Food exporters (India)",             "weight": 22},
    "hotel_chain":       {"label": "Hotels & resorts",                   "weight": 22},
    "caterer":           {"label": "Caterers & banquets",                "weight": 20},
    "institutional":     {"label": "Institutional kitchens",             "weight": 20},
    "ayurveda_pharma":   {"label": "Ayurvedic & pharma (digestives)",    "weight": 20},
    "ethnic_grocery":    {"label": "Indian / Asian grocery stores",      "weight": 20},
    "retail_chain":      {"label": "Supermarkets / private label",       "weight": 18},
    "temple_kitchen":    {"label": "Temples & community kitchens",       "weight": 16},
    "restaurant":        {"label": "Restaurants & cloud kitchens",       "weight": 14},
    "sweets":            {"label": "Sweet shops & halwai",               "weight": 12},
    "grocery_retail":    {"label": "Grocery & kirana shops",             "weight": 14},
    "grain_mill":        {"label": "Flour, rice & oil mills (atta chakki)", "weight": 6},
    "other":             {"label": "Other / unclassified",               "weight": 5},
}

# --------------------------------------------------------------------------------------
# SEARCH KEYWORDS — (keyword, segment, priority 1=highest)
# --------------------------------------------------------------------------------------
KEYWORDS = [
    # Hing trade — buyers of imported raw hing, repackers, distributors
    ("hing manufacturer", "hing_trade", 1), ("asafoetida manufacturer", "hing_trade", 1),
    ("hing wholesaler", "hing_trade", 1), ("asafoetida wholesaler", "hing_trade", 1),
    ("hing supplier", "hing_trade", 1), ("hing trader", "hing_trade", 1),
    ("compounded asafoetida", "hing_trade", 1), ("hing distributor", "hing_trade", 1),
    ("bandhani hing", "hing_trade", 2), ("hing powder wholesale", "hing_trade", 1),
    ("heeng dealer", "hing_trade", 2), ("asafoetida importer", "hing_trade", 2),

    # Spice / masala manufacturers — hing goes into sambar, rasam, chaat, pav bhaji, dal & pickle masalas
    ("spices manufacturer", "spice_manufacturer", 1), ("masala manufacturer", "spice_manufacturer", 1),
    ("masala company", "spice_manufacturer", 1), ("spice grinding mill", "spice_manufacturer", 1),
    ("masala udyog", "spice_manufacturer", 1), ("spice processing unit", "spice_manufacturer", 1),
    ("sambar masala manufacturer", "spice_manufacturer", 1), ("rasam powder manufacturer", "spice_manufacturer", 1),
    ("chaat masala manufacturer", "spice_manufacturer", 1), ("pav bhaji masala manufacturer", "spice_manufacturer", 2),
    ("garam masala manufacturer", "spice_manufacturer", 2), ("spice blends manufacturer", "spice_manufacturer", 2),
    ("private label spices", "spice_manufacturer", 2), ("masala packing unit", "spice_manufacturer", 2),
    ("chhole masala manufacturer", "spice_manufacturer", 2), ("dal tadka masala manufacturer", "spice_manufacturer", 2),

    # Namkeen & snacks — hing in sev, bhujia, papdi, mathri, khakhra, kachori
    ("namkeen manufacturer", "namkeen_snacks", 1), ("bhujia manufacturer", "namkeen_snacks", 1),
    ("snacks manufacturer", "namkeen_snacks", 1), ("farsan manufacturer", "namkeen_snacks", 1),
    ("khakhra manufacturer", "namkeen_snacks", 1), ("sev manufacturer", "namkeen_snacks", 1),
    ("mathri manufacturer", "namkeen_snacks", 2), ("dal moth manufacturer", "namkeen_snacks", 2),
    ("namkeen factory", "namkeen_snacks", 1), ("fryums manufacturer", "namkeen_snacks", 2),
    ("kachori manufacturer", "namkeen_snacks", 2), ("frozen samosa manufacturer", "namkeen_snacks", 3),
    ("papdi gathiya manufacturer", "namkeen_snacks", 2),

    # Pickles, papad, vadi, chutney
    ("pickle manufacturer", "pickle_papad", 1), ("achar manufacturer", "pickle_papad", 1),
    ("papad manufacturer", "pickle_papad", 1), ("chutney manufacturer", "pickle_papad", 2),
    ("mangodi manufacturer", "pickle_papad", 2), ("vadi manufacturer", "pickle_papad", 2),
    ("pickle factory", "pickle_papad", 1),

    # Food processing / RTE
    ("ready to eat food manufacturer", "food_processing", 1), ("instant mix manufacturer", "food_processing", 1),
    ("idli dosa batter manufacturer", "food_processing", 2), ("dhokla mix manufacturer", "food_processing", 2),
    ("soup premix manufacturer", "food_processing", 2), ("gravy premix manufacturer", "food_processing", 1),
    ("seasoning manufacturer", "food_processing", 1), ("frozen food manufacturer", "food_processing", 2),
    ("curry paste manufacturer", "food_processing", 2), ("sambar premix manufacturer", "food_processing", 1),
    ("food processing company", "food_processing", 2), ("ready to cook food manufacturer", "food_processing", 2),

    # Wholesalers / distributors
    ("spices wholesaler", "spice_wholesaler", 1), ("masala wholesaler", "spice_wholesaler", 1),
    ("kirana wholesaler", "spice_wholesaler", 1), ("dry fruits and spices wholesaler", "spice_wholesaler", 1),
    ("grocery wholesaler", "spice_wholesaler", 2), ("fmcg distributor", "spice_wholesaler", 2),
    ("spices dealer", "spice_wholesaler", 1), ("spices trader", "spice_wholesaler", 1),
    ("food ingredients supplier", "spice_wholesaler", 2), ("horeca supplier", "spice_wholesaler", 1),
    ("hotel grocery supplier", "spice_wholesaler", 1), ("restaurant supplies wholesaler", "spice_wholesaler", 2),

    # Exporters / importers
    ("spices exporter", "exporter_importer", 1), ("indian food products exporter", "exporter_importer", 2),
    ("spices importer", "food_importer", 2), ("merchant exporter spices", "exporter_importer", 2),

    # Hotels
    ("5 star hotel", "hotel_chain", 1), ("hotel chain", "hotel_chain", 1), ("luxury hotel", "hotel_chain", 2),
    ("resort", "hotel_chain", 2), ("banquet hotel", "hotel_chain", 2),

    # Caterers
    ("caterers", "caterer", 1), ("jain caterers", "caterer", 1), ("wedding caterers", "caterer", 1),
    ("pure veg caterers", "caterer", 1), ("industrial caterers", "caterer", 1), ("corporate catering", "caterer", 1),
    ("marwari caterers", "caterer", 2), ("south indian caterers", "caterer", 2), ("gujarati caterers", "caterer", 2),

    # Institutional kitchens
    ("industrial canteen contractor", "institutional", 1), ("corporate canteen", "institutional", 2),
    ("food service management company", "institutional", 1), ("central kitchen", "institutional", 1),
    ("hostel mess contractor", "institutional", 2), ("railway catering contractor", "institutional", 2),
    ("airline catering", "institutional", 2), ("mid day meal kitchen", "institutional", 3),
    ("hospital catering", "institutional", 2), ("temple kitchen prasadam", "institutional", 3),

    # Ayurveda / pharma — hingvashtak churna, hing goli, digestive tablets
    ("ayurvedic medicine manufacturer", "ayurveda_pharma", 1), ("churna manufacturer", "ayurveda_pharma", 1),
    ("hing goli manufacturer", "ayurveda_pharma", 1), ("digestive tablets manufacturer", "ayurveda_pharma", 1),
    ("herbal products manufacturer", "ayurveda_pharma", 2), ("ayurvedic third party manufacturing", "ayurveda_pharma", 2),
    ("chooran manufacturer", "ayurveda_pharma", 1), ("hajmola type candy manufacturer", "ayurveda_pharma", 3),

    # Retail / private label
    ("supermarket chain", "retail_chain", 2), ("hypermarket", "retail_chain", 3),
    ("departmental store", "retail_chain", 3), ("private label fmcg manufacturer", "retail_chain", 2),

    # Restaurants — hing-heavy cuisines first
    ("south indian restaurant", "restaurant", 1), ("udupi restaurant", "restaurant", 1),
    ("gujarati thali restaurant", "restaurant", 1), ("rajasthani thali restaurant", "restaurant", 1),
    ("jain restaurant", "restaurant", 1), ("pure veg restaurant chain", "restaurant", 1),
    ("marwari bhojanalaya", "restaurant", 2), ("chaat restaurant", "restaurant", 3),
    ("cloud kitchen", "restaurant", 3), ("restaurant chain", "restaurant", 2),

    # Sweets
    ("sweet shop", "sweets", 3), ("sweets manufacturer", "sweets", 2), ("halwai", "sweets", 3),
]

# --------------------------------------------------------------------------------------
# CITIES — (city, state, tier 1=priority). Spice / namkeen hubs are marked tier 1.
# --------------------------------------------------------------------------------------
CITIES = [
    ("Delhi", "Delhi", 1), ("Mumbai", "Maharashtra", 1), ("Ahmedabad", "Gujarat", 1),
    ("Bengaluru", "Karnataka", 1), ("Chennai", "Tamil Nadu", 1), ("Hyderabad", "Telangana", 1),
    ("Kolkata", "West Bengal", 1), ("Pune", "Maharashtra", 1), ("Jaipur", "Rajasthan", 1),
    ("Surat", "Gujarat", 1), ("Indore", "Madhya Pradesh", 1), ("Rajkot", "Gujarat", 1),
    ("Hathras", "Uttar Pradesh", 1), ("Bikaner", "Rajasthan", 1), ("Ratlam", "Madhya Pradesh", 1),
    ("Unjha", "Gujarat", 1), ("Kochi", "Kerala", 1), ("Nagpur", "Maharashtra", 1),
    ("Kanpur", "Uttar Pradesh", 1), ("Vadodara", "Gujarat", 1), ("Coimbatore", "Tamil Nadu", 1),
    ("Madurai", "Tamil Nadu", 2), ("Mysuru", "Karnataka", 2), ("Mangaluru", "Karnataka", 2),
    ("Udupi", "Karnataka", 2), ("Lucknow", "Uttar Pradesh", 2), ("Agra", "Uttar Pradesh", 2),
    ("Ghaziabad", "Uttar Pradesh", 2), ("Noida", "Uttar Pradesh", 2), ("Gurugram", "Haryana", 2),
    ("Faridabad", "Haryana", 2), ("Jodhpur", "Rajasthan", 2), ("Udaipur", "Rajasthan", 2),
    ("Kota", "Rajasthan", 2), ("Ajmer", "Rajasthan", 3), ("Jamnagar", "Gujarat", 2),
    ("Bhavnagar", "Gujarat", 2), ("Nashik", "Maharashtra", 2), ("Aurangabad", "Maharashtra", 2),
    ("Kolhapur", "Maharashtra", 2), ("Bhopal", "Madhya Pradesh", 2), ("Gwalior", "Madhya Pradesh", 2),
    ("Jabalpur", "Madhya Pradesh", 3), ("Ludhiana", "Punjab", 2), ("Amritsar", "Punjab", 2),
    ("Chandigarh", "Chandigarh", 2), ("Varanasi", "Uttar Pradesh", 2), ("Patna", "Bihar", 2),
    ("Raipur", "Chhattisgarh", 3), ("Visakhapatnam", "Andhra Pradesh", 2), ("Vijayawada", "Andhra Pradesh", 2),
    ("Guntur", "Andhra Pradesh", 2), ("Erode", "Tamil Nadu", 2), ("Salem", "Tamil Nadu", 3),
    ("Tiruchirappalli", "Tamil Nadu", 3), ("Thiruvananthapuram", "Kerala", 3), ("Kozhikode", "Kerala", 3),
    ("Bhubaneswar", "Odisha", 3), ("Guwahati", "Assam", 3), ("Dehradun", "Uttarakhand", 3),
    ("Meerut", "Uttar Pradesh", 3), ("Aligarh", "Uttar Pradesh", 2), ("Mathura", "Uttar Pradesh", 2),
    ("Haridwar", "Uttarakhand", 3), ("Jalandhar", "Punjab", 3), ("Siliguri", "West Bengal", 3),
    ("Hubballi", "Karnataka", 3), ("Belagavi", "Karnataka", 3), ("Solapur", "Maharashtra", 3),
    ("Navi Mumbai", "Maharashtra", 2), ("Thane", "Maharashtra", 2), ("Secunderabad", "Telangana", 3),
]

CITY_ALIASES = {
    "new delhi": "Delhi", "bangalore": "Bengaluru", "bombay": "Mumbai", "madras": "Chennai",
    "calcutta": "Kolkata", "gurgaon": "Gurugram", "mysore": "Mysuru", "mangalore": "Mangaluru",
    "baroda": "Vadodara", "cochin": "Kochi", "ernakulam": "Kochi", "trivandrum": "Thiruvananthapuram",
    "vizag": "Visakhapatnam", "calicut": "Kozhikode", "trichy": "Tiruchirappalli", "hubli": "Hubballi",
    "belgaum": "Belagavi", "greater noida": "Noida", "pondicherry": "Puducherry",
}

INDIAN_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa", "Gujarat", "Haryana",
    "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur",
    "Meghalaya", "Mizoram", "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana",
    "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal", "Delhi", "Jammu and Kashmir", "Ladakh",
    "Chandigarh", "Puducherry", "Andaman and Nicobar Islands", "Lakshadweep",
    "Dadra and Nagar Haveli and Daman and Diu",
]

GST_STATE_CODES = {
    "01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh",
    "05": "Uttarakhand", "06": "Haryana", "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh",
    "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur",
    "15": "Mizoram", "16": "Tripura", "17": "Meghalaya", "18": "Assam", "19": "West Bengal",
    "20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat",
    "26": "Dadra and Nagar Haveli and Daman and Diu", "27": "Maharashtra", "29": "Karnataka", "30": "Goa",
    "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry",
    "35": "Andaman and Nicobar Islands", "36": "Telangana", "37": "Andhra Pradesh", "38": "Ladakh",
}

# --------------------------------------------------------------------------------------
# CLASSIFICATION — first matching rule wins. Checked against name + category + description + keyword.
# --------------------------------------------------------------------------------------
SEGMENT_RULES = [
    ("hing_trade", r"\b(hing|heeng|hingu|asafoetida|asafetida|asafoetid)\b"),
    ("ayurveda_pharma", r"ayurved|churna|chooran|pharma|herbal|nutraceutical|digestive|hajm|wellness|aushadh"),
    ("namkeen_snacks", r"namkeen|bhujia|farsan|snack|khakhra|khakra|\bsev\b|mathri|chips|wafers|fryums|dal ?moth|mixture|gathiya|kachori|chakli|murukku"),
    ("pickle_papad", r"pickle|achar|achaar|papad|chutney|mangodi|\bvadi\b|wadi"),
    ("spice_manufacturer", r"masala|spice|mirch|\bmasale\b|grinding|chakki|condiment"),
    ("food_processing", r"ready to (eat|cook)|instant mix|premix|pre-mix|batter|seasoning|frozen food|food process|food product|foods? (pvt|private|ltd|limited|industr)|gravy|curry paste|soup"),
    ("temple_kitchen", r"temple|mandir|iskcon|hare krishna|govinda|gurudwara|gurdwara|swaminarayan|\bbaps\b|derasar|jain sangh|bhojanshala|langar|akshaya patra"),
    ("food_importer", r"import|foodstuff|food distribut|ethnic food|indian food (distribut|wholesal)|cash ?(&|and) ?carry|grocery wholesal|wholesale (indian|asian) grocer|asian food wholesal|food service distribut"),
    ("exporter_importer", r"export|overseas|international trad"),
    ("ethnic_grocery", r"(indian|asian|south asian|desi|indo.?pak|sri lankan|nepali|tamil|gujarati|punjabi) (grocery|grocer|grocers|store|supermarket|bazaar|mart|food store|foods store)|spice (shop|store|bazaar)"),
    ("spice_wholesaler", r"wholesal|distribut|kirana|grocer|fmcg|trader|trading|dealer|stockist|supplier|dry ?fruit|horeca|c ?& ?f agent|super stockist"),
    ("institutional", r"canteen|mess\b|central kitchen|food service|hospitality services|airline catering|railway catering|mid.?day meal|facility management"),
    ("caterer", r"cater|banquet|tiffin|wedding food|halwai cater"),
    ("hotel_chain", r"\bhotel|resort|\binn\b|suites|palace hotel|hospitality"),
    ("sweets", r"sweet|mithai|halwai|mishthan|misthan|bakery|confection"),
    ("retail_chain", r"supermarket|hypermarket|mart\b|departmental|retail chain|bazaar chain|private label"),
    ("restaurant", r"restaurant|dhaba|bhojanalaya|thali|udupi|kitchen|eatery|cafe|café|bhavan|dosa|idli|chaat|food court|cloud kitchen|bhojan"),
]

# Words that suggest strong hing usage / high relevance (each hit adds to Fit)
RELEVANCE_TERMS = [
    "hing", "heeng", "asafoetida", "masala", "spice", "sambar", "rasam", "chaat", "namkeen", "bhujia",
    "pickle", "achar", "papad", "jain", "satvik", "sattvic", "no onion", "without onion", "pure veg",
    "pure vegetarian", "south indian", "gujarati", "marwari", "rajasthani", "udupi", "kadhi", "dal",
    "bulk", "wholesale", "manufacturer", "factory", "export", "fssai", "iso", "haccp", "brc",
]

# Signals of size (each adds to Fit)
SIZE_TERMS = {
    r"\b(pvt\.?|private)\s*(ltd|limited)\b": 4,
    r"^(?!.*\b(pvt|private)\b).*\b(limited|ltd)\b": 3,
    r"\bgroup\b|\bchain\b|\boutlets\b|\bbranches\b|pan.?india|\bnationwide\b": 4,
    r"\bfactory\b|\bplant\b|\bunit\b|\bindustries\b|\bmills?\b": 2,
    r"\bexport": 2,
    r"\b(iso|haccp|brc|fssc)\b": 3,
    r"trustseal|verified (exporter|supplier)|gold member|leading supplier|star supplier": 3,
    r"\b(crore|cr\.?)\b": 3,
    r"\b(5|five)[ -]?star\b|\bluxury\b": 3,
}

# --------------------------------------------------------------------------------------
# Personalisation hooks — one line per segment, used in templates as {{ hook }}
# --------------------------------------------------------------------------------------
HOOKS = {
    "hing_trade": "Since you process and trade hing, a steady source of good raw heeng at the right price is probably what matters most — that is exactly where we can help.",
    "spice_manufacturer": "Hing is usually the costliest ingredient per kg in a sambar, rasam or chaat masala blend, so even small swings in its strength show up in the final product. We supply hing with consistent strength batch after batch.",
    "namkeen_snacks": "In sev, bhujia, papdi and mathri, hing is what gives the signature aroma, and weak or adulterated hing is the first thing a regular customer notices. We supply strong, consistent hing suited for frying.",
    "spice_wholesaler": "Hing moves well and carries good margins for wholesalers, and buying direct from an importer cuts out a layer of middlemen for you.",
    "pickle_papad": "Hing plays a big role in the taste and shelf life of achar and papad, so a consistent, strong grade makes a real difference across batches.",
    "food_processing": "For ready-to-eat dals, premixes and gravies, a standardised hing grade keeps flavour identical from batch to batch — and we can match the strength to your recipe.",
    "exporter_importer": "We import and process hing ourselves, so we can offer export-friendly packing and steady volumes for your buyers.",
    "hotel_chain": "Your kitchens go through a fair amount of hing in dals, sambar, kadhi and tadkas every day, and a strong grade means chefs use less of it for the same flavour.",
    "caterer": "In bulk cooking for events, a strong hing grade means you use less per batch and get the same aroma every time — especially for Jain and no-onion-garlic menus.",
    "institutional": "For large daily-volume kitchens, a strong, consistent hing lowers the quantity used per meal and keeps the taste uniform across shifts.",
    "ayurveda_pharma": "For churnas, hing goli and digestive formulations, the purity and strength of hing matters a great deal, and we can share lot-wise quality details.",
    "retail_chain": "We can supply hing for your private-label range in consumer packs, with our own import and processing behind it.",
    "restaurant": "Dishes like dal, sambar, kadhi and chaat depend on good hing, and a stronger grade gives your chefs the same flavour with a smaller pinch.",
    "sweets": "Your namkeen and savoury counter depends on good hing for that signature aroma, and we supply it fresh and strong.",
    "grocery_retail": "Hing is a steady seller on any kirana shelf, and buying direct from the importer gives you a better margin than the usual distributor packs.",
    "grain_mill": "Many chakkis also grind masala for customers; if you do, we supply strong, pure hing direct from the importer.",
    "other": "We are a family business that imports and processes hing, and we supply it directly to businesses across India.",
}

# --------------------------------------------------------------------------------------
# Call scripts (Hinglish) — shown in Calling Mode, editable per segment
# --------------------------------------------------------------------------------------
GENERIC_SCRIPT = """1. Namaste, main {{ me.sender_name }} bol raha hoon, {{ me.company }} se. Kya main purchase / owner se baat kar sakta hoon?
2. Hum hing (asafoetida) ke importer aur processor hain — {{ me.products }} directly supply karte hain.
3. {{ hook }}
4. Abhi aap hing kahan se lete ho, aur mahine me lagbhag kitna lagta hai? (kg/month note karein)
5. Kaunsa grade use karte ho — powder, dana ya premium? Price range kya chal raha hai?
6. Kya main aapko sample bhej sakta hoon? Address aur WhatsApp number confirm kar dijiye.
7. Close: "Main aaj hi WhatsApp par rate list bhej deta hoon, aur [day] ko follow-up call karta hoon."

Objections:
• "Already have supplier" → "Bilkul, ek sample compare karke dekhiye — strength aur price dono me fark dikhega."
• "Price kya hai?" → grade aur quantity poochkar range batayein, exact rate WhatsApp par.
• "Busy hoon" → "Kaunsa time theek rahega?" — follow-up schedule karein."""

CALL_SCRIPTS = {
    "hing_trade": "Focus: raw heeng supply, import grades, consistency, price per kg for bulk lots, regular monthly supply.",
    "spice_manufacturer": "Focus: hing strength in masala blends (sambar/rasam/chaat), batch consistency, private-label / bulk packing (5 kg, 25 kg).",
    "namkeen_snacks": "Focus: aroma in fried snacks, consistency, monthly volume; ask which products use hing (sev, bhujia, papdi).",
    "spice_wholesaler": "Focus: margins, direct-from-importer pricing, brand vs loose, MOQ, credit terms.",
    "hotel_chain": "Ask for the purchase manager / executive chef. Focus: strength (less usage), central procurement, vendor registration process.",
    "caterer": "Focus: Jain / no onion-garlic menus, wedding season volumes, strength = less usage.",
    "institutional": "Ask for purchase / F&B manager. Focus: daily volume, consistency, vendor registration, payment terms.",
}

# --------------------------------------------------------------------------------------
# Default templates (Jinja2 syntax + {spin|tax}). Available variables are listed in the app.
# --------------------------------------------------------------------------------------
DEFAULT_TEMPLATES = [
    {
        "name": "Intro — generic", "channel": "email", "segment": "",
        "subject": "{Hing supply|Bulk hing} for {{ lead.name }}",
        "body": """{Hi|Hello|Namaste} {{ greet_name }},

I'm {{ me.sender_name }} from {{ me.company }}. We import and process hing (asafoetida) ourselves and supply it directly to businesses across India — {{ me.products }}.

{{ hook }}

Could I send you a free sample along with our bulk price list? If you let me know roughly how much hing you use in a month, I'll suggest the right grade.

{Regards|Thanks and regards},
{{ me.sender_name }}
{{ me.company }}
{% if me.phone %}{{ me.phone }}{% endif %}{% if me.website %} | {{ me.website }}{% endif %}

{{ optout }}""",
    },
    {
        "name": "Intro — manufacturers (masala / namkeen / pickle / RTE)", "channel": "email",
        "segment": "spice_manufacturer,namkeen_snacks,pickle_papad,food_processing",
        "subject": "{Consistent hing supply|Hing supply} for {{ lead.name }}",
        "body": """{Hi|Hello} {{ greet_name }},

I came across {{ lead.name }}{% if lead.city %} in {{ lead.city }}{% endif %} and wanted to reach out directly.

{{ hook }}

We are hing importers and processors ({{ me.company }}), so you would be buying at source — {{ me.products }}, in bulk packing that suits production.

Would it help if I sent a sample for your QC team to compare with what you use today?

Regards,
{{ me.sender_name }}
{{ me.company }}{% if me.phone %} | {{ me.phone }}{% endif %}

{{ optout }}""",
    },
    {
        "name": "Intro — hotels, caterers & kitchens", "channel": "email",
        "segment": "hotel_chain,caterer,institutional,restaurant",
        "subject": "Hing supply for your {kitchen|kitchens}",
        "body": """{Dear|Hello} {{ greet_name }},

{{ hook }}

We ({{ me.company }}) import and process hing ourselves and supply it directly to kitchens and caterers — which usually works out cheaper and stronger than buying it through a local distributor.

I'd be glad to send a sample for your chef to try, along with our price list for monthly supply. Who would be the right person to speak to about purchase?

Regards,
{{ me.sender_name }}
{{ me.company }}{% if me.phone %} | {{ me.phone }}{% endif %}

{{ optout }}""",
    },
    {
        "name": "Intro — wholesalers & distributors", "channel": "email",
        "segment": "spice_wholesaler,exporter_importer,retail_chain,hing_trade",
        "subject": "Direct-from-importer hing rates for {{ lead.name }}",
        "body": """{Hi|Hello} {{ greet_name }},

{{ hook }}

{{ me.company }} imports and processes hing, and we supply {{ me.products }} to wholesalers{% if lead.city %} in {{ lead.city }}{% endif %} and across India, loose or packed.

Shall I share our current bulk rate list on WhatsApp or email?

Regards,
{{ me.sender_name }}
{{ me.company }}{% if me.phone %} | {{ me.phone }}{% endif %}

{{ optout }}""",
    },
    {
        "name": "Follow-up 1 — bump", "channel": "email", "segment": "",
        "subject": "Re: {{ prev_subject }}",
        "body": """{Hi|Hello} {{ greet_name }},

Just following up on my note below about hing supply for {{ lead.name }}. Happy to send a free sample — just reply with the delivery address.

{Regards|Thanks},
{{ me.sender_name }}{% if me.phone %} | {{ me.phone }}{% endif %}

{{ optout }}""",
    },
    {
        "name": "Follow-up 2 — value + sample", "channel": "email", "segment": "",
        "subject": "Re: {{ prev_subject }}",
        "body": """{Hi|Hello} {{ greet_name }},

One quick thought: with hing, the cheapest per-kg price often isn't the cheapest in use — a stronger grade means a smaller quantity per batch. That's why most of our buyers start by comparing a sample side by side with their current hing.

If it's useful, I can courier a {100 g|small} sample this week. Should I?

Regards,
{{ me.sender_name }}
{{ me.company }}{% if me.phone %} | {{ me.phone }}{% endif %}

{{ optout }}""",
    },
    {
        "name": "Follow-up 3 — close the loop", "channel": "email", "segment": "",
        "subject": "Re: {{ prev_subject }}",
        "body": """{Hi|Hello} {{ greet_name }},

I don't want to fill your inbox, so this is my last note. If hing purchase is handled by someone else at {{ lead.name }}, I'd be grateful if you could point me to them.

{% if me.phone %}Our number is {{ me.phone }} whenever you need a quote.{% else %}Just reply here whenever you need a quote.{% endif %}

Regards,
{{ me.sender_name }}

{{ optout }}""",
    },
    {
        "name": "WhatsApp — intro", "channel": "whatsapp", "segment": "",
        "subject": "",
        "body": """Namaste {{ greet_name }} 🙏
Main {{ me.sender_name }}, {{ me.company }} se. Hum hing ke importer & processor hain — {{ me.products }} bulk me direct supply karte hain.
Kya main aapko free sample aur rate list bhej sakta hoon?""",
    },
    {
        "name": "WhatsApp — after call (rate list)", "channel": "whatsapp", "segment": "",
        "subject": "",
        "body": """Namaste {{ greet_name }}, abhi baat karke achha laga 🙏
Jaise discuss hua, {{ me.company }} ki hing rate list share kar raha hoon. Sample ke liye address bhej dijiye.
— {{ me.sender_name }}{% if me.phone %}, {{ me.phone }}{% endif %}""",
    },
    {
        "name": "Call script — generic", "channel": "call_script", "segment": "",
        "subject": "", "body": GENERIC_SCRIPT,
    },
]


# --------------------------------------------------------------------------------------
# v2: markets. India keywords are tagged "india"; global data lives in world.py
# --------------------------------------------------------------------------------------
from .world import NEW_HOOKS  # noqa: E402
HOOKS.update(NEW_HOOKS)
MARKET_OF_INDIA_TEMPLATES = {
    "Intro — generic": "india", "Intro — manufacturers (masala / namkeen / pickle / RTE)": "india",
    "Intro — hotels, caterers & kitchens": "india", "Intro — wholesalers & distributors": "india",
    "WhatsApp — intro": "india", "WhatsApp — after call (rate list)": "india", "Call script — generic": "india",
}
