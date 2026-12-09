"""Real leads from the Haryana search of 9 Dec 2026 (name, Google category, keyword) with the business type and
"hing buyer?" verdict a person would give. Guards against the mistakes seen in that search: atta chakkis graded A
as masala makers, market squares and packaging firms graded B, wholesalers called manufacturers."""
import os, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("LEADDESK_DB", os.path.join(tempfile.mkdtemp(), "t.db"))
import pytest
from core import seed
from core.leads import classify
from core.relevance import judge

seed.seed()
KW = {"spice grinding mill": "spice_manufacturer", "masala company": "spice_manufacturer",
      "chaat masala manufacturer": "spice_manufacturer", "asafoetida manufacturer": "hing_trade",
      "masala udyog": "spice_manufacturer", "compounded asafoetida": "hing_trade"}

CASES = [
    # name, category, keyword, expected segment, allowed verdicts
    ("Shivam Flour & Oil Mill-Natural Seed Enterprises(Shivam Atta Chakki)", "Manufacturer", "spice grinding mill", "grain_mill", {"check", "likely"}),
    ("Jawa ji atta chakki dwarka sec 6", "Flour mill", "spice grinding mill", "grain_mill", {"check"}),
    ("Har-Gun Atta Chakki - Freshly Grinded Flours, Spices & Oils", "Flour mill", "spice grinding mill", "grain_mill", {"check", "buyer"}),
    ("The Nature's Palm Atta Chakki Sec 70A", "Flour mill", "spice grinding mill", "grain_mill", {"check"}),
    ("Apna Atta", "Flour mill", "spice grinding mill", "grain_mill", {"check"}),
    ("Hissar Roller Flour Mills Pvt Ltd", "Flour mill", "spice grinding mill", "grain_mill", {"check"}),
    ("Luxmi Rice Mills", "Rice mill", "spice grinding mill", "grain_mill", {"check"}),
    ("KPG Masale", "Spices Exporter", "masala company", "spice_wholesaler", {"buyer"}),
    ("P.S GOLD MASALE & FOODS", "Spices Wholesaler", "chaat masala manufacturer", "spice_manufacturer", {"buyer"}),
    ("Bawa Masala Co Pvt Ltd | BMC SPICES", "Manufacturer", "masala company", "spice_manufacturer", {"buyer"}),
    ("Manthan masala factory", "Wholesaler", "masala company", "spice_manufacturer", {"buyer"}),
    ("M D H Pvt Ltd", "Manufacturer", "masala company", "spice_manufacturer", {"likely"}),
    ("Royal Spices", "Spices Wholesaler", "masala company", "spice_wholesaler", {"buyer"}),
    ("SHANI DEV SPICES", "Spices Wholesaler", "masala company", "spice_wholesaler", {"buyer"}),
    ("Gupta Ji masala store", "Spices Wholesaler", "masala company", "spice_wholesaler", {"buyer"}),
    ("Wahe Guru Hing", "Spices Wholesaler", "asafoetida manufacturer", "hing_trade", {"buyer"}),
    ("Rajwada Hing | Best Hing in India", "FMCG Manufacturer", "asafoetida manufacturer", "hing_trade", {"buyer"}),
    ("Neetu's Desi Aachar", "Food Processing Company", "masala company", "pickle_papad", {"buyer"}),
    ("Kanak Dhara Agro Products India Pvt. Ltd.", "Food manufacturer", "chaat masala manufacturer", "food_processing", {"buyer"}),
    ("Rashan Point", "Grocery store", "chaat masala manufacturer", "grocery_retail", {"buyer"}),
    ("Luxmi Store (Kiryana)", "Grocery store", "chaat masala manufacturer", "grocery_retail", {"buyer"}),
    ("Reliance SMART Bazaar", "Hypermarket", "chaat masala manufacturer", "retail_chain", {"buyer"}),
    ("Bansal Distributors", "FMCG Goods Wholesaler", "chaat masala manufacturer", "spice_wholesaler", {"buyer"}),
    ("Nikunj Trading", "Wholesaler", "masala company", "spice_wholesaler", {"likely"}),
    ("The Brothers Catering | catering servcies in Hisar", "Caterer", "chaat masala manufacturer", "caterer", {"buyer"}),
    ("Tammana Rasoi & Tiffin service", "Tiffin Service Provider", "chaat masala manufacturer", "caterer", {"buyer"}),
    ("Bikanervala | Hisar", "Family restaurant", "chaat masala manufacturer", "restaurant", {"buyer"}),
    ("Chawla Sweets", "Sweet shop", "chaat masala manufacturer", "sweets", {"buyer"}),
    ("Standard Herbal Products Private Limited", "Produce wholesaler", "asafoetida manufacturer", "ayurveda_pharma", {"buyer", "check"}),
    # not hing buyers
    ("SUNPACK SOLUTIONS PVT. LTD.", "Manufacturer", "spice grinding mill", "other", {"not"}),
    ("suthar pack tech", "Suppliers", "spice grinding mill", "other", {"not"}),
    ("FILL PACK INDUSTRIES", "Manufacturer", "spice grinding mill", "other", {"not"}),
    ("Huntech Engineers Pvt. Ltd.", "Manufacturer", "asafoetida manufacturer", "other", {"not"}),
    ("GENIUS ENGINEERING AND SOLUTIONS", "Manufacturer", "spice grinding mill", "other", {"not"}),
    ("Grain Milling Technology", "Manufacturer", "spice grinding mill", "other", {"not"}),
    ("Sarangpuriya's Detergent", "Manufacturer", "masala company", "other", {"not"}),
    ("Priya trader pan masala (noor pan masala)", "Manufacturer", "masala company", "other", {"not"}),
    ("Masala Udyog Gurukul", "Training center", "masala udyog", "other", {"not"}),
    ("Sector 7 Market", "Market", "masala company", "other", {"not"}),
    ("Gandhi Camp Market,Rohtak", "Market", "chaat masala manufacturer", "other", {"not"}),
    ("GANAPATI DHAM INDUSTRIAL AREA", "Business park", "masala company", "other", {"not"}),
    ("New Grain Market, Gohana", "Produce market", "chaat masala manufacturer", "other", {"not"}),
    ("Chawla Brothers", "Office supply wholesaler", "chaat masala manufacturer", "other", {"not"}),
    ("Bharti Home Products", "Food processing equipment", "spice grinding mill", "other", {"not"}),
    ("Mast Banarasi Paan Bahadurgarh", "Food products supplier", "masala company", "spice_wholesaler", {"not"}),
    ("Puri's Dhaba", "Cured ham bar", "chaat masala manufacturer", "restaurant", {"check", "not"}),
    # found by the independent review: real food buyers that must NOT be ruled out
    ("Sodexo Food Solutions India", "Caterer", "", "caterer", {"buyer"}),
    ("Agro Tech Foods Ltd", "", "", "food_processing", {"buyer"}),
    ("Gold Coin Masala Pack", "Spice manufacturer", "", "spice_manufacturer", {"buyer"}),
    ("Gupta Paan & Namkeen", "", "", "namkeen_snacks", {"buyer"}),
    ("Mahesh Lunch Home", "Seafood restaurant", "", "restaurant", {"buyer"}),
    ("Barbeque Nation", "Barbecue restaurant", "", "restaurant", {"buyer"}),
    ("Shree Ram General Stores", "", "", "grocery_retail", {"buyer"}),
    ("Ramesh Hingwale", "", "", "hing_trade", {"buyer"}),
    ("Gandhi Brothers", "Wholesaler", "", "other", {"check"}),
    ("Kitchen World", "Home goods store", "", "other", {"check", "not"}),
    # unclear: kept, at most C
    ("Kd industries", "Corporate office", "masala company", "spice_manufacturer", {"check"}),
    ("Fresh Food Processing", "Cold storage facility", "asafoetida manufacturer", "food_processing", {"check", "not"}),
    ("VedaVati Masala Chai", "Tea store", "masala company", "spice_manufacturer", {"check"}),
]


@pytest.mark.parametrize("name,cat,kw,seg,verdicts", CASES)
def test_real_lead(name, cat, kw, seg, verdicts):
    v, why = judge(name, cat, "", kw)
    assert v in verdicts, f"{name} | {cat}: verdict {v} ({why})"
    if v != "not":
        assert classify(name, cat, "", kw, KW.get(kw), "India") == seg, f"{name} | {cat}"
