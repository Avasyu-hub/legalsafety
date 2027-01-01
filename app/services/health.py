"""Health Bridge: what to record medically, and which law it may relate to. Rules only, never AI."""
SIGNS = {
    "bruises": ("Bruises, swelling or cuts", "Voluntarily causing hurt: BNS s.115(2)", "Photograph them today and again after 1, 2 and 3 days, with a coin for size and one photo that shows your face."),
    "fracture": ("Broken bone or tooth, or lasting injury", "Grievous hurt: BNS s.117(2)", "Keep X-rays, scan reports and the discharge summary."),
    "burn": ("Burns or acid", "Acid attack: BNS s.124. Other burns: hurt or grievous hurt", "Wash with clean water for 20 minutes and go to a hospital now. Treatment is free for acid attack survivors (BNSS s.397)."),
    "choking": ("Choking, or trouble breathing or swallowing", "Can be treated as an attempt to kill: BNS s.109", "See a doctor today even if nothing shows. Ask them to note neck marks, voice change and red spots in the eyes."),
    "weapon": ("Injury from an object or weapon", "Hurt by dangerous weapon: BNS s.118", "Do not wash or throw away the object. Put it in a paper bag."),
    "sexual": ("Forced or unwanted sexual contact", "Rape: BNS s.64. Sexual assault: BNS s.74 to s.76. Under 18: POCSO Act", "Go to a hospital, best within 72 hours, for care, infection and pregnancy prevention. It is free, and you do not need to file a police case first. If you can, keep unwashed clothes in a paper bag."),
    "locked": ("Locked in, or stopped from leaving", "Wrongful confinement: BNS s.127", "Write down the times. Save messages you sent while locked in."),
    "mental": ("Fear, panic, no sleep, or thoughts of self-harm", "Emotional abuse: Domestic Violence Act s.3. Cruelty: BNS s.85", "Tell a doctor or counsellor the cause so it is recorded. Tele-MANAS 14416 is free, 24x7."),
    "money": ("Money, food, medicine or phone kept from you", "Economic abuse: Domestic Violence Act s.3", "Note dates and amounts. Save bank messages."),
    "pregnancy": ("Harm during pregnancy, or forced abortion", "Causing miscarriage: BNS s.88 and s.89", "Go to a hospital now. Ask for the cause to be written in the record."),
    "threats": ("Threats to hurt you, your children or themselves", "Criminal intimidation: BNS s.351", "Save messages and call logs. Tell one person you trust."),
}
URGENT = {"burn", "choking", "sexual", "pregnancy", "fracture"}


def assess(signs: list[str]) -> dict:
    chosen = [s for s in SIGNS if s in signs]
    return {"urgent": bool(URGENT & set(chosen)), "items": [{"id": s, "label": SIGNS[s][0], "law": SIGNS[s][1], "record": SIGNS[s][2], "urgent": s in URGENT} for s in chosen],
            "doctor": ["Ask the doctor to write the cause in your words, the date and each injury.", "Ask for a copy of the medico-legal report (MLR/MLC).", "You may ask for a woman doctor.",
                       "A government or private hospital must treat survivors of sexual violence and acid attacks free (BNSS s.397)."],
            "note": "The police and court decide which sections apply. This list helps you and your advocate start."}
