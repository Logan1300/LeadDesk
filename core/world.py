"""Global markets: countries (phone rules), high-potential cities abroad, and keywords that find hing buyers
outside India. Everything is copied into the database on first run and is editable in the app
(Keywords & cities page) — you can add any city in any country."""

# name: (ISO2, dialling code, trunk prefix, national number lengths, mobile first digits)
COUNTRIES = {
    "India": ("IN", "91", "0", (10,), "6789"),
    "United Kingdom": ("GB", "44", "0", (10, 9), "7"),
    "United States": ("US", "1", "", (10,), ""),
    "Canada": ("CA", "1", "", (10,), ""),
    "United Arab Emirates": ("AE", "971", "0", (8, 9), "5"),
    "Saudi Arabia": ("SA", "966", "0", (8, 9), "5"),
    "Qatar": ("QA", "974", "", (8,), "3567"),
    "Oman": ("OM", "968", "", (8,), "79"),
    "Kuwait": ("KW", "965", "", (8,), "569"),
    "Bahrain": ("BH", "973", "", (8,), "36"),
    "Singapore": ("SG", "65", "", (8,), "89"),
    "Malaysia": ("MY", "60", "0", (9, 10, 8), "1"),
    "Australia": ("AU", "61", "0", (9,), "4"),
    "New Zealand": ("NZ", "64", "0", (8, 9, 10), "2"),
    "South Africa": ("ZA", "27", "0", (9,), "678"),
    "Kenya": ("KE", "254", "0", (9,), "71"),
    "Tanzania": ("TZ", "255", "0", (9,), "67"),
    "Uganda": ("UG", "256", "0", (9,), "7"),
    "Mauritius": ("MU", "230", "", (7, 8), "5"),
    "Fiji": ("FJ", "679", "", (7,), "789"),
    "Nepal": ("NP", "977", "0", (8, 9, 10), "9"),
    "Sri Lanka": ("LK", "94", "0", (9,), "7"),
    "Bangladesh": ("BD", "880", "0", (8, 9, 10), "1"),
    "Maldives": ("MV", "960", "", (7,), "79"),
    "Germany": ("DE", "49", "0", (6, 7, 8, 9, 10, 11), "1"),
    "Netherlands": ("NL", "31", "0", (9,), "6"),
    "Belgium": ("BE", "32", "0", (8, 9), "4"),
    "France": ("FR", "33", "0", (9,), "67"),
    "Ireland": ("IE", "353", "0", (7, 8, 9), "8"),
    "Italy": ("IT", "39", "", (6, 7, 8, 9, 10, 11), "3"),
    "Spain": ("ES", "34", "", (9,), "67"),
    "Portugal": ("PT", "351", "", (9,), "9"),
    "Switzerland": ("CH", "41", "0", (9,), "7"),
    "Sweden": ("SE", "46", "0", (7, 8, 9), "7"),
    "Norway": ("NO", "47", "", (8,), "49"),
    "Denmark": ("DK", "45", "", (8,), ""),
    "Hong Kong": ("HK", "852", "", (8,), "5679"),
    "Japan": ("JP", "81", "0", (9, 10), "789"),
    "Thailand": ("TH", "66", "0", (8, 9), "689"),
    "Indonesia": ("ID", "62", "0", (8, 9, 10, 11, 12), "8"),
    "Trinidad and Tobago": ("TT", "1", "", (10,), ""),
    "Guyana": ("GY", "592", "", (7,), "6"),
    "Suriname": ("SR", "597", "", (6, 7), "78"),
    "Nigeria": ("NG", "234", "0", (8, 10), "789"),
    "Ghana": ("GH", "233", "0", (9,), "25"),
}

COUNTRY_ALIASES = {
    "uk": "United Kingdom", "u.k.": "United Kingdom", "england": "United Kingdom", "scotland": "United Kingdom",
    "wales": "United Kingdom", "great britain": "United Kingdom", "britain": "United Kingdom",
    "usa": "United States", "u.s.a.": "United States", "u.s.": "United States", "united states of america": "United States",
    "uae": "United Arab Emirates", "u.a.e.": "United Arab Emirates", "emirates": "United Arab Emirates",
    "ksa": "Saudi Arabia", "kingdom of saudi arabia": "Saudi Arabia", "the netherlands": "Netherlands",
    "holland": "Netherlands", "trinidad": "Trinidad and Tobago", "republic of ireland": "Ireland",
    "bharat": "India",
}

# (search label, canonical city, region, country, tier 1=priority)
# Search labels can be a neighbourhood: Google Maps shows at most ~120 places per search, so searching the
# Indian-diaspora neighbourhoods separately finds far more shops and wholesalers than the whole city at once.
GLOBAL_CITIES = [
    # United Kingdom
    ("London", "London", "England", "United Kingdom", 1), ("Southall, London", "London", "England", "United Kingdom", 1),
    ("Wembley, London", "London", "England", "United Kingdom", 1), ("East Ham, London", "London", "England", "United Kingdom", 1),
    ("Tooting, London", "London", "England", "United Kingdom", 2), ("Harrow, London", "London", "England", "United Kingdom", 2),
    ("Ilford, London", "London", "England", "United Kingdom", 2), ("Hounslow, London", "London", "England", "United Kingdom", 2),
    ("Park Royal, London", "London", "England", "United Kingdom", 1),
    ("Leicester", "Leicester", "England", "United Kingdom", 1), ("Birmingham", "Birmingham", "England", "United Kingdom", 1),
    ("Manchester", "Manchester", "England", "United Kingdom", 1), ("Bradford", "Bradford", "England", "United Kingdom", 1),
    ("Leeds", "Leeds", "England", "United Kingdom", 2), ("Coventry", "Coventry", "England", "United Kingdom", 2),
    ("Wolverhampton", "Wolverhampton", "England", "United Kingdom", 2), ("Slough", "Slough", "England", "United Kingdom", 2),
    ("Luton", "Luton", "England", "United Kingdom", 2), ("Glasgow", "Glasgow", "Scotland", "United Kingdom", 2),
    ("Sheffield", "Sheffield", "England", "United Kingdom", 3), ("Nottingham", "Nottingham", "England", "United Kingdom", 3),
    ("Preston", "Preston", "England", "United Kingdom", 3), ("Blackburn", "Blackburn", "England", "United Kingdom", 3),
    ("Edinburgh", "Edinburgh", "Scotland", "United Kingdom", 3), ("Cardiff", "Cardiff", "Wales", "United Kingdom", 3),
    # United States
    ("New York", "New York", "NY", "United States", 1), ("Jackson Heights, New York", "New York", "NY", "United States", 1),
    ("Jersey City, NJ", "Jersey City", "NJ", "United States", 1), ("Edison, NJ", "Edison", "NJ", "United States", 1),
    ("Iselin, NJ", "Iselin", "NJ", "United States", 2), ("Chicago", "Chicago", "IL", "United States", 1),
    ("Devon Avenue, Chicago", "Chicago", "IL", "United States", 1), ("Houston", "Houston", "TX", "United States", 1),
    ("Dallas", "Dallas", "TX", "United States", 1), ("Irving, TX", "Irving", "TX", "United States", 2),
    ("Plano, TX", "Plano", "TX", "United States", 2), ("Atlanta", "Atlanta", "GA", "United States", 1),
    ("San Jose, CA", "San Jose", "CA", "United States", 1), ("Fremont, CA", "Fremont", "CA", "United States", 1),
    ("Sunnyvale, CA", "Sunnyvale", "CA", "United States", 2), ("Los Angeles", "Los Angeles", "CA", "United States", 2),
    ("Artesia, CA", "Artesia", "CA", "United States", 1), ("Seattle", "Seattle", "WA", "United States", 2),
    ("Boston", "Boston", "MA", "United States", 2), ("Philadelphia", "Philadelphia", "PA", "United States", 2),
    ("Washington DC", "Washington", "DC", "United States", 2), ("Detroit", "Detroit", "MI", "United States", 3),
    ("Austin", "Austin", "TX", "United States", 3), ("Phoenix", "Phoenix", "AZ", "United States", 3),
    ("Charlotte", "Charlotte", "NC", "United States", 3), ("Raleigh", "Raleigh", "NC", "United States", 3),
    ("Columbus, OH", "Columbus", "OH", "United States", 3), ("Minneapolis", "Minneapolis", "MN", "United States", 3),
    ("Orlando", "Orlando", "FL", "United States", 3), ("Tampa", "Tampa", "FL", "United States", 3),
    ("Denver", "Denver", "CO", "United States", 3),
    # Canada
    ("Toronto", "Toronto", "ON", "Canada", 1), ("Brampton", "Brampton", "ON", "Canada", 1),
    ("Mississauga", "Mississauga", "ON", "Canada", 1), ("Scarborough, Toronto", "Toronto", "ON", "Canada", 2),
    ("Surrey, BC", "Surrey", "BC", "Canada", 1), ("Vancouver", "Vancouver", "BC", "Canada", 2),
    ("Calgary", "Calgary", "AB", "Canada", 2), ("Edmonton", "Edmonton", "AB", "Canada", 2),
    ("Montreal", "Montreal", "QC", "Canada", 2), ("Winnipeg", "Winnipeg", "MB", "Canada", 3), ("Ottawa", "Ottawa", "ON", "Canada", 3),
    # Gulf
    ("Dubai", "Dubai", "Dubai", "United Arab Emirates", 1), ("Bur Dubai, Dubai", "Dubai", "Dubai", "United Arab Emirates", 1),
    ("Karama, Dubai", "Dubai", "Dubai", "United Arab Emirates", 1), ("Deira, Dubai", "Dubai", "Dubai", "United Arab Emirates", 1),
    ("Al Quoz, Dubai", "Dubai", "Dubai", "United Arab Emirates", 1), ("Al Ras, Deira, Dubai", "Dubai", "Dubai", "United Arab Emirates", 1),
    ("Abu Dhabi", "Abu Dhabi", "Abu Dhabi", "United Arab Emirates", 1), ("Mussafah, Abu Dhabi", "Abu Dhabi", "Abu Dhabi", "United Arab Emirates", 2),
    ("Sharjah", "Sharjah", "Sharjah", "United Arab Emirates", 1), ("Ajman", "Ajman", "Ajman", "United Arab Emirates", 3),
    ("Riyadh", "Riyadh", "Riyadh", "Saudi Arabia", 2), ("Jeddah", "Jeddah", "Makkah", "Saudi Arabia", 2),
    ("Dammam", "Dammam", "Eastern Province", "Saudi Arabia", 2), ("Al Khobar", "Al Khobar", "Eastern Province", "Saudi Arabia", 3),
    ("Doha", "Doha", "", "Qatar", 1), ("Muscat", "Muscat", "", "Oman", 1), ("Salalah", "Salalah", "", "Oman", 3),
    ("Kuwait City", "Kuwait City", "", "Kuwait", 1), ("Manama", "Manama", "", "Bahrain", 2),
    # South-east Asia & East Asia
    ("Singapore", "Singapore", "", "Singapore", 1), ("Little India, Singapore", "Singapore", "", "Singapore", 1),
    ("Kuala Lumpur", "Kuala Lumpur", "", "Malaysia", 1), ("Brickfields, Kuala Lumpur", "Kuala Lumpur", "", "Malaysia", 1),
    ("Klang", "Klang", "Selangor", "Malaysia", 2), ("Penang", "George Town", "Penang", "Malaysia", 2),
    ("Johor Bahru", "Johor Bahru", "Johor", "Malaysia", 2), ("Ipoh", "Ipoh", "Perak", "Malaysia", 3),
    ("Hong Kong", "Hong Kong", "", "Hong Kong", 2), ("Tokyo", "Tokyo", "", "Japan", 3),
    ("Bangkok", "Bangkok", "", "Thailand", 3), ("Jakarta", "Jakarta", "", "Indonesia", 3),
    # Oceania
    ("Sydney", "Sydney", "NSW", "Australia", 1), ("Harris Park, Sydney", "Sydney", "NSW", "Australia", 1),
    ("Melbourne", "Melbourne", "VIC", "Australia", 1), ("Dandenong, Melbourne", "Melbourne", "VIC", "Australia", 1),
    ("Brisbane", "Brisbane", "QLD", "Australia", 2), ("Perth", "Perth", "WA", "Australia", 2),
    ("Adelaide", "Adelaide", "SA", "Australia", 3), ("Auckland", "Auckland", "", "New Zealand", 1),
    ("Wellington", "Wellington", "", "New Zealand", 3), ("Christchurch", "Christchurch", "", "New Zealand", 3),
    ("Suva", "Suva", "", "Fiji", 2), ("Nadi", "Nadi", "", "Fiji", 3),
    # Africa & Indian Ocean
    ("Durban", "Durban", "KwaZulu-Natal", "South Africa", 1), ("Johannesburg", "Johannesburg", "Gauteng", "South Africa", 1),
    ("Fordsburg, Johannesburg", "Johannesburg", "Gauteng", "South Africa", 2), ("Pietermaritzburg", "Pietermaritzburg", "KwaZulu-Natal", "South Africa", 2),
    ("Cape Town", "Cape Town", "Western Cape", "South Africa", 3), ("Pretoria", "Pretoria", "Gauteng", "South Africa", 3),
    ("Nairobi", "Nairobi", "", "Kenya", 1), ("Mombasa", "Mombasa", "", "Kenya", 2),
    ("Dar es Salaam", "Dar es Salaam", "", "Tanzania", 2), ("Kampala", "Kampala", "", "Uganda", 2),
    ("Port Louis", "Port Louis", "", "Mauritius", 1), ("Lagos", "Lagos", "", "Nigeria", 3), ("Accra", "Accra", "", "Ghana", 3),
    # Neighbours
    ("Kathmandu", "Kathmandu", "", "Nepal", 1), ("Birgunj", "Birgunj", "", "Nepal", 2),
    ("Colombo", "Colombo", "", "Sri Lanka", 1), ("Jaffna", "Jaffna", "", "Sri Lanka", 3),
    ("Dhaka", "Dhaka", "", "Bangladesh", 2), ("Chittagong", "Chittagong", "", "Bangladesh", 3), ("Malé", "Malé", "", "Maldives", 3),
    # Europe
    ("Frankfurt", "Frankfurt", "", "Germany", 2), ("Berlin", "Berlin", "", "Germany", 3), ("Munich", "Munich", "", "Germany", 3),
    ("Hamburg", "Hamburg", "", "Germany", 3), ("Cologne", "Cologne", "", "Germany", 3),
    ("Amsterdam", "Amsterdam", "", "Netherlands", 2), ("The Hague", "The Hague", "", "Netherlands", 1),
    ("Rotterdam", "Rotterdam", "", "Netherlands", 3), ("Brussels", "Brussels", "", "Belgium", 3), ("Antwerp", "Antwerp", "", "Belgium", 3),
    ("Paris", "Paris", "", "France", 2), ("La Chapelle, Paris", "Paris", "", "France", 2), ("Dublin", "Dublin", "", "Ireland", 2),
    ("Milan", "Milan", "", "Italy", 3), ("Rome", "Rome", "", "Italy", 3), ("Barcelona", "Barcelona", "", "Spain", 3),
    ("Madrid", "Madrid", "", "Spain", 3), ("Lisbon", "Lisbon", "", "Portugal", 3), ("Zurich", "Zurich", "", "Switzerland", 3),
    ("Geneva", "Geneva", "", "Switzerland", 3), ("Stockholm", "Stockholm", "", "Sweden", 3), ("Oslo", "Oslo", "", "Norway", 3),
    ("Copenhagen", "Copenhagen", "", "Denmark", 3),
    # Caribbean & South America (large Indian-origin communities)
    ("Port of Spain", "Port of Spain", "", "Trinidad and Tobago", 2), ("Chaguanas", "Chaguanas", "", "Trinidad and Tobago", 2),
    ("Georgetown", "Georgetown", "", "Guyana", 2), ("Paramaribo", "Paramaribo", "", "Suriname", 2),
]

# Wholesale / trade areas inside India worth searching on their own
INDIA_TRADE_AREAS = [
    ("Khari Baoli, Delhi", "Delhi", "Delhi", 1), ("Naya Bazar, Delhi", "Delhi", "Delhi", 1),
    ("Masjid Bunder, Mumbai", "Mumbai", "Maharashtra", 1), ("Vashi APMC, Navi Mumbai", "Navi Mumbai", "Maharashtra", 1),
    ("Siyaganj, Indore", "Indore", "Madhya Pradesh", 1), ("Kalupur, Ahmedabad", "Ahmedabad", "Gujarat", 2),
    ("Burrabazar, Kolkata", "Kolkata", "West Bengal", 1), ("Begum Bazar, Hyderabad", "Hyderabad", "Telangana", 1),
    ("Yeshwanthpur APMC, Bengaluru", "Bengaluru", "Karnataka", 2), ("George Town, Chennai", "Chennai", "Tamil Nadu", 1),
]

# (keyword, segment, priority, market)   market: india / global / both
GLOBAL_KEYWORDS = [
    # Importers & distributors — the real buyers abroad: one importer supplies hundreds of shops
    ("spice importer", "food_importer", 1, "global"), ("indian food importer", "food_importer", 1, "global"),
    ("indian food distributor", "food_importer", 1, "global"), ("ethnic food distributor", "food_importer", 1, "global"),
    ("asian food wholesaler", "food_importer", 1, "global"), ("indian grocery wholesale", "food_importer", 1, "global"),
    ("spice wholesaler", "food_importer", 1, "global"), ("foodstuff trading", "food_importer", 1, "global"),
    ("spices trading company", "food_importer", 1, "global"), ("cash and carry", "food_importer", 1, "global"),
    ("food importer", "food_importer", 2, "global"), ("food service distributor", "food_importer", 2, "global"),
    ("restaurant supplies wholesaler", "food_importer", 2, "global"),
    # Manufacturers abroad that blend spices / make Indian food
    ("spice manufacturer", "spice_manufacturer", 1, "global"), ("curry powder manufacturer", "spice_manufacturer", 1, "global"),
    ("spice blending company", "spice_manufacturer", 2, "global"), ("seasoning manufacturer", "food_processing", 2, "global"),
    ("indian ready meals manufacturer", "food_processing", 1, "global"), ("indian snacks manufacturer", "namkeen_snacks", 1, "global"),
    ("indian sweets manufacturer", "namkeen_snacks", 2, "global"), ("pickle manufacturer", "pickle_papad", 2, "global"),
    # Retail — larger stores and chains can import directly or private-label
    ("indian grocery store", "ethnic_grocery", 1, "global"), ("indian supermarket", "ethnic_grocery", 1, "global"),
    ("asian grocery store", "ethnic_grocery", 2, "global"), ("south asian grocery", "ethnic_grocery", 2, "global"),
    ("desi grocery store", "ethnic_grocery", 2, "global"), ("indo pak grocery", "ethnic_grocery", 2, "global"),
    ("sri lankan grocery", "ethnic_grocery", 3, "global"), ("nepali grocery store", "ethnic_grocery", 3, "global"),
    ("indian spice shop", "ethnic_grocery", 2, "global"),
    # Kitchens that cook without onion/garlic use a lot of hing
    ("iskcon temple", "temple_kitchen", 1, "both"), ("swaminarayan temple", "temple_kitchen", 1, "both"),
    ("govinda's restaurant", "temple_kitchen", 2, "both"), ("jain temple", "temple_kitchen", 2, "both"),
    ("hindu temple", "temple_kitchen", 2, "global"), ("gurudwara", "temple_kitchen", 3, "both"),
    # Food service
    ("south indian restaurant", "restaurant", 2, "global"), ("vegetarian indian restaurant", "restaurant", 2, "global"),
    ("gujarati restaurant", "restaurant", 2, "global"), ("indian restaurant", "restaurant", 3, "global"),
    ("indian caterers", "caterer", 1, "global"), ("indian wedding caterers", "caterer", 2, "global"),
    ("ayurvedic store", "ayurveda_pharma", 3, "global"),
]

# Extra India keywords added in v2
INDIA_EXTRA_KEYWORDS = [
    ("akshaya patra kitchen", "temple_kitchen", 2, "india"), ("jain bhojanshala", "temple_kitchen", 2, "india"),
    ("temple trust kitchen", "temple_kitchen", 3, "india"),
]

NEW_SEGMENTS = {
    "food_importer": {"label": "Importers & food distributors", "weight": 30},
    "ethnic_grocery": {"label": "Indian / Asian grocery stores", "weight": 20},
    "temple_kitchen": {"label": "Temples & community kitchens", "weight": 16},
}

NEW_HOOKS = {
    "food_importer": "As an importer, you'll know that hing quality varies a lot between suppliers. Because we process it ourselves in India, we can offer steady quality, private-label packing and export documentation for your market.",
    "ethnic_grocery": "Hing is one of those items every Indian kitchen needs and customers notice when it is weak. We can supply a strong, consistent hing in retail packs, either directly or through your wholesaler.",
    "temple_kitchen": "Kitchens that cook without onion and garlic rely heavily on hing for flavour, so a strong, pure grade makes a real difference — and means you use less of it.",
}

GLOBAL_TEMPLATES = [
    {
        "name": "Intro — importers & distributors (international)", "channel": "email", "market": "global",
        "segment": "food_importer,exporter_importer,spice_wholesaler,spice_manufacturer,food_processing,namkeen_snacks,pickle_papad,hing_trade",
        "subject": "{Hing (asafoetida) supply from India|Direct hing supply} for {{ lead.name }}",
        "body": """{Hello|Hi|Dear} {{ greet_name }},

I'm {{ me.sender_name }} from {{ me.company }} in India. We import raw hing (asafoetida) and process it ourselves, and we're looking for importers and distributors{% if lead.country %} in {{ lead.country }}{% endif %}.

{{ hook }}

We supply {{ me.products }} — in bulk or in retail packs under our brand or yours. Happy to quote FOB/CIF and send samples for evaluation.

Would you be open to a short call, or should I send our product sheet and price list?

{Best regards|Kind regards},
{{ me.sender_name }}
{{ me.company }}{% if me.phone %} | {{ me.phone }} (WhatsApp){% endif %}{% if me.website %} | {{ me.website }}{% endif %}

{{ optout }}""",
    },
    {
        "name": "Intro — grocery stores, restaurants & temples (international)", "channel": "email", "market": "global",
        "segment": "ethnic_grocery,retail_chain,restaurant,caterer,temple_kitchen,hotel_chain,institutional,sweets,ayurveda_pharma,other",
        "subject": "{Hing|Asafoetida (hing)} for {{ lead.name }}",
        "body": """{Hello|Hi|Namaste} {{ greet_name }},

I'm {{ me.sender_name }} from {{ me.company }}, a hing (asafoetida) processor in India.

{{ hook }}

Could you tell me which hing you use or stock today and who supplies it? If the volumes make sense we can ship directly; otherwise I'd be glad to make sure our hing reaches you through your existing wholesaler.

{Best regards|Kind regards},
{{ me.sender_name }}
{{ me.company }}{% if me.phone %} | {{ me.phone }} (WhatsApp){% endif %}

{{ optout }}""",
    },
    {
        "name": "WhatsApp — intro (international, English)", "channel": "whatsapp", "market": "global", "segment": "",
        "subject": "",
        "body": """Hello {{ greet_name }}, this is {{ me.sender_name }} from {{ me.company }}, India. We process and export hing (asafoetida) — {{ me.products }}.
Could I send you our product sheet and export prices?""",
    },
    {
        "name": "Call script — international (English)", "channel": "call_script", "market": "global", "segment": "",
        "subject": "",
        "body": """1. Hello, this is {{ me.sender_name }} calling from {{ me.company }} in India. May I speak with the person who handles purchasing?
2. We import raw hing (asafoetida) and process it ourselves — {{ me.products }}.
3. {{ hook }}
4. Which hing do you use or stock today, and who supplies it? Roughly how much per month?
5. Do you import directly from India, or buy through a local distributor? (If distributor: note the name — that is a lead too.)
6. Can I email or WhatsApp our product sheet and send samples?
7. Close: confirm email / WhatsApp number and agree a follow-up date.

Objections:
• "We buy locally" → "Understood — could you share your distributor's name? We'd supply them, so it reaches you fresher and cheaper."
• "Price?" → ask volume and pack size; quote FOB/CIF by email.
• Time zones: call between 10:00 and 16:00 their local time.""",
    },
]
