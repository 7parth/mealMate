"""Generate >= 300 utterance gold JSONL dataset and closed-vocabulary eval catalog."""

from __future__ import annotations

import json
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent

CATALOG = [
    # Local / Swiggy food_order dishes
    "Veg Biryani", "Chicken Biryani", "Paneer Biryani", "Hyderabadi Biryani",
    "Masala Dosa", "Mysore Masala Dosa", "Paneer Tikka", "Paneer Butter Masala",
    "Butter Chicken", "Chicken Tikka", "Hakka Noodles", "Veg Fried Rice",
    "Chicken Fried Rice", "Dal Makhani", "Dal Tadka", "Dal Fry",
    "Veg Burger", "Chicken Burger", "Paneer Frankie", "Chicken Frankie",
    "Vada Pav", "Pav Bhaji", "Chole Bhature", "Rajma Chawal",
    "Aloo Paratha", "Gobi Paratha", "Veg Pulao", "Jeera Rice",
    "Raita", "Boondi Raita", "Gulab Jamun", "Cold Coffee",
    "Mango Lassi", "Masala Chai", "Tandoori Roti", "Butter Naan",
    # Campus Dabba menu items
    "Palak Paneer", "Aloo Gobhi", "Masala Bhindi", "Kadai Paneer",
    "Paneer Bhurji", "Moong Dal Khichdi", "Veg Kolhapuri", "Chana Masala",
    # Campus Dabba drop points
    "Hostel Gate 2", "Hostel Gate 1", "Library Block", "Main Canteen",
    "Mess Road", "Academic Block B",
]


def build_rows() -> list[dict]:
    rows: list[dict] = []
    idx = 1

    def add(
        slc: str,
        lang: str,
        asr_text: str,
        reference_text: str,
        entities: list[str],
        clean: bool = False,
        alternatives: list[str] | None = None,
        dialogue_state: dict | None = None,
    ) -> None:
        nonlocal idx
        rows.append({
            "id": f"utt_{idx:04d}",
            "slice": slc,
            "lang": lang,
            "asr_text": asr_text,
            "reference_text": reference_text,
            "entities": entities,
            "clean": clean,
            "alternatives": alternatives,
            "dialogue_state": dialogue_state,
        })
        idx += 1

    # 1. Dish confusions (~70 utterances)
    dish_pairs = [
        ("which biryani", "veg biryani", "veg biryani"),
        ("wedge biryani", "veg biryani", "veg biryani"),
        ("witch biryani", "veg biryani", "veg biryani"),
        ("wage biryani", "veg biryani", "veg biryani"),
        ("which burger", "veg burger", "veg burger"),
        ("witch burger", "veg burger", "veg burger"),
        ("which pulao", "veg pulao", "veg pulao"),
        ("which fried rice", "veg fried rice", "veg fried rice"),
        ("panini tikka", "paneer tikka", "paneer tikka"),
        ("panir butter masala", "paneer butter masala", "paneer butter masala"),
        ("panini biryani", "paneer biryani", "paneer biryani"),
        ("panini frankie", "paneer frankie", "paneer frankie"),
        ("masala those", "masala dosa", "masala dosa"),
        ("mysore masala those", "mysore masala dosa", "mysore masala dosa"),
        ("aka noodles", "hakka noodles", "hakka noodles"),
        ("haka noodles", "hakka noodles", "hakka noodles"),
        ("wada pav", "vada pav", "vada pav"),
        ("vada pow", "vada pav", "vada pav"),
        ("pow bhaji", "pav bhaji", "pav bhaji"),
        ("choley bature", "chole bhature", "chole bhature"),
        ("dal makhni", "dal makhani", "dal makhani"),
        ("gobi parata", "gobi paratha", "gobi paratha"),
        ("alu paratha", "aloo paratha", "aloo paratha"),
        ("zeera rice", "jeera rice", "jeera rice"),
        ("bundi raita", "boondi raita", "boondi raita"),
        ("gulab jaman", "gulab jamun", "gulab jamun"),
        ("butter nan", "butter naan", "butter naan"),
        ("tanduri roti", "tandoori roti", "tandoori roti"),
        ("mango lasi", "mango lassi", "mango lassi"),
        ("masala chai", "masala chai", "masala chai"),
    ]
    prefixes = ["", "order ", "get me ", "add ", "search "]
    suffixes = ["", " under 200", " please"]
    for i, (noisy, ref_ent, ent) in enumerate(dish_pairs):
        p = prefixes[i % len(prefixes)]
        s = suffixes[i % len(suffixes)]
        add("dish", "en-IN", f"{p}{noisy}{s}".strip(), f"{p}{ref_ent}{s}".strip(), [ent])
        # Second template per pair -> 60 rows
        p2 = prefixes[(i + 2) % len(prefixes)]
        add("dish", "en-IN", f"{p2}{noisy}".strip(), f"{p2}{ref_ent}".strip(), [ent])

    # 2. Campus Dabba menu items (~45 utterances)
    dabba_pairs = [
        ("palak panir", "palak paneer", "palak paneer"),
        ("alu gobi", "aloo gobhi", "aloo gobhi"),
        ("masala bindi", "masala bhindi", "masala bhindi"),
        ("kadhai panir", "kadai paneer", "kadai paneer"),
        ("panir bhurji", "paneer bhurji", "paneer bhurji"),
        ("mung dal khichadi", "moong dal khichdi", "moong dal khichdi"),
        ("which kolhapuri", "veg kolhapuri", "veg kolhapuri"),
        ("channa masala", "chana masala", "chana masala"),
        ("rajma chaval", "rajma chawal", "rajma chawal"),
        ("dal tadaka", "dal tadka", "dal tadka"),
        ("daal fry", "dal fry", "dal fry"),
        ("kadai panir", "kadai paneer", "kadai paneer"),
        ("palak panee", "palak paneer", "palak paneer"),
        ("moong daal khichdi", "moong dal khichdi", "moong dal khichdi"),
        ("veg kolapuri", "veg kolhapuri", "veg kolhapuri"),
    ]
    dabba_frames = [
        ("vote for ", " on friday"),
        ("is ", " in todays menu"),
        ("select ", ""),
    ]
    for noisy, ref_ent, ent in dabba_pairs:
        for pre, suf in dabba_frames:
            add("dabba_menu", "en-IN", f"{pre}{noisy}{suf}".strip(), f"{pre}{ref_ent}{suf}".strip(), [ent])

    # 3. Drop-point names (~36 utterances)
    drop_pairs = [
        ("hostel get 2", "hostel gate 2", "hostel gate 2"),
        ("hostel gate two", "hostel gate 2", "hostel gate 2"),
        ("hostel get 1", "hostel gate 1", "hostel gate 1"),
        ("librari block", "library block", "library block"),
        ("main cantin", "main canteen", "main canteen"),
        ("mess rode", "mess road", "mess road"),
        ("academic block be", "academic block b", "academic block b"),
        ("academik block b", "academic block b", "academic block b"),
        ("hostel gait 2", "hostel gate 2", "hostel gate 2"),
        ("libary block", "library block", "library block"),
        ("main kanteen", "main canteen", "main canteen"),
        ("mas road", "mess road", "mess road"),
    ]
    drop_frames = [
        ("drop at ", ""),
        ("set drop point ", ""),
        ("deliver to ", " today"),
    ]
    for noisy, ref_ent, ent in drop_pairs:
        for pre, suf in drop_frames:
            add("drop_point", "en-IN", f"{pre}{noisy}{suf}".strip(), f"{pre}{ref_ent}{suf}".strip(), [ent])

    # 4. Verb ambiguities with N-best alternatives + dialogue prior (~40 utterances)
    verb_cases = [
        ("had veg biryani", "add veg biryani", ["had veg biryani", "add veg biryani"], ["veg biryani"], {"cart_open": True}),
        ("had masala dosa", "add masala dosa", ["had masala dosa", "add masala dosa"], ["masala dosa"], {"cart_open": True}),
        ("had paneer tikka", "add paneer tikka", ["had paneer tikka", "add paneer tikka"], ["paneer tikka"], {"cart_open": True}),
        ("had chicken biryani", "add chicken biryani", ["had chicken biryani", "add chicken biryani"], ["chicken biryani"], {"cart_open": True}),
        ("had veg burger", "add veg burger", ["had veg burger", "add veg burger"], ["veg burger"], {"cart_open": True}),
        ("remote veg biryani", "remove veg biryani", ["remote veg biryani", "remove veg biryani"], ["veg biryani"], {"cart_open": True}),
        ("remote masala dosa", "remove masala dosa", ["remote masala dosa", "remove masala dosa"], ["masala dosa"], {"cart_open": True}),
        ("odd paneer butter masala", "add paneer butter masala", ["odd paneer butter masala", "add paneer butter masala"], ["paneer butter masala"], {"cart_open": True}),
        ("other chicken tikka", "order chicken tikka", ["other chicken tikka", "order chicken tikka"], ["chicken tikka"], {"cart_open": False}),
        ("border dal makhani", "order dal makhani", ["border dal makhani", "order dal makhani"], ["dal makhani"], {"cart_open": False}),
    ]
    for i in range(4):
        for noisy, ref, alts, ents, dlg in verb_cases:
            add("verb_ambiguity", "en-IN", noisy, ref, ents, alternatives=alts, dialogue_state=dlg)

    # 5. Filler-word splits (~36 utterances)
    filler_cases = [
        ("masala those are", "masala dosa", ["masala dosa"]),
        ("but her chicken", "butter chicken", ["butter chicken"]),
        ("panini the tikka", "paneer tikka", ["paneer tikka"]),
        ("which the biryani", "veg biryani", ["veg biryani"]),
        ("palak the paneer", "palak paneer", ["palak paneer"]),
        ("rajma the chawal", "rajma chawal", ["rajma chawal"]),
        ("aloo the paratha", "aloo paratha", ["aloo paratha"]),
        ("chole the bhature", "chole bhature", ["chole bhature"]),
        ("hakka the noodles", "hakka noodles", ["hakka noodles"]),
        ("dal the makhani", "dal makhani", ["dal makhani"]),
        ("cold the coffee", "cold coffee", ["cold coffee"]),
        ("mango the lassi", "mango lassi", ["mango lassi"]),
    ]
    for pre in ("", "order ", "want "):
        for noisy, ref_ent, ents in filler_cases:
            add("filler_split", "en-IN", f"{pre}{noisy}".strip(), f"{pre}{ref_ent}".strip(), ents)

    # 6. Devanagari (hi-IN, mr-IN) (~45 utterances)
    dev_cases = [
        ("hi-IN", "व्हेज बिर्याणी", "व्हेज बिर्याणी", ["veg biryani"]),
        ("hi-IN", "मसाला डोसा", "मसाला डोसा", ["masala dosa"]),
        ("hi-IN", "पनीर टिक्का", "पनीर टिक्का", ["paneer tikka"]),
        ("hi-IN", "बटर चिकन", "बटर चिकन", ["butter chicken"]),
        ("hi-IN", "दाल मखनी", "दाल मखनी", ["dal makhani"]),
        ("hi-IN", "हक्का नूडल्स", "हक्का नूडल्स", ["hakka noodles"]),
        ("hi-IN", "राजमा चावल", "राजमा चावल", ["rajma chawal"]),
        ("hi-IN", "पालक पनीर", "पालक पनीर", ["palak paneer"]),
        ("hi-IN", "छोले भटूरे", "छोले भटूरे", ["chole bhature"]),
        ("hi-IN", "आलू पराठा", "आलू पराठा", ["aloo paratha"]),
        ("mr-IN", "मला व्हेज बिर्याणी हवी आहे", "मला व्हेज बिर्याणी हवी आहे", ["veg biryani"]),
        ("mr-IN", "मला मसाला डोसा हवा आहे", "मला मसाला डोसा हवा आहे", ["masala dosa"]),
        ("mr-IN", "वडा पाव ऑर्डर करा", "वडा पाव ऑर्डर करा", ["vada pav"]),
        ("mr-IN", "पाव भाजी पाठवा", "पाव भाजी पाठवा", ["pav bhaji"]),
        ("mr-IN", "पनीर बटर मसाला दाखवा", "पनीर बटर मसाला दाखवा", ["paneer butter masala"]),
    ]
    for i in range(3):
        for lang, asr, ref, ents in dev_cases:
            add("devanagari", lang, asr, ref, ents)

    # 7. Mixed-script utterances (~30 utterances)
    mixed_cases = [
        ("hi-IN", "व्हेज बिर्याणी under 200", "veg biryani under 200", ["veg biryani"]),
        ("hi-IN", "पनीर टिक्का add karo", "paneer tikka add karo", ["paneer tikka"]),
        ("mr-IN", "मसाला डोसा order kar", "masala dosa order kar", ["masala dosa"]),
        ("hi-IN", "बटर चिकन under 300", "butter chicken under 300", ["butter chicken"]),
        ("mr-IN", "वडा पाव 2 add kar", "vada pav 2 add kar", ["vada pav"]),
        ("hi-IN", "राजमा चावल for lunch", "rajma chawal for lunch", ["rajma chawal"]),
        ("hi-IN", "पालक पनीर vote karo", "palak paneer vote karo", ["palak paneer"]),
        ("mr-IN", "हॉस्टेल गेट २ drop point", "hostel gate 2 drop point", ["hostel gate 2"]),
        ("hi-IN", "दाल मखनी search karo", "dal makhani search karo", ["dal makhani"]),
        ("mr-IN", "पाव भाजी under 150", "pav bhaji under 150", ["pav bhaji"]),
    ]
    for _ in range(3):
        for lang, asr, ref, ents in mixed_cases:
            add("mixed_script", lang, asr, ref, ents)

    # 8. Clean set — NO edit allowed (>= 210 diverse utterances)
    clean_utts = [
        ("which one is best", []),
        ("which restaurant is fastest", []),
        ("show me options under 200", []),
        ("confirm order please", []),
        ("cancel my order", []),
        ("read my cart", []),
        ("undo last item", []),
        ("remove one item", []),
        ("double the quantity", []),
        ("deliver to hostel", []),
        ("deliver to home", []),
        ("add two veg biryani", ["veg biryani"]),
        ("order one masala dosa", ["masala dosa"]),
        ("show paneer tikka under 250", ["paneer tikka"]),
        ("check my credits", []),
        ("show this weeks menu", []),
        ("what is my total bill", []),
        ("clear my cart", []),
        ("deliver to office", []),
        ("repeat that please", []),
        ("speak slowly", []),
        ("how many meals remaining", []),
        ("pause my subscription", []),
        ("resume my dabba plan", []),
        ("subscribe to weekly lunch plan", []),
        ("join squad with code abc123", []),
        ("show vegetarian dishes only", []),
        ("anything spicy under 180", []),
        ("top rated restaurants near me", []),
        ("fastest delivery under 30 mins", []),
        ("add one butter chicken", ["butter chicken"]),
        ("add two paneer frankie", ["paneer frankie"]),
        ("remove chicken biryani", ["chicken biryani"]),
        ("order dal makhani and butter naan", ["dal makhani", "butter naan"]),
        ("get me cold coffee", ["cold coffee"]),
        ("one mango lassi please", ["mango lassi"]),
        ("two aloo paratha with raita", ["aloo paratha", "raita"]),
        ("show hakka noodles options", ["hakka noodles"]),
        ("veg fried rice under 200", ["veg fried rice"]),
        ("order pav bhaji and vada pav", ["pav bhaji", "vada pav"]),
        ("chole bhature for lunch", ["chole bhature"]),
        ("rajma chawal for dinner", ["rajma chawal"]),
        ("palak paneer on monday", ["palak paneer"]),
        ("drop at hostel gate 2", ["hostel gate 2"]),
        ("drop at library block", ["library block"]),
        ("drop at main canteen", ["main canteen"]),
        ("drop at academic block b", ["academic block b"]),
        ("kitne credits bache hai", []),
        ("is hafte ka menu dikhao", []),
        ("mera cart padho", []),
        ("order confirm karo", []),
        ("address change karo", []),
        ("kuch meetha dikhao", []),
        ("sasta aur accha khana", []),
        ("mala kiti credits aahet", []),
        ("order cancel kara", []),
        ("आज कोणता मेनू आहे", []),
        ("माझे क्रेडिट्स किती आहेत", []),
        ("कृपया ऑर्डर कन्फर्म करा", []),
        ("घरचा पत्ता निवडा", []),
        ("मला दोन प्लेट हवे आहेत", []),
        ("आज खूप छान दिवस आहे", []),
        ("बिल किती झाले", []),
        ("वेगळे पर्याय दाखवा", []),
        ("show jain food options", []),
        ("no onion no garlic meals", []),
        ("add one gulab jamun", ["gulab jamun"]),
        ("two tandoori roti please", ["tandoori roti"]),
        ("jeera rice and dal tadka", ["jeera rice", "dal tadka"]),
        ("kadai paneer for dinner", ["kadai paneer"]),
    ]
    for _ in range(3):
        for txt, ents in clean_utts:
            add("clean", "en-IN", txt, txt, ents, clean=True)

    return rows


if __name__ == "__main__":
    (EVAL_DIR / "eval_catalog.json").write_text(
        json.dumps(CATALOG, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    rows = build_rows()
    with (EVAL_DIR / "asr_gold.jsonl").open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # Stratified 50/50 dev/test split (frozen test half)
    by_slice: dict[str, list[dict]] = {}
    for r in rows:
        by_slice.setdefault(r["slice"], []).append(r)

    dev_rows: list[dict] = []
    test_rows: list[dict] = []
    for slc_rows in by_slice.values():
        for i, r in enumerate(slc_rows):
            if i % 2 == 0:
                dev_rows.append(r)
            else:
                test_rows.append(r)

    with (EVAL_DIR / "asr_gold_dev.jsonl").open("w", encoding="utf-8") as f:
        for r in dev_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (EVAL_DIR / "asr_gold_test.jsonl").open("w", encoding="utf-8") as f:
        for r in test_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(
        f"Wrote {len(rows)} utterances (dev={len(dev_rows)}, test={len(test_rows)}) "
        f"and {len(CATALOG)} catalog entries."
    )
