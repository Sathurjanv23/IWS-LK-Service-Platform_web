"""
Multilingual Dataset Generator for Sri Lankan Local & IT Services Platform (IWS.LK).
Generates multilingual (English, Tamil, Sinhala, Singlish/Tanglish) training samples,
fair pricing benchmarks, worker profiles, and review data.
"""

import random
from typing import Dict, List, Tuple
import pandas as pd

# Metadata
DATASET_VERSION = "2.2.0-multilingual-lk"
DATASET_ORIGIN = "IWS.LK Sri Lanka Workforce Benchmark"

SRI_LANKA_DISTRICTS = [
    "Colombo", "Gampaha", "Kalutara", "Kandy", "Matale", "Nuwara Eliya",
    "Galle", "Matara", "Hambantota", "Jaffna", "Kilinochchi", "Mannar",
    "Vavuniya", "Mullaitivu", "Batticaloa", "Ampara", "Trincomalee",
    "Kurunegala", "Puttalam", "Anuradhapura", "Polonnaruwa", "Badulla",
    "Monaragala", "Ratnapura", "Kegalle",
]

CATEGORIES_TAXONOMY = {
    "IT": {
        "subcategories": [
            "Software Development",
            "Web Development",
            "Mobile App Development",
            "IT Support",
            "Networking & WiFi",
            "Database & Cloud",
            "UI/UX Design",
            "Cybersecurity",
            "Other IT Service",
        ],
        "skills": [
            "Software Development",
            "React",
            "FastAPI",
            "Python",
            "JavaScript",
            "Mobile App Development",
            "API Development",
            "Web Development",
            "Database Design",
            "Bug Fixing",
            "IT Support",
            "Networking",
            "UI/UX Design",
            "Cybersecurity",
        ],
        "base_price_lkr": 8000,
        "hourly_rate_lkr": 2500,
        "examples": {
            "en": [
                "Software Engineer needed to develop a custom web application in Colombo.",
                "I need a software engineer to build a React and FastAPI inventory management system within four weeks.",
                "Looking for a full stack web developer to build an e-commerce website.",
                "Need a React and Python developer to build a customer portal API.",
                "Build a mobile application in Flutter for iOS and Android.",
                "FastAPI backend developer required to create microservices and integrate database.",
                "Fix bugs in our React frontend and optimize website performance.",
                "Database developer needed to design PostgreSQL schemas and queries.",
                "Need an IT support technician to configure office Wi-Fi routers and network switches.",
                "Software developer required for business automation system.",
                "Software Engineer",
                "Web Developer needed",
                "React Developer required",
                "Python Developer",
                "Mobile App Developer",
                "Build a website for my retail shop in Kandy.",
            ],
            "ta": [
                "மென்பொருள் பொறியாளர் (Software Engineer) தேவை, இணையதளம் மற்றும் ஆப் உருவாக்க.",
                "React மற்றும் FastAPI மூலம் புதிய இணைய பயன்பாடு உருவாக்க டெவலப்பர் தேவை.",
                "Flutter மொபைல் ஆப் உருவாக்க டெவலப்பர் தேவை.",
                "எங்கள் நிறுவனத்திற்கான புதிய இணையதளம் மற்றும் மென்பொருள் உருவாக்க வேண்டும்.",
                "பைதான் மற்றும் ரியாக்ட் கொண்டு பின்தள ஏபிஐ உருவாக்க வேண்டும்.",
                "அலுவலக வைஃபை மற்றும் நெட்வொர்க் சரிசெய்ய ஐடி டெக்னீசியன் தேவை.",
                "மென்பொருள் பிழைகளை சரிசெய்ய புரோகிராமர் தேவை.",
                "Software Engineer thevai",
                "Web developer thevai",
            ],
            "si": [
                "වෙබ් අඩවියක් සහ මොබයිල් ඇප් එකක් නිර්මාණය කිරීමට මෘදුකාංග ඉංජිනේරුවෙකු (Software Engineer) අවශ්‍යයි.",
                "React සහ FastAPI තාක්ෂණයෙන් ඉන්වෙන්ටරි පද්ධතියක් සෑදීමට ඩෙවලොපර් කෙනෙක් අවශ්‍යයි.",
                "ව්‍යාපාරික වෙබ් අඩවියක් නිර්මාණය කිරීමට වෙබ් ඩෙවලොපර් කෙනෙක් අවශ්‍යයි.",
                "Flutter මගින් මොබයිල් ඇප් එකක් සංවර්ධනය කිරීමට අවශ්‍යයි.",
                "Python සහ React මගින් API නිර්මාණය කිරීමට අවශ්‍යයි.",
                "කාර්යාලයේ වයිෆයි ජාලය සහ රවුටර් සැකසුම් සඳහා IT කාර්මිකයෙකු අවශ්‍යයි.",
                "Software Engineer කෙනෙක් අවශ්‍යයි",
                "Web Developer කෙනෙක් අවශ්‍යයි",
            ],
            "transliterated": [
                "software engineer thevai react python developer venum",
                "react fastapi website build panna software developer venum",
                "mobile app developer thevai flutter react native",
                "web developer thevai e-commerce website build panna",
                "software engineer kenek ona web app ekak hadanna",
                "react fastapi web developer ona colombo wala",
                "office wifi network router configure panna IT person thevai",
            ],
        },
    },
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
                "Fix leaking water pipe in kitchen.",
                "Plumber needed urgently for blocked toilet drain.",
                "Plumber",
                "Pipe leakage repair",
            ],
            "ta": [
                "குளியலறை குழாயில் கடுமையான நீர் கசிவு ஏற்பட்டுள்ளது, உடனடியாக பிளம்பர் தேவை.",
                "சமையலறை சிங்க் அடைப்பு மற்றும் குழாயில் நீர் வரவில்லை.",
                "வாட்டர் டேங்க் வால்வு உடைந்து தண்ணீர் வீணாகிறது.",
                "குளியலறை புதிய குழாய் மற்றும் ஷவர் பிட்டிங் செய்ய வேண்டும்.",
                "வீட்டு பிரதான தண்ணீர் பைப் உடைந்துவிட்டது, அவசரமாக சரிசெய்ய வேண்டும்.",
                "பிளம்பர் தேவை",
            ],
            "si": [
                "නාන කාමරයේ වතුර බටය පුපුරා වතුර කාන්දු වේ. හදිසි ප්ලම්බර් කෙනෙක් අවශ්‍යයි.",
                "කුස්සියේ සින්ක් එක හිරවී වතුර බහින්නේ නැත.",
                "වතුර ටැංකියේ වෑල්ව් එක කැඩී වතුර පිටාර ගලයි.",
                "අලුත් නාන කාමර ෆිටිං සහ ෂවර් සවි කිරීමට අවශ්‍යයි.",
                "ප්ලම්බර් කෙනෙක් අවශ්‍යයි",
            ],
            "transliterated": [
                "bathroom pipe leak aagi fulla water vanthuttu irukku plumber thevai",
                "kitchen sink block aagi water pogala urgent plumbing help",
                "water tank overflow valve broken roof la water leak aaguthu",
                "bath room eke wathura bata leak wenawa plumber kenek ona",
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
                "Repair electrical wiring in office.",
                "Electrician",
            ],
            "ta": [
                "வீட்டு சுவிட்ச் போர்டில் தீப்பொறி பறக்கிறது, மின்சார நிபுணர் தேவை.",
                "மெயின் பிரேக்கர் அடிக்கடி ஆஃப் ஆகிறது, மின் தடை ஏற்பட்டுள்ளது.",
                "சீலிங் ஃபேன் மற்றும் விளக்குகள் மாட்ட எலக்ட்ரீஷியன் தேவை.",
                "முழு வீட்டு வயரிங் பரிசோதனை செய்து புதிய சுவிட்ச் மாற்ற வேண்டும்.",
                "எலக்ட்ரீஷியன் தேவை",
            ],
            "si": [
                "ප්‍රධාන ස්විච් පුවරුවේ ගිනි පුපුරු එයි, විදුලි කාර්මිකයෙකු අවශ්‍යයි.",
                "ප්‍රධාන බ්‍රේකර් එක නිතර ට්‍රිප් වේ, විදුලිය ඇනහිට ඇත.",
                "සිවිලිං ෆෑන් සහ ලයිට් සවි කිරීමට විදුලි කාර්මිකයෙක් අවශ්‍යයි.",
                "විදුලි කාර්මිකයෙක් අවශ්‍යයි",
            ],
            "transliterated": [
                "switch board spark aaguthu electrician urgent ah thevai",
                "main breaker trip aagite irukku power cut aaguthu",
                "ceiling fan maata electrician venum colombo area",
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
                "AC Repair technician",
            ],
            "ta": [
                "ஏசி குளிர்ச்சி தரவில்லை, சூடான காற்று மட்டுமே வருகிறது.",
                "ஏசி உள்ளரங்க யூனிட்டிலிருந்து அறைக்குள் தண்ணீர் சொட்டுகிறது.",
                "ஏசி கேஸ் கசிவு சரிசெய்து புதிய கேஸ் நிரப்ப வேண்டும்.",
                "ஏசி சர்வீஸ் செய்ய டெக்னீசியன் தேவை.",
            ],
            "si": [
                "AC එකෙන් සිසිල් සුළං නොලැබේ, උණුසුම් සුළං පමණක් පැමිණේ.",
                "කාමරය තුළට AC එකෙන් වතුර කාන්දු වේ.",
                "AC ගෑස් කාන්දුව අලුත්වැඩියා කර ගෑස් පිරවිය යුතුය.",
                "AC රෙපෙයාර් කාර්මිකයෙකු අවශ්‍යයි.",
            ],
            "transliterated": [
                "AC cool aagalai gas fill panna technician thevai",
                "indoor AC unit la irunthu room kulla water leak aaguthu",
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
                "Carpenter needed for furniture repair.",
            ],
            "ta": [
                "மரக் கதவு பூட்டு வேலை செய்யவில்லை, தச்சர் உதவி தேவை.",
                "புதிய அலமாரி மற்றும் மேசை பொருத்த ஆசாரி தேவை.",
                "சமையலறை மர அலமாரிகளை சீரமைக்க வேண்டும்.",
                "தச்சர் தேவை",
            ],
            "si": [
                "ප්‍රධාන ලී දොරේ අගුල සිරවී ඇත, වඩුවෙකු අවශ්‍යයි.",
                "අලුත් අල්මාරියක් සහ මේසයක් සවි කිරීමට වඩුවෙක් අවශ්‍යයි.",
                "කුස්සියේ පැන්ට්‍රි කබඩ් අලුත්වැඩියා කළ යුතුය.",
                "වඩුවෙක් අවශ්‍යයි",
            ],
            "transliterated": [
                "door lock jam aagiduchu carpenter thevai urgent",
                "new cupboard assembly panna carpenter venum Jaffna",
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
                "Painter needed to repaint house.",
            ],
            "ta": [
                "வீட்டின் உள்பகுதி சுவர்களுக்கு புதிய பெயிண்ட் பூச ஆட்கள் தேவை.",
                "வெளிப்புற சுவர்களுக்கு மழைக்கு தாங்கும் பெயிண்ட் அடிக்க வேண்டும்.",
                "பெயிண்டர் தேவை",
            ],
            "si": [
                "නිවසේ ඇතුළත බිත්ති සඳහා තීන්ත ආලේප කිරීමට පින්තාරුකරුවන් අවශ්‍යයි.",
                "බාහිර බිත්ති සඳහා වැසි ආරක්ෂිත තීන්ත ආලේප කළ යුතුය.",
                "පින්තාරුකරුවෙකු අවශ්‍යයි",
            ],
            "transliterated": [
                "veedu interior painting panna painter aal thevai",
                "wall putty pottu emulsion paint adikka painter venum",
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
                "Deep clean my house in Colombo.",
                "Sofa shampoo cleaning and fabric stain removal service.",
                "Overhead concrete water tank washing and disinfection.",
                "Move-in cleaning service before new tenants arrive.",
                "Floor buffing and tile scrubbing for commercial office.",
                "House Cleaning service",
            ],
            "ta": [
                "வீடு புதுப்பித்தலுக்கு பின் முழுமையான வீட்டை சுத்தம் செய்ய ஆட்கள் தேவை.",
                "சோஃபா மற்றும் தரைவிரிப்பு ஷாம்பூ வாஷ் செய்ய வேண்டும்.",
                "மேல்நிலை தண்ணீர் தொட்டி சுத்தம் செய்து கிருமி நீக்கம் செய்ய வேண்டும்.",
                "வீடு சுத்தம் செய்யும் சேவை தேவை.",
            ],
            "si": [
                "අලුත්වැඩියාවෙන් පසු සම්පූර්ණ නිවස ගැඹුරින් පිරිසිදු කිරීමට සේවකයන් අවශ්‍යයි.",
                "සෝෆා සහ කාපට් ෂැම්පු කර පිරිසිදු කිරීමේ සේවාව.",
                "ජල ටැංකිය පිරිසිදු කර විෂබීජ නාශක යෙදීම.",
                "නිවස ගැඹුරින් පිරිසිදු කිරීමේ සේවාව.",
            ],
            "transliterated": [
                "full house deep cleaning panna cleaning team thevai",
                "sofa wash and carpet shampoo cleaning Colombo",
                "water tank clean panna aal venum Jaffna",
                "gedara deep clean karanna kattiyak ona",
            ],
        },
    },
    "Education & Tutoring": {
        "subcategories": ["Mathematics Tuition", "Science & Physics", "English & IELTS", "IT & Programming Tuition", "Primary School Tutoring"],
        "skills": ["curriculum planning", "exam preparation", "individual tutoring", "concept explanation", "past paper revision"],
        "base_price_lkr": 2500,
        "hourly_rate_lkr": 1500,
        "examples": {
            "en": [
                "Mathematics tutor required for O/L student in Kandy.",
                "Physics and chemistry tuition teacher needed for Advanced Level.",
                "Spoken English and IELTS preparation individual tutoring.",
                "Python and web programming classes for beginner student.",
                "Primary school Grade 5 scholarship tutor needed.",
                "Maths Tutor",
            ],
            "ta": [
                "க.பொ.த சாதாரண தர கணித பாடம் கற்பிக்க ஆசிரியர் தேவை.",
                "உயர்தர பௌதிகவியல் மற்றும் வேதியியல் பாடம் கற்பிக்க ஆசிரியர்.",
                "ஆங்கிலம் பேச மற்றும் எழுத பயிற்சி ஆசிரியர் தேவை.",
            ],
            "si": [
                "සාමාන්‍ය පෙළ ගණිතය විෂය සඳහා ගුරුවරයෙකු අවශ්‍යයි.",
                "උසස් පෙළ භෞතික විද්‍යාව සඳහා උපකාරක පන්ති ගුරුවරයෙක්.",
                "ඉංග්‍රීසි භාෂාව ඉගැන්වීමට ගුරුවරයෙකු අවශ්‍යයි.",
            ],
            "transliterated": [
                "maths teacher thevai O/L student ku Kandy",
                "A/L physics tuition master venum Jaffna",
            ],
        },
    },
}


def generate_task_classification_dataset(samples_per_category: int = 150) -> pd.DataFrame:
    """
    Generate balanced synthetic multilingual dataset for Task Classification & Entity Extraction.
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

        # Non-cryptographic offline synthetic ML dataset sampling
        for _ in range(samples_per_category):
            lang = random.choices(["en", "ta", "si", "transliterated"], weights=[0.40, 0.25, 0.25, 0.10])[0]  # nosec B311
            examples = cat_data["examples"][lang]
            base_text = random.choice(examples)  # nosec B311

            district = random.choice(SRI_LANKA_DISTRICTS)  # nosec B311
            urgency = random.choices(urgency_choices, weights=urgency_weights)[0]  # nosec B311
            subcat = random.choice(subcats)  # nosec B311

            num_skills = random.randint(1, 3)  # nosec B311
            skills = random.sample(skills_pool, min(num_skills, len(skills_pool)))  # nosec B311

            duration_hours = random.choice([1.0, 1.5, 2.0, 3.0, 4.0, 6.0])  # nosec B311
            urgency_multiplier = 1.0 if urgency == "LOW" else (1.15 if urgency == "MEDIUM" else (1.35 if urgency == "HIGH" else 1.6))
            complexity_factor = random.uniform(0.9, 1.3)  # nosec B311
            
            calculated_price = int((base_price + (duration_hours * hourly_rate)) * urgency_multiplier * complexity_factor)
            calculated_price = round(calculated_price, -2)

            variations = [
                f"{base_text} Location: {district}.",
                f"{base_text} Need assistance in {district} district.",
                f"{base_text}",
                f"{base_text} Estimated budget around Rs. {calculated_price}.",
            ]
            full_text = random.choice(variations)  # nosec B311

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
    df = df.sample(frac=1.0, random_state=42).reset_index(drop=True)
    return df


def generate_worker_profiles(num_workers: int = 80) -> List[Dict]:
    """Generate synthetic worker pool across Sri Lankan districts with realistic skill and trust metrics."""
    random.seed(42)
    first_names = ["Januka", "Kamal", "Nimal", "Sathurjan", "Tharindu", "Dinesh", "Kavinda", "Pravin", "Mohamed", "Kasun", "Suresh", "Rohan"]
    last_names = ["Silva", "Perera", "Fernando", "Vasanthan", "Bandara", "Jayawardena", "Rajapaksha", "Ratnayake", "Iqbal", "Gunasekara"]

    workers = []
    # Non-cryptographic synthetic worker fixture generation
    for i in range(num_workers):
        fn = random.choice(first_names)  # nosec B311
        ln = random.choice(last_names)  # nosec B311
        name = f"{fn} {ln}"
        primary_cat = random.choice(list(CATEGORIES_TAXONOMY.keys()))  # nosec B311
        skills = CATEGORIES_TAXONOMY[primary_cat]["skills"]
        worker_skills = random.sample(skills, min(len(skills), random.randint(2, 4)))  # nosec B311
        district = random.choice(SRI_LANKA_DISTRICTS)  # nosec B311
        
        jobs_completed = random.randint(3, 120)  # nosec B311
        rating = round(random.uniform(4.0, 5.0), 1)  # nosec B311
        on_time_rate = round(random.uniform(0.85, 1.0), 2)  # nosec B311
        completion_rate = round(random.uniform(0.90, 1.0), 2)  # nosec B311
        verified_nic = random.choice([True, True, True, False])  # nosec B311
        verified_cert = random.choice([True, False, True])  # nosec B311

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
            "review_count": random.randint(2, 60),  # nosec B311
            "jobs_completed": jobs_completed,
            "on_time_rate": on_time_rate,
            "completion_rate": completion_rate,
            "trust_score": trust_score,
        })

    return workers
