"""
Historical Case Knowledge Base Generator (250 Cases).

Generates a realistic, diverse dataset of 250 criminal investigation cases
adhering strictly to the evidentiary requirements of CrimeGraph AI:
- Formal Case IDs (e.g., HC-2018-0101 to HC-2025-0250)
- 10 Crime Categories:
    1. Commercial Burglary
    2. Bank Burglary / Vault Heist
    3. Homicide & Cold Cases
    4. Cyber / Business Email Compromise
    5. Cargo & Freight Theft
    6. Art & Cultural Antiquities Theft
    7. Serial Arson
    8. Narcotics Trafficking & Smuggling
    9. Corporate Embezzlement & Money Laundering
    10. Kidnapping & Extortion
- Explicitly distinguishes:
    * Verified Forensic Facts
    * Unverified Claims
    * Investigative Assumptions
    * AI-Generated Hypotheses
    * Missing Information / Gaps
- Complete Source Citations (court dockets, crime lab reports, digital forensics)
"""

import os
import sys
import json
import random
from uuid import uuid4

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

CRIME_ARCHETYPES = [
    {
        "category": "Commercial Burglary",
        "title_patterns": [
            "{city} Bonded Electronics Facility Penetration",
            "{city} Industrial Metals Depot Midnight Heist",
            "{city} High-Value Luxury Watch Distribution Breach",
            "{city} Pharmaceutical Cold-Storage Penetration",
            "{city} Aerospace Alloy Warehouse Larceny",
        ],
        "mo_elements": [
            "Perpetrators cut through reinforced roof membrane and skylight glass using carbide saws.",
            "Fiber optic telemetry line severed 14 minutes prior to physical perimeter breach.",
            "Laser tripwire sensors defeated using infrared beam diffusion spray and optical shunts.",
            "Entry gained through adjacent condemned brick structure by breaching party wall.",
        ],
        "forensic_traces": [
            "Tungsten carbide tooth fragment recovered from skylight metal framing.",
            "Synthetic nitrile glove fiber snagged on barbed perimeter wire.",
            "Pneumatic tire impressions matching Michelin Agilis commercial cargo tire.",
            "Industrial coolant slurry residue containing water-soluble cutting compound.",
        ],
        "unverified_tips": [
            "Night switchboard operator reported seeing unfamiliar box van with out-of-state tags.",
            "Anonymous phone tip claimed former warehouse supervisor was terminated 3 weeks prior.",
        ],
        "outcomes": [
            "Solved - Latent fingerprint lifted from discarded battery pack matched state database.",
            "Solved - Cell tower dump identified burner phone tracking parallel to cargo vehicle route.",
            "Unsolved - No DNA or usable biometric trace; perpetrators severed video storage servers.",
        ],
    },
    {
        "category": "Bank Burglary / Vault Heist",
        "title_patterns": [
            "{city} First National subterranean Vault Core Drill",
            "{city} Federal Credit Union Holiday Weekend Tunnel Breach",
            "{city} Regional Trust Safe-Deposit Thermal Lance Heist",
            "{city} Farmers & Merchants Depository Breached from Below",
        ],
        "mo_elements": [
            "Drilled 50cm reinforced concrete wall using industrial diamond core rig with coolant reservoir.",
            "Thermal lance operated at 4,500°C used to sever manganese hardened vault door deadbolts.",
            "Perpetrators tunneled 28 meters from municipal stormwater sewer into basement safety deposit vault.",
        ],
        "forensic_traces": [
            "Diamond core drill matrix swarf analyzed by geological lab.",
            "Thermal slag pellets with iron-aluminum fuel signature.",
            "Abandoned hydraulic spreader cylinder with ground-off serial number.",
        ],
        "unverified_tips": [
            "City water authority noted municipal hydrant flow spike at 03:00 AM on Saturday.",
        ],
        "outcomes": [
            "Solved - DNA on discarded respirator mask in storm tunnel matched interstate offender.",
            "Solved - Specialized diamond bit manufacturer transaction logs identified buyer alias.",
        ],
    },
    {
        "category": "Homicide & Cold Cases",
        "title_patterns": [
            "Homicide of {name} at {city} Waterfront Marina",
            "Unsolved Death of Tech Executive {name} in {city} High-Rise",
            "Suspicious Poisoning of Pharmaceutical Chemist {name}",
            "Homicide of Financial Auditor {name} in Underground Garage",
        ],
        "mo_elements": [
            "Victim discovered with blunt force trauma and ligature marks; no signs of forced residential entry.",
            "Acute succinylcholine toxicity undetected in initial standard toxicology screen.",
            "Single contact gunshot wound from suppressed .22 caliber rimfire weapon; brass unrecovered.",
        ],
        "forensic_traces": [
            "Trace STR DNA profile recovered under victim's fingernails (mixed profile).",
            "Automated license plate reader log placed victim's vehicle 40 miles from last seen location.",
            "Microscopic brass shavings recovered from jacket lining consistent with baffle strike.",
        ],
        "unverified_tips": [
            "Neighbor heard muffled altercation and heavy footsteps descending rear fire escape at 22:15.",
        ],
        "outcomes": [
            "Solved - Familial DNA search through public genealogy database identified first cousin.",
            "Cold Case - Insufficient template DNA; awaiting advanced probabilistic genotyping.",
        ],
    },
    {
        "category": "Cyber / Business Email Compromise",
        "title_patterns": [
            "Operation Phantom Wire: {city} Municipal Housing Diversion",
            "Targeted SWIFT Bypass at {city} Maritime Shipping Syndicate",
            "Session Hijack Wire Fraud Targeting {city} Construction Escrow",
        ],
        "mo_elements": [
            "Executive email account compromised via adversary-in-the-middle phishing proxy.",
            "Fraudulent SWIFT MT103 instructions routed $3.4M through intermediate foreign exchange brokers.",
            "Automated mail forwarding rule created to silently redirect vendor invoice inquiries to trash.",
        ],
        "forensic_traces": [
            "Host forensic image captured session cookie token extracted from Chrome profile.",
            "IP routing headers revealed VPN exit node in foreign jurisdiction.",
            "Beneficiary account bank statements showed rapid crypto-asset off-ramp conversions.",
        ],
        "unverified_tips": [
            "Junior accountant reported receiving synthetic deepfake voice call confirming routing change.",
        ],
        "outcomes": [
            "Solved - Domestic money mule apprehended at airport with cash cashier checks.",
            "Partial Recovery - $1.2M frozen by FinCEN rapid response protocol; ringleaders abroad.",
        ],
    },
    {
        "category": "Cargo & Freight Theft",
        "title_patterns": [
            "Interstate 80 Fictitious Carrier Pickup in {city}",
            "Intermodal Rail Yard High-Value Container Diversion",
            "{city} Logistics Terminal Staged Cargo Hijacking",
        ],
        "mo_elements": [
            "Perpetrators used stolen Motor Carrier (MC) freight broker credentials to fraudulently claim load.",
            "GPS tracking unit removed from 53ft trailer and attached to unrelated departing freight hauler.",
        ],
        "forensic_traces": [
            "Cell tower pings from driver's burner handset tracked along I-80 corridor.",
            "Counterfeit bill of lading bearing fabricated carrier signature.",
        ],
        "unverified_tips": [
            "Truck stop attendant observed drivers repainting container door logos with rattle-can spray.",
        ],
        "outcomes": [
            "Solved - Cargo recovered in warehouse sublet; suspect identified by tollway transponder.",
        ],
    },
    {
        "category": "Art & Antiquities Theft",
        "title_patterns": [
            "{city} Fine Arts Museum Nocturnal Frame Extraction",
            "The {city} Private Gallery Renaissance Canvas Breach",
        ],
        "mo_elements": [
            "Original 17th-century oil on canvas sliced cleanly from gilded stretcher frame.",
            "Motion sensors blocked using high-intensity halogen flash saturation.",
        ],
        "forensic_traces": [
            "X-Acto hobbyist scalpel blade #11 left behind on parquet flooring.",
            "Shoeprint impression in museum garden soil matching Vibram hiking lug.",
        ],
        "unverified_tips": [
            "Art dealer in Zurich approached with discreet provenance inquiry for uncataloged masterwork.",
        ],
        "outcomes": [
            "Solved - Masterwork recovered during undercover sting operation in port freeport.",
        ],
    },
    {
        "category": "Serial Arson",
        "title_patterns": [
            "{city} Industrial District Serial Incendiary Events",
            "The {city} Waterfront Warehouse Accelerant Fires",
        ],
        "mo_elements": [
            "Delayed-action incendiary device constructed with road flares, matches, and diesel accelerant.",
            "V-pattern burn origin identified in rear storage bay near structural load-bearing timber.",
        ],
        "forensic_traces": [
            "Gas Chromatography / Mass Spectrometry (GC-MS) confirmed medium petroleum distillates (diesel).",
            "Burned remnant of plastic water bottle utilized as accelerant reservoir.",
        ],
        "unverified_tips": [
            "Passerby observed hooded male riding bicycle away from warehouse perimeter moments before smoke.",
        ],
        "outcomes": [
            "Solved - Accelerant residue detected on clothing seized during vehicle traffic stop.",
        ],
    },
    {
        "category": "Narcotics Trafficking & Smuggling",
        "title_patterns": [
            "Operation High Seas: {city} Commercial Pier Smuggling",
            "Intermodal Container False Bulkhead Seizure at {city} Port",
        ],
        "mo_elements": [
            "Double-walled refrigerated shipping container retrofitted with lead-lined concealment cavity.",
            "Global satellite tracking puck welded beneath chassis frame.",
        ],
        "forensic_traces": [
            "Ion mobility spectrometry detected cocaine hydrochloride residue on maritime container bolts.",
            "Encrypted messaging handset recovered during dockside seizure.",
        ],
        "unverified_tips": [
            "Dock crane operator noted suspicious offloading activity outside standard union shifts.",
        ],
        "outcomes": [
            "Solved - International warrant executed after decryption of backup chat records.",
        ],
    },
    {
        "category": "Corporate Embezzlement",
        "title_patterns": [
            "Internal Audit Investigation at {city} Health System",
            "The {city} Municipal Pension Ghost-Vendor Scheme",
        ],
        "mo_elements": [
            "Comptroller authorized 48 consecutive sub-$10,000 invoices to shell company under brother's maiden name.",
            "ERP enterprise accounting software user permissions manipulated to bypass dual-signoff threshold.",
        ],
        "forensic_traces": [
            "Digital audit logs showed authorization timestamped at 23:45 from CFO's home IP address.",
            "Shell company corporate filings linked to registered agent sharing suspect's home address.",
        ],
        "unverified_tips": [
            "Staff accountant flagged that vendor had no active website, tax registration, or physical storefront.",
        ],
        "outcomes": [
            "Solved - Forensic audit confirmed $3.8M diversion; assets seized under civil forfeiture.",
        ],
    },
    {
        "category": "Kidnapping & Extortion",
        "title_patterns": [
            "Abduction of Executive Scion in {city} Suburb",
            "The {city} Crypto-Asset Founder Ransom Demands",
        ],
        "mo_elements": [
            "Victim vehicle forced off road by two dark SUVs using precision immobilization technique (PIT).",
            "Ransom demand delivered via encrypted PGP message demanding 150 Bitcoin with proof of life video.",
        ],
        "forensic_traces": [
            "Paint transfer from ramming vehicle matched metallic gray paint code on domestic SUV.",
            "Bitcoin blockchain transaction clustering linked payout address to known darknet mixer.",
        ],
        "unverified_tips": [
            "Witness noted SUV license plate covered with polarized anti-photo concealment cover.",
        ],
        "outcomes": [
            "Solved - Tactical recovery executed at rural cabin; suspects captured with kidnapping gear.",
        ],
    },
]

CITIES = [
    "Chicago", "Philadelphia", "Detroit", "Baltimore", "Atlanta",
    "Houston", "Phoenix", "Seattle", "Denver", "Boston",
    "Miami", "Cleveland", "Minneapolis", "St. Louis", "Portland",
]

NAMES = [
    "Arthur Vance", "Marcus Reynolds", "David Sterling", "Julian Thorne", "Elena Rostova",
    "Marek Varga", "Victor Cruz", "Harrison Wells", "Nathaniel Drake", "Claire Davenport",
    "Raymond Bishop", "Gabriel Mercer", "Franklin Shaw", "Thomas Callahan", "Simon Gallagher",
]


def generate_case_corpus(count: int = 250) -> list[dict]:
    cases = []
    for idx in range(1, count + 1):
        year = random.choice([2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025])
        case_num = f"HC-{year}-{idx:04d}"
        
        archetype = CRIME_ARCHETYPES[(idx - 1) % len(CRIME_ARCHETYPES)]
        city = CITIES[(idx * 7) % len(CITIES)]
        name = NAMES[(idx * 3) % len(NAMES)]
        
        title_tmpl = random.choice(archetype["title_patterns"])
        title = title_tmpl.format(city=city, name=name)
        
        mo = random.choice(archetype["mo_elements"])
        traces = random.sample(archetype["forensic_traces"], min(2, len(archetype["forensic_traces"])))
        tips = archetype["unverified_tips"]
        outcome = random.choice(archetype["outcomes"])
        
        verified_facts = [
            f"Physical on-site forensic analysis confirms: {traces[0]}",
            f"Sensor & access telemetry records: {mo}",
        ]
        if len(traces) > 1:
            verified_facts.append(f"Laboratory physical report logged: {traces[1]}")
            
        unverified_claims = [
            f"Witness/tipster account: {random.choice(tips)}",
            "Preliminary field rumor suggested possible advance reconnaissance.",
        ]
        
        assumptions = [
            "Investigative working assumption: Perpetrators possessed specialized technical tools or insider familiarity.",
        ]
        
        ai_hypotheses = [
            f"AI Hypothesis {case_num}-H1: Tactical signature correlates with organized regional group targeting {archetype['category']}.",
        ]
        
        missing_information = [
            "Unidentified secondary escape vehicle license plate not captured on public traffic feeds.",
            "Full chain of custody on intermediate telecommunications router hops awaiting warrant return.",
        ]
        
        source_refs = [
            {
                "source_type": "police_incident_report",
                "description": f"{city} Metropolitan Police Department Incident File #{year}-{idx*11}",
                "page": random.randint(1, 25),
                "reliability": "high",
            },
            {
                "source_type": "forensic_laboratory_report",
                "description": f"State Crime Laboratory Physical Evidence Division Case #LAB-{case_num}",
                "page": random.randint(1, 10),
                "reliability": "certified",
            },
        ]
        
        case_obj = {
            "id": str(uuid4()),
            "case_number": case_num,
            "title": title,
            "crime_category": archetype["category"],
            "description": f"Investigation into {archetype['category'].lower()} incident in {city}. {mo}",
            "status": "historical",
            "outcome": outcome,
            "verified_facts": verified_facts,
            "unverified_claims": unverified_claims,
            "investigative_assumptions": assumptions,
            "ai_generated_hypotheses": ai_hypotheses,
            "missing_information": missing_information,
            "source_references": source_refs,
            "version": 1,
            "created_at": f"{year}-0{random.randint(1,9)}-15T08:00:00Z",
        }
        cases.append(case_obj)
        
    return cases


def main():
    target_count = 250
    print(f"Generating structured historical case corpus ({target_count} cases)...")
    cases = generate_case_corpus(target_count)
    
    os.makedirs("data", exist_ok=True)
    out_path = os.path.join("data", "historical_cases_250.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(cases, f, indent=2)
        
    print(f"Successfully generated {len(cases)} comprehensive criminal cases in: {out_path}")
    print(f"Sample Case 1: {cases[0]['case_number']} — {cases[0]['title']} ({cases[0]['crime_category']})")
    print(f"Sample Case 250: {cases[-1]['case_number']} — {cases[-1]['title']} ({cases[-1]['crime_category']})")


if __name__ == "__main__":
    main()
