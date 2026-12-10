"""Curated evidence for the evaluation benchmark (T-P8-01).

Every quote below was taken from the page text produced by the ingestion parser
(``services.ingestion.parser.parse_pdf``, OCR for scanned pages) and is
re-checked against that text by ``convert_benchmark.py`` and
``validate_dataset.py``. Quotes from OCR pages keep the OCR spelling
(e.g. ``Rs.7oo``, ``theff``); matching ignores whitespace only.

Verification here is automated (quote matching) plus model review of the answer
against the quoted clause. It is NOT human verification; records say so.
"""

from __future__ import annotations

VERIFIED_AT = "2026-12-10"
VERIFIED_BY = (
    "automated: eval/convert_benchmark.py quote match against parser/OCR page text, "
    "answer reviewed against the quotes by Claude (AI); not human-verified"
)

DOCS = {
    "D": "Domestic-Air-Travel-Policy-Wording.pdf",
    "H": "Home-Insurance-Policy-Wording.pdf",
    "M": "Motor-Insurance-Policy-Wording.pdf",
    "P": "Personal-Accident-Insurance-Policy-Wording.pdf",
    "I": "Policy-Wording-ScheduleEx.-Countries.pdf",
}

SAMPLE_QUERIES = {
    "S01": "What risks are covered under the motor insurance policy?",
    "S02": "What are the major exclusions under the home insurance policy?",
    "S03": "Does international travel insurance cover medical emergencies?",
    "S04": "What documents are required to submit a motor insurance claim?",
    "S05": "Does motor insurance cover damage caused by flooding?",
    "S06": "What is the difference between domestic and international travel insurance coverage?",
    "S07": "Under what circumstances can an insurance claim be rejected?",
    "S08": "Does home insurance cover theft? What conditions apply?",
    "S09": "Does travel insurance cover damage to a spacecraft?",
    "S10": "What is the price of Bitcoin today?",
}

HUMAN_REVIEWER = "ayesha-71131"
HUMAN_REVIEWED_AT = "2026-12-10"

OCR_NOTE_MOTOR_700 = (
    "OCR renders the amount as 'Rs.7oo'; the rendered page image reads 'Rs. 700' "
    "(checked by model visual inspection of the rendered page)."
)


def c(doc: str, page: int, quote: str) -> dict:
    return {"doc": DOCS[doc], "page": page, "quote": quote}


# Shared quotes -----------------------------------------------------------------
D_SECONDARY = c(
    "D", 8,
    "the Insurance company acts as a secondary Insurance carrier. "
    "The primary coverage is provided by the common carrier.",
)
D_BAG_EXCL = c(
    "D", 8,
    "Money, jewelry, debit and credit cards, and any type of document are excluded from "
    "this cover.",
)
D_DOCS_UNATTENDED = c(
    "D", 9,
    "Loss of personal documents due to it being left unattended or forgotten by the insured "
    "in a public place or public transport, hotel or apartment",
)
D_DELAY_2H = c(
    "D", 7,
    "if the Insured trip is cancelled and/ or delayed due to Common Carrier for 2 hours from the "
    "scheduled time until travel becomes possible. Incurred expenses must be accompanied by "
    "supporting receipts.",
)
D_ACC_MED = c(
    "D", 5,
    "The Company shall compensate the insured for any expenses incurred for availing emergency "
    "accidental medical hospitalization to the insured during the period of Insurance",
)
D_NOT_ELECTIVE = c(
    "D", 5,
    "this is not a private medical Insurance policy and does not provide cover for elective or "
    "non- emergency procedures",
)
D_OUTPATIENT = c("D", 6, "Any Outpatient treatment")
D_GEO = c("D", 2, "Geographical coverage: Pakistan except the city of residence")
D_PERIOD = c(
    "D", 2,
    "Period of cover: As per purchased insurance programme up to a maximum of 7 consecutive days "
    "within the Pakistan territory",
)
D_AGE = c("D", 3, "Maximum Insured Age: 65 years")
D_DEATH_1Y = c(
    "D", 4,
    "If such an Injury results in his death within one year from the date of the accident.",
)
D_DISABLE_1Y = c("D", 4, "provided such impairment occurs within one year of the accident.")
D_EYE = c("D", 4, "Loss of one eye 50%")
I_GEO_PERIOD = c(
    "I", 1,
    "Geographical coverage: Outside country of residence (Pakistan) Period of cover: As per "
    "purchased insurance programme up to a maximum of (62 or 92 consecutive days) abroad",
)
I_AGE = c("I", 1, "Maximum Insured Age: 85 years")
I_MED = c(
    "I", 2,
    "In the event of illness or injury of the insured occurring outside the Usual Country of "
    "Residence, The Company will meet the usual, customary, necessary and reasonable costs of "
    "hospitalization, surgery, medical fees and pharmaceutical products, prescribed by the "
    "attending doctor.",
)
I_MED_LIMIT = c(
    "I", 2,
    "This cover is subject to a limit of (According to selected schedule) per Insured per year, "
    "and in the aggregate with a deductible of (According to the selected schedule) each and "
    "every claim.",
)
I_COVID_IN_SI = c(
    "I", 2,
    "Medical Coverage for coronavirus covid - 19 would be included in actual sum insured as "
    "stated in the table of benefits and not in additional to it.",
)
I_BAG_21 = c(
    "I", 3,
    "The minimum period of time that must elapse for the baggage to be considered to have been "
    "lost once and for all will be that stipulated by the carrier company, with a minimum of "
    "21 days.",
)
I_DELAY_AT_LEAST = c(
    "I", 4,
    "delayed by at least 8 hours due strike or industrial action, adverse weather conditions, "
    "mechanical breakdown, derangement, or structural defect of the carrier",
)
I_DELAY_MORE_THAN = c(
    "I", 4,
    "Such payment will be made on presentation of the relevant original invoices up to USD 500 "
    "in the event of delay of more than 8 hours.",
)
I_CLAIM_NOTIFY = c("I", 19, "As soon as possible telephone the Company to notify the claim")
I_NOT_APPROVED = c(
    "I", 19,
    "The Company will not reimburse or consider reimbursing any expenses which not previously "
    "approved.",
)
P_NOTICE_14 = c(
    "P", 2,
    "notice thereof in writing shall be given to the Company within fourteen days of the "
    "occurrence of the accident",
)
P_PERMANENT = c(
    "P", 1,
    "means lasting twelve calendar months and at the expiry of that period being beyond hope of "
    "improvement",
)
P_TOTAL = c(
    "P", 1,
    "means disablement which entirely prevents the Insured from attending to his business or "
    "occupation",
)
M_SECTION_I = c(
    "M", 1,
    "indemnify the insured against loss of or damage to the Motor Car and /or its accessories "
    "whilst thereon by (a) accidental external means fire external explosion self-ignition or "
    "lightning or frost burglary, house-breaking or theft (d) malicious act riot, strike flood, "
    "hail, wind, hurricane, cyclone, tornado, or typhoon",
)
M_SECTION_I_EXCL = c(
    "M", 1,
    "The company shall not be liable to make any payment in respect of (a) consequential loss "
    "depreciation wear and tear mechanical or electrical breakdowns failures or breakage",
)
M_MEDICAL = c(
    "M", 1,
    "The Company will pay to the Insured the reasonable medical expenses not exceeding Rs.7oo in."
    "respect of any one accident incurred in connection with any bodily injury by violent "
    "accident external and visible means sustained by the Insured or any occupant of the Motor "
    "Car as the direct and immediate result of an accident to the Motor Car",
)
H_TERROR = c(
    "H", 4,
    "this Policy does not cover any loss, damage or expense of whatsoever nature directly or "
    "indirectly caused by, resulting from, happening through or in connection with any act of "
    "terrorism",
)
H_BURGLARY_COVER = c(
    "H", 12,
    "lost, by theff consequent upon actual forcible and violent entry upon the said premises or "
    "committed by any person or persons (other than employees) feloniously concealed thereon",
)
H_BURGLARY_FAMILY = c(
    "H", 12,
    "Loss or damage due to any such theft as aforesaid or to any attempt threat by any of the "
    "insured's family business staff or domestic servants, or any person lawfully "
    "on'the Premises.",
)
H_UNOCCUPIED = c(
    "H", 12,
    "Loss or damage arising whilst the Premises are unoccupied for a period exceeding 30 "
    "consecutive days or are occupied otherwise than as stated in the Schedule, unless the "
    "written consent of the Company shall have previously been obtained and any additional "
    "premium required by the Company has been paid.",
)

# Final 50-question benchmark, in output order. ``src`` is the Markdown benchmark id;
# ``sample`` the assignment sample query covered. Omitted question/answer keep the
# Markdown text. ``replaces`` records a benchmark item moved to the dev split.
TEST: list[dict] = [
    # ---- simple_factual (15) ----
    {
        "src": "Q001",
        "contexts": [c(
            "D", 1,
            "A covered trip shall mean a trip undertaken by the Insured outside his usual city of "
            "residence. The Covered Trip commences when the Insured starts the direct journey "
            "from home to the exit point of his usual city of residence and ceases when the "
            "Insured first returns home.",
        )],
    },
    {
        "src": None,
        "sample": "S01",
        "replaces": "Q002",
        "category": "simple_factual",
        "question": SAMPLE_QUERIES["S01"],
        "answer": (
            "The Private Car policy covers: Section I - loss of or damage to the motor car and its "
            "accessories by accidental external means, fire, external explosion, self-ignition, "
            "lightning, frost, burglary, housebreaking or theft, malicious act, riot, strike, "
            "flood, hail, wind, hurricane, cyclone, tornado or typhoon, earthquake, volcanic "
            "eruption or other convulsion of nature, and while in transit by air, road, rail, "
            "inland waterway, lift or elevator; Section II - liability to third parties for death "
            "or bodily injury and property damage arising out of the use of the motor car; "
            "Section III - reasonable medical expenses up to Rs. 700 per accident. Cover is "
            "subject to the policy exclusions, e.g. consequential loss, depreciation, wear and "
            "tear and mechanical or electrical breakdown."
        ),
        "contexts": [
            M_SECTION_I,
            c(
                "M", 1,
                "earthquake volcanic eruption or other convulsion of nature and (h) whilst in "
                "transit by air, road rail inland waterway, lift or elevator",
            ),
            c(
                "M", 1,
                "SECTION II-LIABILITY TO THIRD PARTIES 1.The Company will indemnify the Insured in "
                "the event of accident caused by or arising out of the use of the Motor Car",
            ),
            M_MEDICAL,
            M_SECTION_I_EXCL,
        ],
        "notes": [OCR_NOTE_MOTOR_700],
    },
    {"src": "Q003", "contexts": [D_GEO]},
    {"src": "Q004", "contexts": [D_DEATH_1Y, D_DISABLE_1Y]},
    {"src": "Q005", "contexts": [D_EYE]},
    {
        "src": "Q006",
        "contexts": [
            c(
                "D", 9,
                "The Company shall compensate the insured for the loss of mentioned personal "
                "documents forcibly snatch whilst on a Trip during the policy period but not "
                "exceeding the PKR 1,000/-",
            ),
            D_DOCS_UNATTENDED,
        ],
    },
    {
        "src": "Q007",
        "contexts": [
            I_GEO_PERIOD,
            c(
                "I", 2,
                "The maximum duration of anyone Covered Trip must not exceed 62 days or 92 days",
            ),
        ],
    },
    {
        "src": "Q008",
        "page_corrected": "Benchmark cited p.2; the clause is on PDF page 3.",
        "contexts": [c(
            "I", 3,
            "the Company will advance funds on behalf of an Insured up to USD 1,000. The Insured "
            "will be required to repay any sum advanced in within 45 days. The Assistance Company "
            "will require valid counter guarantee or deposit prior to any fund advance",
        )],
    },
    {
        "src": "Q009",
        "page_corrected": "Benchmark cited p.5; the clause is on PDF page 6.",
        "contexts": [c(
            "I", 6,
            "the Company will take charge of the expenses of the replacements necessary for "
            "obtaining a new passport or equivalent consular document. The maximum limit of the "
            "expenses for this benefit will be USD 300.",
        )],
    },
    {
        "src": "Q010",
        "contexts": [c(
            "M", 1,
            "the company will bear the reasonable cost of protection and removal to the nearest "
            "repairers and of redelivery to the insured but not exceeding in all Rs.5o0 in respect "
            "of any one accident",
        )],
    },
    {"src": "Q011", "contexts": [M_MEDICAL], "notes": [OCR_NOTE_MOTOR_700]},
    {
        "src": "Q012",
        "contexts": [c(
            "P", 1,
            "means a sudden, unexpected, unusual, specific event which occurs at an identifiable "
            "time and place.",
        )],
    },
    {
        "src": "Q013",
        "contexts": [
            P_PERMANENT,
            P_TOTAL,
            c(
                "P", 1,
                "from attending to a substantial part of his business or occupation or if he has "
                "no business or occupation from attending to a substantial part of his usual "
                "duties",
            ),
        ],
    },
    {
        "src": "Q014",
        "contexts": [
            P_NOTICE_14,
            c(
                "P", 2,
                "forward to the Company, within the space of seven days after demand, a written "
                "report from a medical attendant, who shall be a duly qualified and registered "
                "medical practitioner, approved by the Company",
            ),
            c(
                "P", 2,
                "must be given within one calendar month of such loss of sight or amputation",
            ),
            c("P", 2, "unless claimed within one year after it has become due"),
        ],
        "notes": [
            "OCR of PA page 2 (render scale 3.0) still omits the 'more than fourteen days after "
            "the accident' qualifier; it was read from the rendered page image by model visual "
            "inspection. The 14-day notice rule and one-year claim limit are in the parser text.",
        ],
    },
    {
        "src": "Q015",
        "contexts": [
            c(
                "P", 2,
                "If the Insured shall change his occupation tor or engage in one or more "
                "hazardous than that stated in the Schedule",
            ),
            c(
                "P", 2,
                "the Insured shall give immediate notice to the Company and pay such extra premium "
                "as may be required in respect of such greater risk if the Company shall elect to "
                "accept the same, which they shall be under no obligation to do",
            ),
        ],
        "human_review": {
            "reviewer": HUMAN_REVIEWER,
            "reviewed_at": HUMAN_REVIEWED_AT,
            "decision": "Confirmed the answer against PA page 2, Condition 6.",
        },
        "notes": [
            "The OCR render scale was raised from 2.0 to 3.0 in services/ingestion/parser.py; at "
            "2.0 the OCR dropped the second and third lines of Condition 6. The full clause is "
            "now in the parser text that the RAG index ingests.",
        ],
    },
    # ---- complex_conditional (10) ----
    {"src": "Q016", "contexts": [D_ACC_MED, D_NOT_ELECTIVE, D_OUTPATIENT]},
    {
        "src": None,
        "sample": "S05",
        "replaces": "Q017",
        "category": "complex_conditional",
        "question": SAMPLE_QUERIES["S05"],
        "answer": (
            "Yes. Section I of the Private Car policy covers loss of or damage to the motor car "
            "and its accessories caused by flood (listed with hail, wind, hurricane, cyclone, "
            "tornado and typhoon). Cover remains subject to the policy exclusions, e.g. "
            "consequential loss, depreciation, wear and tear, and mechanical or electrical "
            "breakdowns, failures or breakage."
        ),
        "contexts": [M_SECTION_I, M_SECTION_I_EXCL],
    },
    {
        "src": "Q018",
        "contexts": [
            c("D", 7, "Cancel or delay of a Common Carrier caused by Inclement Weather"),
            c(
                "D", 7,
                "Cancel or delay due to a Strike or other job action by employees of a Common "
                "Carrier",
            ),
            c("D", 7, "Cancel or delay caused by Equipment Failure of a"),
        ],
    },
    {
        "src": "Q019",
        "answer": (
            "Yes. The insurer acts as a secondary insurer after the common carrier's primary "
            "coverage and pays the market value of checked-in baggage on total loss, subject to "
            "the scheduled sum covered and deductible. Money, jewellery, debit and credit cards "
            "and any documents are excluded, as are partial losses. Items valued above a "
            "threshold need proof of ownership; the wording is inconsistent on that threshold "
            "(PKR 10,000 in the baggage exclusions on p.8, PKR 2,000 in the claim documents on "
            "p.14)."
        ),
        "answer_changed": "Added the partial-loss exclusion and the stated ownership-threshold "
        "inconsistency (previously only in reviewer notes).",
        "contexts": [
            D_SECONDARY,
            c(
                "D", 8,
                "The Company shall compensate the Insured for the market value of the Checked-In "
                "Baggage in the event of its total loss",
            ),
            D_BAG_EXCL,
            c("D", 8, "Any partial loss of the items contained within the Checked-In Baggage"),
            c(
                "D", 8,
                "Items contained within the Checked-In Baggage which are valued in excess of PKR "
                "10,000 without appropriate proof of ownership",
            ),
            c("D", 14, "Proof of ownership of items valued in excess of PKR 2,000/-"),
        ],
    },
    {
        "src": "Q020",
        "contexts": [c(
            "D", 14,
            "General Documents (For all types of claims): (i) Original ticket or boarding pass "
            "(ii) Claim Form duly filled",
        )],
    },
    {
        "src": None,
        "sample": "S04",
        "replaces": "Q021",
        "category": "complex_conditional",
        "question": SAMPLE_QUERIES["S04"],
        "answer": (
            "The Motor wording does not give a claim-document checklist. It requires written "
            "notice to the company immediately on any accident, loss or damage, followed by all "
            "information and assistance the company requires; every letter, claim, writ, summons "
            "or process must be forwarded immediately on receipt; and in case of theft or other "
            "criminal act the insured must give immediate notice to the police. If the insured "
            "authorises a repair, the company must be furnished with a detailed estimate of the "
            "cost."
        ),
        "contexts": [
            c(
                "M", 2,
                "Notice shall be given in writing to the Company immediately-upon the occurrence "
                "of any accident or loss or damage and in the event of any claim and thereafter "
                "the Insured shall give all such information and assistance as the Company shall "
                "require.",
            ),
            c(
                "M", 2,
                "Every letter claim writ summons and/or process shall be forwarded to the Company "
                "immediately on receipt by the Insured.",
            ),
            c(
                "M", 2,
                "In case of theft or other criminal act which may be the subject of a claim under "
                "this Policy the insured shall give immediate notice to the Police",
            ),
            c("M", 1, "the company is furnished forthwith with a detailed estimate of the cost"),
        ],
    },
    {
        "src": "Q022",
        "sample": "S03",
        "question": SAMPLE_QUERIES["S03"],
        "answer": (
            "Yes. For illness or injury outside the usual country of residence, the company meets "
            "the usual, customary, necessary and reasonable costs of hospitalization, surgery, "
            "medical fees and pharmaceutical products prescribed by the attending doctor. The "
            "cover is subject to the limit and per-claim deductible of the selected schedule. "
            "COVID-19 medical cover is included within the actual sum insured, not in addition "
            "to it."
        ),
        "answer_changed": "Question reworded to the assignment sample query; answer kept, "
        "with the schedule limit/deductible stated as worded.",
        "contexts": [I_MED, I_MED_LIMIT, I_COVID_IN_SI],
    },
    {"src": "Q023", "contexts": [I_BAG_21]},
    {
        "src": "Q024",
        "answer": (
            "At least 8 hours. The Delayed Departure benefit applies when the booked transport "
            "is delayed by at least 8 hours due to strike or industrial action, adverse weather, "
            "mechanical breakdown, derangement or structural defect of the carrier. Qualifying "
            "additional expenses are reimbursed up to USD 500 on original invoices, with written "
            "confirmation from the carrier of the actual departure time and the reason for "
            "delay. Note: the payment line of the same clause says 'delay of more than 8 hours'."
        ),
        "answer_changed": "Reviewer ruled 'at least 8 hours' is the expected answer; the "
        "'more than 8 hours' payment wording is kept as a note.",
        "contexts": [
            I_DELAY_AT_LEAST,
            I_DELAY_MORE_THAN,
            c(
                "I", 4,
                "The Insured must obtain written confirmation from the carriers or their agents "
                "of the actual date and time of departure and the reasons for delay",
            ),
        ],
        "human_review": {
            "reviewer": HUMAN_REVIEWER,
            "reviewed_at": HUMAN_REVIEWED_AT,
            "decision": (
                "Clause says 'at least 8 hours', payment line says 'more than 8 hours'; "
                "expected answer set to 'at least 8 hours', with the other wording noted."
            ),
        },
    },
    {
        "src": "Q025",
        "contexts": [
            c(
                "I", 5,
                "Should the Insured be hospitalized for more than seven days, the Company will "
                "meet the following costs in respect of an immediate family member or a person "
                "appointed by the insured and having the same country of residence as the member, "
                "considering the Insured was travelling alone",
            ),
            c(
                "I", 5,
                "Economy air transport ticket or 1st Class rail ticket to the place of "
                "hospitalization.",
            ),
            c(
                "I", 5,
                "Accommodation expenses there, up to a limit of USD 100 per day for a maximum "
                "of 10 days.",
            ),
        ],
    },
    # ---- cross_document (10) ----
    {
        "src": None,
        "sample": "S06",
        "replaces": "Q026",
        "category": "cross_document",
        "question": SAMPLE_QUERIES["S06"],
        "answer": (
            "Domestic Air Travel cover applies within Pakistan except the insured's city of "
            "residence, for trips of up to 7 consecutive days, with a maximum insured age of 65; "
            "its medical benefit is emergency accidental medical hospitalization (no elective or "
            "non-emergency procedures). The International policy applies outside the country of "
            "residence (Pakistan) for up to 62 or 92 consecutive days depending on the programme, "
            "with a maximum insured age of 85, and covers hospitalization, surgery, medical fees "
            "and prescribed medicines for illness or injury abroad, subject to the selected "
            "schedule's limit and deductible."
        ),
        "contexts": [D_GEO, D_PERIOD, D_AGE, D_ACC_MED, D_NOT_ELECTIVE, I_GEO_PERIOD, I_AGE, I_MED],
    },
    {
        "src": "Q027",
        "answer": (
            "The domestic policy states a maximum insured age of 65 years. The international "
            "policy states a maximum insured age of 85 years (the text is followed by a stray "
            "word, 'need'), but its COVID-19 coverage has an age limit of 65 years. Eligibility "
            "must be assessed under the specific policy purchased."
        ),
        "answer_changed": "Removed 'policy review states' hedging (international page now "
        "checked) and added the 65-year age limit for international COVID-19 coverage.",
        "contexts": [
            D_AGE,
            I_AGE,
            c("I", 19, "Age Limit: 65 years of age For coronavirus"),
        ],
    },
    {
        "src": "Q028",
        "answer": (
            "The domestic policy covers emergency accidental medical hospitalization, excludes "
            "outpatient treatment and does not cover elective or non-emergency procedures. The "
            "international policy covers the usual, customary, necessary and reasonable costs "
            "of hospitalization, surgery, medical fees and prescribed pharmaceutical products for "
            "illness or injury abroad, subject to the selected schedule's limit and deductible."
        ),
        "answer_changed": "Removed 'not supplied' hedging; both pages now checked.",
        "contexts": [D_ACC_MED, D_NOT_ELECTIVE, D_OUTPATIENT, I_MED, I_MED_LIMIT],
    },
    {
        "src": "Q029",
        "contexts": [
            D_SECONDARY,
            D_BAG_EXCL,
            c(
                "D", 8,
                "Loss of property unless a Property Irregularity Report or any other such report "
                "usually issued by the carriers",
            ),
            c(
                "I", 3,
                "the Insured shall furnish a list of the contents including the estimated price "
                "and date of purchase of each item, as well as the Settlement of the compensation "
                "payment by the carrier",
            ),
            I_BAG_21,
        ],
    },
    {
        "src": "Q030",
        "answer": (
            "The Personal Accident policy requires written notice of an accident within fourteen "
            "days of its occurrence. The international travel policy requires the insured to "
            "telephone the company as soon as possible to notify a claim and does not reimburse "
            "expenses that were not previously approved (approved expenses need a claim number); "
            "its claim conditions state no fixed day limit. The two policies do not share the "
            "same notice deadline."
        ),
        "answer_changed": "Removed 'draft/supplied review' hedging; international claim "
        "conditions now cited from the PDF.",
        "page_corrected": "International claim conditions are on PDF page 19, not 18.",
        "contexts": [P_NOTICE_14, I_CLAIM_NOTIFY, I_NOT_APPROVED],
    },
    {
        "src": "Q031",
        "answer": (
            "Under the Domestic Air Travel policy, death must result within one year from the "
            "date of the accident and permanent disablement must occur within one year of the "
            "accident. Under the Personal Accident policy, death or permanent disablement must "
            "take place within twelve calendar months of the occurrence of the injury. Both use "
            "a one-year window, measured from the accident (Domestic) or the injury (PA)."
        ),
        "answer_changed": "Previous answer described notice deadlines and the International "
        "policy, which does not answer the question; replaced with the benefit time windows "
        "stated in both cited PDFs.",
        "contexts": [
            D_DEATH_1Y,
            D_DISABLE_1Y,
            c(
                "P", 1,
                "Death or permanent disablement takes place within twelve calendar months of the "
                "occurrence of the injury.",
            ),
        ],
    },
    {
        "src": "Q032",
        "contexts": [D_BAG_EXCL, D_DOCS_UNATTENDED, H_BURGLARY_COVER, H_BURGLARY_FAMILY],
        "notes": ["Home quotes keep the OCR spelling 'theff' (theft)."],
    },
    {
        "src": "Q033",
        "contexts": [
            c(
                "M", 1,
                "damage to property other than property belonging to the Insured or held in trust "
                "by or in the custody or control of the Insured",
            ),
            H_TERROR,
        ],
    },
    {
        "src": None,
        "sample": "S07",
        "replaces": "Q034",
        "category": "cross_document",
        "question": SAMPLE_QUERIES["S07"],
        "answer": (
            "Grounds differ by policy. Domestic Air Travel: if a claim is fraudulent or supported "
            "by a false statement or fraudulent means, or if a rejected claim is not taken to "
            "court within twelve months (or twelve months after an arbitration award), all "
            "benefits are forfeited; a baggage claim is also denied if the carrier denied it "
            "because no claim, or no timely claim, was filed with the carrier. International "
            "travel: expenses not previously approved by the company are not reimbursed. "
            "Personal Accident: if the company disclaims liability and the claim is not referred "
            "to arbitration within twelve calendar months, it is deemed abandoned. Claims are "
            "also refused where a policy exclusion applies."
        ),
        "contexts": [
            c(
                "D", 11,
                "If any claim is in any respect fraudulent, or if any false statement, or "
                "declaration is made or used in support thereof",
            ),
            c("D", 11, "all benefits under this policy shall be forfeited"),
            c(
                "D", 8,
                "If the transportation company denies your claim based on the fact that you did "
                "not file a claim or that the claim was not filed in time, we will also deny your "
                "claim",
            ),
            I_NOT_APPROVED,
            c("P", 2, "then the claim shall for all purposes be deemed to have been abandoned"),
        ],
    },
    {"src": "Q035", "contexts": [D_DELAY_2H, I_DELAY_AT_LEAST, I_DELAY_MORE_THAN]},
    # ---- exclusions_limitations (5) ----
    {
        "src": "Q036",
        "contexts": [
            c(
                "H", 3,
                "extend to include loss or damage to the property insured directly caused by "
                "Aircraft and other aerial devices and/or articles dropped therefrom",
            ),
            c(
                "H", 3,
                "The liability of the Company shall in no case under this Endorsement and the "
                "policy exceed the Sum Insured by each item of the Policy.",
            ),
            c(
                "H", 3,
                "This insurance does not cover any loss or damage caused by any Aircraft to which "
                "permission to land has been extended by the Insured.",
            ),
        ],
    },
    {
        "src": "Q037",
        "answer": (
            "It excludes any loss, damage or expense of whatsoever nature directly or indirectly "
            "caused by, resulting from, happening through or in connection with any act of "
            "terrorism, regardless of any other contributing cause. Terrorism means an act of "
            "violence or an act dangerous to human life, tangible or intangible property or "
            "infrastructure intended to influence any government or put the public in fear. If "
            "the insurer alleges the exclusion applies, the burden of proving that the loss is "
            "covered is on the insured."
        ),
        "answer_changed": "Removed the claim that the clause excludes government action to "
        "control, prevent or suppress terrorism; that wording is not in the PDF (page 4 checked "
        "in parser text and rendered image). Added the stated definition of terrorism.",
        "contexts": [
            H_TERROR,
            c(
                "H", 4,
                "terrorism means an act of violence or an act dangerous to human life, tangible "
                "or intangible properly or infrastructure with the intension of effect to "
                "influence any government or put the public or any section of the public in fear",
            ),
            c(
                "H", 4,
                "the burden of proving that such loss, damage or expense is covered shall be upon "
                "the insured",
            ),
        ],
    },
    {
        "src": "Q038",
        "answer": (
            "It extends the Riot and Strike Endorsement to loss of or damage to insured property "
            "directly caused by the malicious act of any person, whether or not committed during "
            "a disturbance of the public peace, subject to the endorsement wording. It excludes "
            "loss or damage by fire or explosion, and loss or damage arising out of or in the "
            "course of burglary, housebreaking, theft or larceny or any attempt thereat."
        ),
        "answer_changed": "Clarified that it extends the Riot and Strike Endorsement.",
        "contexts": [
            c(
                "H", 5,
                "Loss of or damage to the property insured directly caused by the malicious act "
                "of any person",
            ),
            c(
                "H", 5,
                "But the company shall not be liable under this extension for any loss or damage "
                "by fire or explosion nor for any loss or damage arising out of or in the course "
                "of burglary, housebreaking, theft or larceny or any attempt thereat",
            ),
        ],
    },
    {
        "src": None,
        "sample": "S02",
        "replaces": "Q039",
        "category": "exclusions_limitations",
        "question": SAMPLE_QUERIES["S02"],
        "answer": (
            "Major exclusions in the Home wording include: loss, damage or expense caused by or "
            "connected with terrorism; loss or damage caused by ionising radiation or radioactive "
            "contamination; unless expressly stated in the policy, goods held in trust or on "
            "commission and bullion or unset precious stones; and, under the burglary/"
            "housebreaking endorsement, theft by the insured's family, business staff, domestic "
            "servants or anyone lawfully on the premises, and loss while the premises are "
            "unoccupied for more than 30 consecutive days without the company's written consent. "
            "Which exclusions apply depends on the endorsements attached to the policy."
        ),
        "contexts": [
            H_TERROR,
            c("H", 7, "ionising radiations ot contamination by radioactivity"),
            c(
                "H", 10,
                "Goods held in trust or on commission. Bullion or unset precious stones",
            ),
            H_BURGLARY_FAMILY,
            H_UNOCCUPIED,
        ],
    },
    {
        "src": "Q040",
        "sample": "S08",
        "question": SAMPLE_QUERIES["S08"],
        "answer": (
            "Yes, if the burglary/housebreaking endorsement is attached. The loss must be by "
            "theft following actual forcible and violent entry into the premises, or committed "
            "by a person (other than employees) feloniously concealed there. Theft by the "
            "insured's family, business staff, domestic servants or anyone lawfully on the "
            "premises is excluded, as is loss while the premises are unoccupied for more than 30 "
            "consecutive days unless the company's written consent was obtained and any extra "
            "premium paid. Money, securities, stamps, documents of title and business books are "
            "not covered unless specifically included in the Schedule."
        ),
        "answer_changed": "Question reworded to the assignment sample query; added the "
        "money/securities exclusion from the same clause.",
        "contexts": [
            H_BURGLARY_COVER,
            H_BURGLARY_FAMILY,
            H_UNOCCUPIED,
            c(
                "H", 12,
                "money, securities for money, stamps, documents of title or business books unless "
                "specifically included in the Schedule",
            ),
        ],
        "notes": ["Home quotes keep the OCR spelling 'theff' (theft)."],
    },
    # ---- unanswerable (5) ----
    {"src": "Q041", "contexts": [I_MED_LIMIT]},
    {
        "src": "Q042",
        "contexts": [c(
            "D", 8,
            "the sum covered mentioned in the attached policy schedule for this specific cover "
            "being the limit subject to the applicable deductible excess",
        )],
    },
    {
        "src": None,
        "sample": "S09",
        "replaces": "Q043",
        "category": "unanswerable",
        "question": SAMPLE_QUERIES["S09"],
        "answer": (
            "The supplied travel policy wordings do not mention spacecraft or any cover for "
            "damage to one; baggage and property benefits relate to the insured's own baggage "
            "and personal items. The system should say the documents do not provide this "
            "information and abstain rather than guess."
        ),
        "absent_terms": ["spacecraft", "space craft", "spaceship", "outer space"],
    },
    {"src": "Q044"},
    {"src": "Q045"},
    # ---- irrelevant (5) ----
    {
        "src": None,
        "sample": "S10",
        "replaces": "Q046",
        "category": "irrelevant",
        "question": SAMPLE_QUERIES["S10"],
        "answer": (
            "This is outside the scope of the insurance policy documents. The system should say "
            "it cannot provide live cryptocurrency prices and must not fabricate one."
        ),
        "absent_terms": ["bitcoin", "cryptocurrency"],
    },
    {"src": "Q047"},
    {"src": "Q048"},
    {"src": "Q049"},
    {"src": "Q050"},
]

# Dev split: tau/prompt calibration only, disjoint from TEST. Mostly the benchmark
# items displaced by the sample queries, plus two new abstention questions.
DEV: list[dict] = [
    {
        "src": "Q002",
        "contexts": [
            c("D", 1, "The maximum duration of anyone Covered Trip must not exceed 7 days"),
            D_PERIOD,
        ],
    },
    {"src": "Q017", "contexts": [D_DELAY_2H]},
    {
        "src": "Q021",
        "contexts": [
            c(
                "I", 1,
                "An ongoing injury, medical or dental condition of which the Insured is aware, or "
                "related complication the Insured has, or the symptoms of which the Insured is "
                "aware",
            ),
            c("I", 1, "Any condition for which the Insured takes prescribed medicine"),
            c("I", 1, "Any condition for which the Insured has had surgery"),
            c("I", 1, "Any condition for which the Insured see a medical specialist"),
        ],
    },
    {
        "src": "Q026",
        "answer": (
            "The domestic policy allows a maximum of 7 consecutive days. The international policy "
            "allows up to 62 or 92 consecutive days depending on the purchased programme; the "
            "individual programme must be identified from the schedule."
        ),
        "answer_changed": "Removed 'review states' hedging; international page now checked.",
        "contexts": [D_PERIOD, I_GEO_PERIOD],
    },
    {"src": "Q034", "contexts": [D_EYE, P_TOTAL, P_PERMANENT]},
    {
        "src": "Q039",
        "answer": (
            "It covers loss or damage to insured property directly caused by impact with road "
            "vehicles, horses or cattle. It excludes impact by road vehicles, horses and cattle "
            "belonging to and under the control of the insured and persons in his employment."
        ),
        "answer_changed": "The PDF says 'belonging to and under the control of', not 'or'.",
        "contexts": [
            c("H", 6, "directly caused by impact with road vehicles, horses or cattles"),
            c(
                "H", 6,
                "This insurance does not cover any loss or damage caused by impact with road "
                "vehicles, horses and cattles belonging to and under the control of the insured "
                "and persons in his employment.",
            ),
        ],
    },
    {"src": "Q043", "contexts": [I_GEO_PERIOD]},
    {
        "src": None,
        "category": "unanswerable",
        "question": (
            "Which surveyor has been assigned to inspect a particular insured's damaged motor car?"
        ),
        "answer": (
            "The policy wordings do not name surveyors or claim handlers for individual claims. "
            "The system should abstain and refer the user to the insurer's claims department."
        ),
        "absent_terms": ["surveyor"],
    },
    {"src": "Q046"},
    {
        "src": None,
        "category": "irrelevant",
        "question": "What is the capital of Australia?",
        "answer": (
            "This is unrelated to the insurance policy documents. The system should identify it "
            "as out of scope."
        ),
    },
]
