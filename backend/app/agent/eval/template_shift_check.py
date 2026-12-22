"""Template-shift check: 50 unseen sentence patterns never used in generate_gold.py."""

from __future__ import annotations

from app.agent.asr_corrector import CatalogPhoneticIndex
from app.agent.eval.runner import evaluate_corrector, format_markdown_report, load_eval_catalog


def build_template_shift_rows() -> list[dict]:
    samples = [
        ("dish", "hey can i get which biryani delivered asap", "hey can i get veg biryani delivered asap", ["veg biryani"], False),
        ("dish", "bhai panini tikka bhejo jaldi", "bhai paneer tikka bhejo jaldi", ["paneer tikka"], False),
        ("dish", "i feel like eating masala those tonight", "i feel like eating masala dosa tonight", ["masala dosa"], False),
        ("dish", "ek plate aka noodles lagao na", "ek plate hakka noodles lagao na", ["hakka noodles"], False),
        ("dish", "could you send wada pav to my room", "could you send vada pav to my room", ["vada pav"], False),
        ("dish", "craving pow bhaji right now", "craving pav bhaji right now", ["pav bhaji"], False),
        ("dish", "pack choley bature for two people", "pack chole bhature for two people", ["chole bhature"], False),
        ("dish", "bring me dal makhni with butter nan", "bring me dal makhani with butter naan", ["dal makhani", "butter naan"], False),
        ("dish", "want gobi parata and mango lasi", "want gobi paratha and mango lassi", ["gobi paratha", "mango lassi"], False),
        ("dish", "can we have wedge biryani for dinner", "can we have veg biryani for dinner", ["veg biryani"], False),
        ("dish", "send witch burger to block a", "send veg burger to block a", ["veg burger"], False),
        ("dish", "i want to try panir butter masala today", "i want to try paneer butter masala today", ["paneer butter masala"], False),
        ("dish", "make it two tanduri roti", "make it two tandoori roti", ["tandoori roti"], False),
        ("dish", "do you have gulab jaman in dessert", "do you have gulab jamun in dessert", ["gulab jamun"], False),
        ("dish", "lets order zeera rice tonight", "lets order jeera rice tonight", ["jeera rice"], False),
        ("dabba_menu", "put palak panir in my friday dabba", "put palak paneer in my friday dabba", ["palak paneer"], False),
        ("dabba_menu", "switch tuesday meal to alu gobi", "switch tuesday meal to aloo gobhi", ["aloo gobhi"], False),
        ("dabba_menu", "do they serve masala bindi tomorrow", "do they serve masala bhindi tomorrow", ["masala bhindi"], False),
        ("dabba_menu", "i prefer kadai panir over dal", "i prefer kadai paneer over dal", ["kadai paneer"], False),
        ("dabba_menu", "skip mung dal khichadi this week", "skip moong dal khichdi this week", ["moong dal khichdi"], False),
        ("dabba_menu", "book which kolhapuri for lunch", "book veg kolhapuri for lunch", ["veg kolhapuri"], False),
        ("dabba_menu", "extra channa masala please", "extra chana masala please", ["chana masala"], False),
        ("dabba_menu", "looking for rajma chaval combo", "looking for rajma chawal combo", ["rajma chawal"], False),
        ("dabba_menu", "send dal tadaka with rice", "send dal tadka with rice", ["dal tadka"], False),
        ("dabba_menu", "can i get panir bhurji instead", "can i get paneer bhurji instead", ["paneer bhurji"], False),
        ("drop_point", "drop my tiffin near hostel get 2", "drop my tiffin near hostel gate 2", ["hostel gate 2"], False),
        ("drop_point", "meet the rider outside librari block", "meet the rider outside library block", ["library block"], False),
        ("drop_point", "leave the dabba at main cantin", "leave the dabba at main canteen", ["main canteen"], False),
        ("drop_point", "pickup point is mess rode", "pickup point is mess road", ["mess road"], False),
        ("drop_point", "waiting near academic block be", "waiting near academic block b", ["academic block b"], False),
        ("filler_split", "send but her chicken to hostel", "send butter chicken to hostel", ["butter chicken"], False),
        ("filler_split", "get me masala those are fast", "get me masala dosa fast", ["masala dosa"], False),
        ("filler_split", "craving panini the tikka", "craving paneer tikka", ["paneer tikka"], False),
        ("filler_split", "pack rajma the chaval", "pack rajma chawal", ["rajma chawal"], False),
        ("filler_split", "want cold the coffee", "want cold coffee", ["cold coffee"], False),
        ("mixed_script", "bhai व्हेज बिर्याणी bhej dena", "bhai veg biryani bhej dena", ["veg biryani"], False),
        ("mixed_script", "aaj मसाला डोसा khana hai", "aaj masala dosa khana hai", ["masala dosa"], False),
        ("mixed_script", "dinner me पनीर टिक्का rakhna", "dinner me paneer tikka rakhna", ["paneer tikka"], False),
        ("mixed_script", "tiffin हॉस्टेल गेट २ pe rakhna", "tiffin hostel gate 2 pe rakhna", ["hostel gate 2"], False),
        ("mixed_script", "lunch ke liye राजमा चावल", "lunch ke liye rajma chawal", ["rajma chawal"], False),
        ("clean", "hey is my rider nearby yet", "hey is my rider nearby yet", [], True),
        ("clean", "how long will delivery take", "how long will delivery take", [], True),
        ("clean", "dont add extra spice please", "dont add extra spice please", [], True),
        ("clean", "keep the bill under 250", "keep the bill under 250", [], True),
        ("clean", "call me when you reach the gate", "call me when you reach the gate", [], True),
        ("clean", "no cutlery needed thanks", "no cutlery needed thanks", [], True),
        ("clean", "which payment methods work here", "which payment methods work here", [], True),
        ("clean", "can i pay by cash on delivery", "can i pay by cash on delivery", [], True),
        ("clean", "show me pure veg places nearby", "show me pure veg places nearby", [], True),
        ("clean", "thanks that is all for now", "thanks that is all for now", [], True),
    ]
    return [
        {
            "id": f"shift_{i+1:03d}",
            "slice": slc,
            "lang": "en-IN",
            "asr_text": asr,
            "reference_text": ref,
            "entities": ents,
            "clean": clean,
        }
        for i, (slc, asr, ref, ents, clean) in enumerate(samples)
    ]


if __name__ == "__main__":
    idx = CatalogPhoneticIndex(load_eval_catalog())
    rows = build_template_shift_rows()
    res = evaluate_corrector(lambda t, a, d: idx.resolve(t, alternatives=a, dialogue_state=d), rows=rows)
    print(format_markdown_report("Template-Shift Evaluation (50 Unseen Patterns)", res))
