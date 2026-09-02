"""
Synthetic and Baseline Dataset Generator for Sri Lankan Local Services.
Generates multilingual (English, Tamil, Sinhala, Singlish/Tanglish) training samples,
fair pricing benchmarks, worker profiles, and review data.

IMPORTANT: Clearly labeled as synthetic training/demo dataset for research and baseline modeling.
"""

import random
from typing import Dict, List, Tuple
import pandas as pd

# Metadata
DATASET_VERSION = "2.0.0-synthetic-lk"
DATASET_ORIGIN = "IWS.LK Sri Lanka Workforce Benchmark (Synthetic/Demo)"

SRI_LANKA_DISTRICTS = [
    "Colombo", "Gampaha", "Kalutara", "Kandy", "Matale", "Nuwara Eliya",
    "Galle", "Matara", "Hambantota", "Jaffna", "Kilinochchi", "Mannar",
    "Vavuniya", "Mullaitivu", "Batticaloa", "Ampara", "Trincomalee",
    "Kurunegala", "Puttalam", "Anuradhapura", "Polonnaruwa", "Badulla",
    "Monaragala", "Ratnapura", "Kegalle",
]

CATEGORIES_TAXONOMY = {
    "Plumbing": {
        "subcategories": ["Pipe Leakage", "Bathroom Fitting", "Drain Clog", "Water Tank Repair", "Tap Replacement"],
        "skills": ["pipe fitting", "PVC welding", "drain clearing", "leak detection", "water pump repair"],
        "base_price_lkr": 3500,
        "hourly_rate_lkr": 1500,
        "examples": {
            "en": [
                "Water pipe leaking in the bathroom floor, urgent repair needed in Moratuwa.",
                "Main waterline pipe burst and flooding kitchen area.",
                "Clogged kitchen sink drain and low water pressure in taps.",
                "Need to install new bathroom commode and shower mixer.",
                "Water tank overflow valve broken and leaking on roof.",
            ],
            "ta": [
                "குளியலறை குழாயில் கடுமையான நீர் கசிவு ஏற்பட்டுள்ளது, உடனடியாக பிளம்பர் தேவை.",
                "சமையலறை சிங்க் அடைப்பு மற்றும் குழாயில் நீர் வரவில்லை.",
                "வாட்டர் டேங்க் வால்வு உடைந்து தண்ணீர் வீணாகிறது.",
                "குளியலறை புதிய குழாய் மற்றும் ஷவர் பிட்டிங் செய்ய வேண்டும்.",
                "வீட்டு பிரதான தண்ணீர் பைப் உடைந்துவிட்டது, அவசரமாக சரிசெய்ய வேண்டும்.",
            ],
            "si": [
                "නාන කාමරයේ වතුර බටය පුපුරා වතුර කාන්දු වේ. හදිසි ප්ලම්බර් කෙනෙක් අවශ්‍යයි.",
                "කුස්සියේ සින්ක් එක හිරවී වතුර බහින්නේ නැත.",
                "වතුර ටැංකියේ වෑල්ව් එක කැඩී වතුර පිටාර ගලයි.",
                "අලුත් නාන කාමර ෆිටිං සහ ෂවර් සවි කිරීමට අවශ්‍යයි.",
                "ප්‍රධාන ජල නලය කැඩී ඇත, ඉක්මනින් අලුත්වැඩියා කළ යුතුය.",
            ],
            "transliterated": [
                "bathroom pipe leak aagi fulla water vanthuttu irukku plumber thevai",
                "kitchen sink block aagi water pogala urgent plumbing help",
                "water tank overflow valve broken roof la water leak aaguthu",
                "bath room eke wathura bata leak wenawa plumber kenek ona",
                "sink eka block wela wathura yanne na repair karanna ona",
            ],
        },
    },
    "Electrical": {
        "subcategories": ["Short Circuit", "House Wiring", "Switch Board Repair", "Ceiling Fan Installation", "MCB Trip Fix"],
        "skills": ["wiring", "MCB troubleshooting", "fan installation", "switch replacement", "three phase wiring"],
        "base_price_lkr": 4000,
        "hourly_rate_lkr": 1800,
        "examples": {
            "en": [
                "Main breaker keeps tripping whenever the AC is turned on.",
                "Sparking switchboard in living room, urgent electrician needed.",
                "Need complete house wiring inspection and ceiling fan installation.",
                "Three phase power supply line tripped and half the house has no light.",
                "Install new chandelier and bedroom wall light fixtures.",
            ],
            "ta": [
                "வீட்டு சுவிட்ச் போர்டில் தீப்பொறி பறக்கிறது, மின்சார நிபுணர் தேவை.",
                "மெயின் பிரேக்கர் அடிக்கடி ஆஃப் ஆகிறது, மின் தடை ஏற்பட்டுள்ளது.",
                "சீலிங் ஃபேன் மற்றும் விளக்குகள் மாட்ட எலக்ட்ரீஷியன் தேவை.",
                "முழு வீட்டு வயரிங் பரிசோதனை செய்து புதிய சுவிட்ச் மாற்ற வேண்டும்.",
                "ஏசி போடும் போது மெயின் பியூஸ் போகிறது, அவசர உதவி தேவை.",
            ],
            "si": [
                "ප්‍රධාන ස්විච් පුවරුවේ ගිනි පුපුරු එයි, විදුලි කාර්මිකයෙකු අවශ්‍යයි.",
                "ප්‍රධාන බ්‍රේකර් එක නිතර ට්‍රිප් වේ, විදුලිය ඇනහිට ඇත.",
                "සිවිලිං ෆෑන් සහ ලයිට් සවි කිරීමට විදුලි කාර්මිකයෙක් අවශ්‍යයි.",
                "නිවසේ වයරිං පරීක්ෂා කර අලුත්වැඩියා කළ යුතුය.",
                "AC එක දමන විට විදුලිය විසන්ධි වේ, හදිසි උදව් අවශ්‍යයි.",
            ],
            "transliterated": [
                "switch board spark aaguthu electrician urgent ah thevai",
                "main breaker trip aagite irukku power cut aaguthu",
                "ceiling fan maata electrician venum colombo area",
                "switch board eken sparks enawa electrician kenek ona",
                "main trip switch eka bahi AC on karaddi repair karanna",
            ],
        },
    },
    "AC Repair": {
        "subcategories": ["AC Service", "Gas Leak & Refill", "Not Cooling", "Water Leak from AC", "Compressor Repair"],
        "skills": ["refrigerant refill", "coil cleaning", "compressor diagnostics", "inverter AC repair", "drain cleaning"],
        "base_price_lkr": 4500,
        "hourly_rate_lkr": 2000,
        "examples": {
            "en": [
                "Inverter split AC not cooling properly and blowing warm air.",
                "Water dripping inside the bedroom from the indoor AC unit.",
                "Need routine annual chemical wash and gas level checking.",
                "AC compressor making loud vibrating noise and stopping.",
                "Gas refill and leak test for 12000 BTU Panasonic AC.",
            ],
            "ta": [
                "ஏசி குளிர்ச்சி தரவில்லை, சூடான காற்று மட்டுமே வருகிறது.",
                "ஏசி உள்ளரங்க யூனிட்டிலிருந்து அறைக்குள் தண்ணீர் சொட்டுகிறது.",
                "ஏசி கேஸ் கசிவு சரிசெய்து புதிய கேஸ் நிரப்ப வேண்டும்.",
                "வருடாந்திர ஏசி சர்வீஸ் மற்றும் கெமிக்கல் வாஷ் செய்ய டெக்னீசியன் தேவை.",
                "ஏசி கம்பிரசர் அதிக சத்தம் போட்டு நின்றுவிடுகிறது.",
            ],
            "si": [
                "AC එකෙන් සිසිල් සුළං නොලැබේ, උණුසුම් සුළං පමණක් පැමිණේ.",
                "කාමරය තුළට AC එකෙන් වතුර කාන්දු වේ.",
                "AC ගෑස් කාන්දුව අලුත්වැඩියා කර ගෑස් පිරවිය යුතුය.",
                "වාර්ෂික AC සේවා සහ කෙමිකල් වොෂ් කිරීමට කාර්මිකයෙකු අවශ්‍යයි.",
                "AC කොම්ප්‍රෙසරයෙන් අධික ශබ්දයක් පැමිණ නවතී.",
            ],
            "transliterated": [
                "AC cool aagalai gas fill panna technician thevai",
                "indoor AC unit la irunthu room kulla water leak aaguthu",
                "AC service chemical wash panna aal venum Kandy",
                "AC eka cool wenne na gas danna oni technician kenek",
                "indoor unit eken wathura watenawa repair karanna",
            ],
        },
    },
    "Carpentry": {
        "subcategories": ["Door Repair", "Furniture Assembly", "Cabinet Installation", "Lock Replacement", "Roof Woodwork"],
        "skills": ["wood cutting", "locksmithing", "hinge adjustment", "polishing", "cabinet making"],
        "base_price_lkr": 4000,
        "hourly_rate_lkr": 1600,
        "examples": {
            "en": [
                "Main wooden door jammed and lock not turning properly.",
                "Assembling flat pack wardrobe and TV cabinet from Damro.",
                "Custom kitchen pantry cupboards hinge alignment and repair.",
                "Wooden window frame swollen due to rain and unable to close.",
                "Teak dining table restoration and polyurethane polishing.",
            ],
            "ta": [
                "மரக் கதவு பூட்டு வேலை செய்யவில்லை, தச்சர் உதவி தேவை.",
                "புதிய அலமாரி மற்றும் மேசை பொருத்த ஆசாரி தேவை.",
                "சமையலறை மர அலமாரிகளை சீரமைக்க வேண்டும்.",
                "மழையினால் மர ஜன்னல் அடைக்க முடியவில்லை, செப்பனிட வேண்டும்.",
                "தேக்கு மர மேசைக்கு வார்னிஷ் பூச தச்சர் தேவை.",
            ],
            "si": [
                "ප්‍රධාන ලී දොරේ අගුල සිරවී ඇත, වඩුවෙකු අවශ්‍යයි.",
                "අලුත් අල්මාරියක් සහ මේසයක් සවි කිරීමට වඩුවෙක් අවශ්‍යයි.",
                "කුස්සියේ පැන්ට්‍රි කබඩ් අලුත්වැඩියා කළ යුතුය.",
                "වැස්ස නිසා ලී ජනේලය වැසීමට නොහැක.",
                "තේක්ක කෑම මේසයට පොලිෂ් කිරීමට වඩුවෙකු අවශ්‍යයි.",
            ],
            "transliterated": [
                "door lock jam aagiduchu carpenter thevai urgent",
                "new cupboard assembly panna carpenter venum Jaffna",
                "kitchen pantry cupboard repair panna aasari thevai",
                "dora lock eka wada na waduwek ona repair karanna",
                "aluth almariyak assemble karanna carpenter kenek ona",
            ],
        },
    },
    "Painting": {
        "subcategories": ["Interior Painting", "Exterior Weatherproof", "Wall Putty & Primer", "Waterproofing", "Wood Varnish"],
        "skills": ["roller painting", "wall preparation", "weather shield application", "color matching", "crack filling"],
        "base_price_lkr": 5000,
        "hourly_rate_lkr": 1400,
        "examples": {
            "en": [
                "Interior 3-bedroom house emulsion painting and wall putty filling.",
                "Exterior wall weatherproof painting before monsoon rains.",
                "Roof leak waterproofing membrane coat application.",
                "Single room feature wall painting and surface smoothing.",
                "Balcony railing anti-corrosion primer and black gloss painting.",
            ],
            "ta": [
                "வீட்டின் உள்பகுதி சுவர்களுக்கு புதிய பெயிண்ட் பூச ஆட்கள் தேவை.",
                "வெளிப்புற சுவர்களுக்கு மழைக்கு தாங்கும் பெயிண்ட் அடிக்க வேண்டும்.",
                "சுவர் வெடிப்புகளை பூட்டி கொண்டு அடைத்து பெயிண்ட் செய்ய வேண்டும்.",
                "வீட்டு மாடி மற்றும் கூரை நீர் கசிவு தடுப்பு பெயிண்டிங்.",
                "பால்கனி கிரில்களுக்கு துருப்பிடிக்காத பெயிண்ட் பூச வேண்டும்.",
            ],
            "si": [
                "නිවසේ ඇතුළත බිත්ති සඳහා තීන්ත ආලේප කිරීමට පින්තාරුකරුවන් අවශ්‍යයි.",
                "බාහිර බිත්ති සඳහා වැසි ආරක්ෂිත තීන්ත ආලේප කළ යුතුය.",
                "බිත්ති පැලුම් පුටි දමා සකස් කර තීන්ත ආලේප කිරීම.",
                "වහලයේ ජල කාන්දු වැළැක්වීමේ ආලේපන යෙදීම.",
                "බැල්කනියේ යකඩ ග්‍රිල් සඳහා තීන්ත ආලේප කිරීම.",
            ],
            "transliterated": [
                "veedu interior painting panna painter aal thevai",
                "wall putty pottu emulsion paint adikka painter venum",
                "outside wall rain proof painting panna team thevai",
                "gedara paint karanna paintersla ona colombo wala",
                "wall eke cracks putty dala paint karanna ona",
            ],
        },
    },
    "Cleaning": {
        "subcategories": ["Deep House Cleaning", "Sofa & Carpet Shampooing", "Post-Construction Cleaning", "Water Tank Cleaning", "Office Janitorial"],
        "skills": ["deep scrubbing", "carpet vacuuming", "high-pressure wash", "sanitization", "window cleaning"],
        "base_price_lkr": 3500,
        "hourly_rate_lkr": 1200,
        "examples": {
            "en": [
                "Complete deep cleaning for 2-storey house after renovation.",
                "Sofa shampoo cleaning and fabric stain removal service.",
                "Overhead concrete water tank washing and disinfection.",
                "Move-in cleaning service before new tenants arrive.",
                "Floor buffing and tile scrubbing for commercial office.",
            ],
            "ta": [
                "வீடு புதுப்பித்தலுக்கு பின் முழுமையான வீட்டை சுத்தம் செய்ய ஆட்கள் தேவை.",
                "சோஃபா மற்றும் தரைவிரிப்பு ஷாம்பூ வாஷ் செய்ய வேண்டும்.",
                "மேல்நிலை தண்ணீர் தொட்டி சுத்தம் செய்து கிருமி நீக்கம் செய்ய வேண்டும்.",
                "புதிய வீட்டுக்கு குடிபுக முன் முழு வீட்டை கழுவி சுத்தம் செய்தல்.",
                "டைல்ஸ் தரை மற்றும் பாத்ரூம் டீப் கிளீனிங் செய்ய வேண்டும்.",
            ],
            "si": [
                "අලුත්වැඩියාවෙන් පසු සම්පූර්ණ නිවස ගැඹුරින් පිරිසිදු කිරීමට සේවකයන් අවශ්‍යයි.",
                "සෝෆා සහ කාපට් ෂැම්පු කර පිරිසිදු කිරීමේ සේවාව.",
                "ජල ටැංකිය පිරිසිදු කර විෂබීජ නාශක යෙදීම.",
                "අලුත් නිවසකට පදිංචියට යාමට පෙර සම්පූර්ණ පිරිසිදු කිරීම.",
                "ටයිල් බිම සහ නාන කාමර ගැඹුරින් පිරිසිදු කිරීම.",
            ],
            "transliterated": [
                "full house deep cleaning panna cleaning team thevai",
                "sofa wash and carpet shampoo cleaning Colombo",
                "water tank clean panna aal venum Jaffna",
                "gedara deep clean karanna kattiyak ona",
                "sofa eka shampoo wash karala clean karanna ona",
            ],
        },
    },
    "IT Support": {
        "subcategories": ["Laptop Hardware Repair", "WiFi & Router Setup", "Windows / OS Reinstall", "Data Recovery", "CCTV Installation"],
        "skills": ["laptop repair", "networking", "OS troubleshooting", "CCTV configuration", "virus removal"],
        "base_price_lkr": 3000,
        "hourly_rate_lkr": 1800,
        "examples": {
            "en": [
                "Laptop screen cracked and requires display panel replacement.",
                "Office Wi-Fi network unstable and router configuration needed.",
                "Windows 11 boot loop error and blue screen of death recovery.",
                "Install 4-camera Hikvision CCTV system with mobile app access.",
                "Desktop PC not powering on, possible power supply failure.",
            ],
            "ta": [
                "லேப்டாப் திரை உடைந்துவிட்டது, புதிய டிஸ்பிளே பொருத்த வேண்டும்.",
                "வைஃபை ரூட்டர் அடிக்கடி தடைபடுகிறது, நெட்வொர்க் சரிசெய்ய வேண்டும்.",
                "கணினி விண்டோஸ் ஆன் ஆகவில்லை, டேட்டா ரெக்கவரி செய்ய வேண்டும்.",
                "வீட்டுக்கு 4 சிசிடிவி கேமராக்கள் பொருத்தி மொபைலில் பார்க்க செட் செய்தல்.",
                "கம்ப்யூட்டர் பவர் ஆன் ஆகவில்லை, பவர் சப்ளை பழுதுபார்க்க வேண்டும்.",
            ],
            "si": [
                "ලැප්ටොප් තිරය කැඩී ඇත, අලුත් ඩිස්ප්ලේ එකක් සවි කළ යුතුය.",
                "කාර්යාලයේ වයිෆයි ජාලය අස්ථායී වේ, රවුටර් සැකසුම් අවශ්‍යයි.",
                "වින්ඩෝස් පරිගණකය ක්‍රියා විරහිත වී ඇත, දත්ත නැවත ලබා ගැනීම.",
                "නිවසට සීසීටීවී කැමරා 4ක් සවි කර මොබයිල් ඇප් එකට සම්බන්ධ කිරීම.",
                "පරිගණකය ක්‍රියාත්මක නොවේ, බල සැපයුම පරීක්ෂා කළ යුතුය.",
            ],
            "transliterated": [
                "laptop display broken new screen replace panna technician venum",
                "wifi router configure panna IT technician thevai",
                "windows crash aagiduchu format panni OS install pannanum",
                "laptop screen eka binda replace karanna technician kenek ona",
                "wifi connection issue router configure karanna ona",
            ],
        },
    },
}


def generate_task_classification_dataset(samples_per_category: int = 150) -> pd.DataFrame:
    """
    Generate synthetic multilingual dataset for Task Classification & Entity Extraction.
    Includes text, language, category, subcategory, urgency, required_skills, district, and estimated budget.
    """
    random.seed(42)
    rows = []

    urgency_choices = ["LOW", "MEDIUM", "HIGH", "EMERGENCY"]
    urgency_weights = [0.2, 0.4, 0.3, 0.1]

    for cat_name, cat_data in CATEGORIES_TAXONOMY.items():
        subcats = cat_data["subcategories"]
        skills_pool = cat_data["skills"]
        base_price = cat_data["base_price_lkr"]
        hourly_rate = cat_data["hourly_rate_lkr"]

        for _ in range(samples_per_category):
            lang = random.choices(["en", "ta", "si", "transliterated"], weights=[0.35, 0.25, 0.25, 0.15])[0]
            examples = cat_data["examples"][lang]
            base_text = random.choice(examples)

            district = random.choice(SRI_LANKA_DISTRICTS)
            urgency = random.choices(urgency_choices, weights=urgency_weights)[0]
            subcat = random.choice(subcats)

            num_skills = random.randint(1, 3)
            skills = random.sample(skills_pool, min(num_skills, len(skills_pool)))

            # Realistic duration & price calculation
            duration_hours = random.choice([1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0])
            urgency_multiplier = 1.0 if urgency == "LOW" else (1.15 if urgency == "MEDIUM" else (1.35 if urgency == "HIGH" else 1.6))
            complexity_factor = random.uniform(0.9, 1.3)
            
            calculated_price = int((base_price + (duration_hours * hourly_rate)) * urgency_multiplier * complexity_factor)
            # Round to nearest 100 LKR
            calculated_price = round(calculated_price, -2)

            # Enrich text variation
            variations = [
                f"{base_text} Location: {district}.",
                f"{base_text} Need assistance in {district} district as soon as possible.",
                f"{base_text}",
                f"{base_text} Estimated budget around Rs. {calculated_price}.",
            ]
            full_text = random.choice(variations)

            rows.append({
                "text": full_text,
                "language": lang,
                "category": cat_name,
                "subcategory": subcat,
                "urgency": urgency,
                "required_skills": ", ".join(skills),
                "district": district,
                "duration_hours": duration_hours,
                "price_lkr": calculated_price,
            })

    df = pd.DataFrame(rows)
    # Shuffle
    df = df.sample(frac=1.0, random_state=42).reset_index(drop=True)
    return df


def generate_worker_profiles(num_workers: int = 80) -> List[Dict]:
    """Generate synthetic worker pool across Sri Lankan districts with realistic skill and trust metrics."""
    random.seed(42)
    first_names = ["Januka", "Kamal", "Nimal", "Sathurjan", "Tharindu", "Dinesh", "Kavinda", "Pravin", "Mohamed", "Kasun", "Suresh", "Rohan"]
    last_names = ["Silva", "Perera", "Fernando", "Vasanthan", "Bandara", "Jayawardena", "Rajapaksha", "Ratnayake", "Iqbal", "Gunasekara"]

    workers = []
    for i in range(num_workers):
        fn = random.choice(first_names)
        ln = random.choice(last_names)
        name = f"{fn} {ln}"
        primary_cat = random.choice(list(CATEGORIES_TAXONOMY.keys()))
        skills = CATEGORIES_TAXONOMY[primary_cat]["skills"]
        worker_skills = random.sample(skills, min(len(skills), random.randint(2, 4)))
        district = random.choice(SRI_LANKA_DISTRICTS)
        
        jobs_completed = random.randint(3, 120)
        rating = round(random.uniform(4.0, 5.0), 1)
        on_time_rate = round(random.uniform(0.85, 1.0), 2)
        completion_rate = round(random.uniform(0.90, 1.0), 2)
        verified_nic = random.choice([True, True, True, False])
        verified_cert = random.choice([True, False, True])

        # Trust score calculation (0-100)
        trust_score = int(
            (25 if verified_nic else 10) +
            (15 if verified_cert else 5) +
            (completion_rate * 25) +
            (on_time_rate * 20) +
            ((rating / 5.0) * 15)
        )
        trust_score = max(30, min(100, trust_score))

        workers.append({
            "worker_id": f"wrk_{1000 + i}",
            "name": name,
            "category": primary_cat,
            "skills": worker_skills,
            "district": district,
            "rating": rating,
            "review_count": random.randint(2, 60),
            "jobs_completed": jobs_completed,
            "on_time_rate": on_time_rate,
            "completion_rate": completion_rate,
            "trust_score": trust_score,
            "verified_nic": verified_nic,
            "verified_cert": verified_cert,
            "hourly_rate_lkr": CATEGORIES_TAXONOMY[primary_cat]["hourly_rate_lkr"] + random.randint(-200, 400),
            "availability": random.choice([True, True, True, False]),
        })

    return workers
