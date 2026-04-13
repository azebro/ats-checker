from __future__ import annotations

from dataclasses import dataclass

from rapidfuzz import fuzz
from rapidfuzz import process as rfprocess


@dataclass(frozen=True, slots=True)
class SOCOccupation:
    code: str
    title: str
    group: str
    description: str = ""


# ---------------------------------------------------------------------------
# UK SOC 2020 bootstrap — ~100 representative occupations across 9 groups.
# Production will load the full SOC 2020 dataset from a managed store.
# ---------------------------------------------------------------------------
_SOC_OCCUPATIONS: list[dict[str, str]] = [
    # Group 1 — Managers, Directors and Senior Officials
    {
        "code": "1115",
        "title": "Chief executives and senior officials",
        "group": "1",
        "description": "Plan, direct and coordinate organisations.",
    },
    {
        "code": "1121",
        "title": "Production managers and directors in manufacturing",
        "group": "1",
        "description": "Plan and organise manufacturing production.",
    },
    {
        "code": "1131",
        "title": "Financial managers and directors",
        "group": "1",
        "description": "Plan and direct financial operations.",
    },
    {
        "code": "1132",
        "title": "Marketing and sales directors",
        "group": "1",
        "description": "Plan and direct marketing/sales strategy.",
    },
    {
        "code": "1133",
        "title": "Purchasing managers and directors",
        "group": "1",
        "description": "Plan and direct procurement operations.",
    },
    {
        "code": "1136",
        "title": "Information technology and telecommunications directors",
        "group": "1",
        "description": "Direct IT and telecoms strategy.",
    },
    {
        "code": "1139",
        "title": "Functional managers and directors n.e.c.",
        "group": "1",
        "description": "Manage business functions not elsewhere classified.",
    },
    {
        "code": "1150",
        "title": "Financial institution managers and directors",
        "group": "1",
        "description": "Manage financial institution operations.",
    },
    {
        "code": "1161",
        "title": "Managers and directors in transport and logistics",
        "group": "1",
        "description": "Manage logistics and transport.",
    },
    {
        "code": "1172",
        "title": "Senior police officers",
        "group": "1",
        "description": "Direct police operations.",
    },
    {
        "code": "1184",
        "title": "Health services and public health managers and directors",
        "group": "1",
        "description": "Manage healthcare delivery.",
    },
    # Group 2 — Professional Occupations
    {
        "code": "2111",
        "title": "Chemical scientists",
        "group": "2",
        "description": "Conduct chemical research and analysis.",
    },
    {
        "code": "2112",
        "title": "Biological scientists and biochemists",
        "group": "2",
        "description": "Study living organisms and biological systems.",
    },
    {
        "code": "2113",
        "title": "Physical scientists",
        "group": "2",
        "description": "Research physical phenomena.",
    },
    {
        "code": "2121",
        "title": "Civil engineers",
        "group": "2",
        "description": "Design and construct infrastructure.",
    },
    {
        "code": "2122",
        "title": "Mechanical engineers",
        "group": "2",
        "description": "Design and develop mechanical systems.",
    },
    {
        "code": "2123",
        "title": "Electrical engineers",
        "group": "2",
        "description": "Design electrical systems.",
    },
    {
        "code": "2124",
        "title": "Electronics engineers",
        "group": "2",
        "description": "Design electronic systems.",
    },
    {
        "code": "2126",
        "title": "Design and development engineers",
        "group": "2",
        "description": "Design and develop engineering solutions.",
    },
    {
        "code": "2133",
        "title": "IT specialist managers",
        "group": "2",
        "description": "Manage IT applications and infrastructure.",
    },
    {
        "code": "2134",
        "title": "IT project and programme managers",
        "group": "2",
        "description": "Manage IT projects and programmes.",
    },
    {
        "code": "2135",
        "title": "IT business analysts, architects and systems designers",
        "group": "2",
        "description": "Analyse business needs and design IT systems.",
    },
    {
        "code": "2136",
        "title": "Programmers and software development professionals",
        "group": "2",
        "description": "Design, develop and test software.",
    },
    {
        "code": "2137",
        "title": "Web design and development professionals",
        "group": "2",
        "description": "Design web applications.",
    },
    {
        "code": "2139",
        "title": "IT and telecommunications professionals n.e.c.",
        "group": "2",
        "description": "Provide IT and telecoms expertise.",
    },
    {
        "code": "2141",
        "title": "Conservation professionals",
        "group": "2",
        "description": "Conserve natural environments.",
    },
    {
        "code": "2142",
        "title": "Environment professionals",
        "group": "2",
        "description": "Monitor and protect the environment.",
    },
    {
        "code": "2150",
        "title": "Research and development managers",
        "group": "2",
        "description": "Plan and direct R&D programmes.",
    },
    {
        "code": "2211",
        "title": "Medical practitioners",
        "group": "2",
        "description": "Diagnose and treat medical conditions.",
    },
    {
        "code": "2212",
        "title": "Psychologists",
        "group": "2",
        "description": "Study and treat psychological conditions.",
    },
    {
        "code": "2213",
        "title": "Pharmacists",
        "group": "2",
        "description": "Dispense medicines and provide pharmacy services.",
    },
    {
        "code": "2214",
        "title": "Dental practitioners",
        "group": "2",
        "description": "Diagnose and treat dental conditions.",
    },
    {
        "code": "2215",
        "title": "Veterinarians",
        "group": "2",
        "description": "Diagnose and treat animal conditions.",
    },
    {
        "code": "2221",
        "title": "Chartered and certified accountants",
        "group": "2",
        "description": "Provide professional accounting services.",
    },
    {
        "code": "2222",
        "title": "Management consultants and business analysts",
        "group": "2",
        "description": "Advise organisations on strategy and operations.",
    },
    {
        "code": "2223",
        "title": "Market research analysts",
        "group": "2",
        "description": "Gather and analyse market data.",
    },
    {
        "code": "2231",
        "title": "Nurses",
        "group": "2",
        "description": "Provide professional nursing care.",
    },
    {"code": "2232", "title": "Midwives", "group": "2", "description": "Provide maternity care."},
    {
        "code": "2241",
        "title": "Barristers and judges",
        "group": "2",
        "description": "Provide legal advocacy and judgement.",
    },
    {"code": "2242", "title": "Solicitors", "group": "2", "description": "Provide legal services."},
    {
        "code": "2311",
        "title": "Higher education teaching professionals",
        "group": "2",
        "description": "Teach at university level.",
    },
    {
        "code": "2312",
        "title": "Further education teaching professionals",
        "group": "2",
        "description": "Teach in further education.",
    },
    {
        "code": "2314",
        "title": "Secondary education teaching professionals",
        "group": "2",
        "description": "Teach secondary school students.",
    },
    {
        "code": "2315",
        "title": "Primary and nursery education teaching professionals",
        "group": "2",
        "description": "Teach primary and nursery pupils.",
    },
    # Group 3 — Associate Professional and Technical Occupations
    {
        "code": "3111",
        "title": "Laboratory technicians",
        "group": "3",
        "description": "Perform laboratory tests and procedures.",
    },
    {
        "code": "3113",
        "title": "Engineering technicians",
        "group": "3",
        "description": "Provide engineering technical support.",
    },
    {
        "code": "3114",
        "title": "Building and civil engineering technicians",
        "group": "3",
        "description": "Support construction projects.",
    },
    {
        "code": "3116",
        "title": "Planning, process and production technicians",
        "group": "3",
        "description": "Support manufacturing processes.",
    },
    {
        "code": "3131",
        "title": "IT operations technicians",
        "group": "3",
        "description": "Maintain IT systems and networks.",
    },
    {
        "code": "3132",
        "title": "IT user support technicians",
        "group": "3",
        "description": "Provide IT support to users.",
    },
    {
        "code": "3213",
        "title": "Paramedics",
        "group": "3",
        "description": "Provide emergency medical care.",
    },
    {
        "code": "3218",
        "title": "Medical and dental technicians",
        "group": "3",
        "description": "Provide technical support to medical/dental staff.",
    },
    {"code": "3411", "title": "Artists", "group": "3", "description": "Create visual art."},
    {
        "code": "3415",
        "title": "Musicians",
        "group": "3",
        "description": "Perform and compose music.",
    },
    {
        "code": "3421",
        "title": "Graphic designers",
        "group": "3",
        "description": "Create visual design solutions.",
    },
    {
        "code": "3422",
        "title": "Product, clothing and related designers",
        "group": "3",
        "description": "Design commercial products.",
    },
    # Group 4 — Administrative and Secretarial Occupations
    {
        "code": "4112",
        "title": "National government administrative occupations",
        "group": "4",
        "description": "Perform administrative duties in government.",
    },
    {
        "code": "4121",
        "title": "Credit controllers",
        "group": "4",
        "description": "Manage credit control processes.",
    },
    {
        "code": "4122",
        "title": "Book-keepers, payroll managers and wages clerks",
        "group": "4",
        "description": "Maintain financial records.",
    },
    {
        "code": "4131",
        "title": "Records clerks and assistants",
        "group": "4",
        "description": "Maintain records and filing systems.",
    },
    {
        "code": "4133",
        "title": "Human resources administrative occupations",
        "group": "4",
        "description": "Provide HR administrative support.",
    },
    {
        "code": "4151",
        "title": "Sales administrators",
        "group": "4",
        "description": "Administer sales operations.",
    },
    {
        "code": "4161",
        "title": "Office managers",
        "group": "4",
        "description": "Manage office operations.",
    },
    {
        "code": "4162",
        "title": "Data entry administrators",
        "group": "4",
        "description": "Input data into computer systems.",
    },
    {
        "code": "4211",
        "title": "Medical secretaries",
        "group": "4",
        "description": "Provide secretarial support in healthcare.",
    },
    {
        "code": "4214",
        "title": "Company secretaries",
        "group": "4",
        "description": "Provide corporate governance support.",
    },
    {
        "code": "4216",
        "title": "Receptionists",
        "group": "4",
        "description": "Provide front-desk reception services.",
    },
    # Group 5 — Skilled Trades Occupations
    {
        "code": "5111",
        "title": "Farmers",
        "group": "5",
        "description": "Manage agricultural production.",
    },
    {
        "code": "5211",
        "title": "Smiths and forge workers",
        "group": "5",
        "description": "Work with metals by forging.",
    },
    {
        "code": "5215",
        "title": "Welding trades",
        "group": "5",
        "description": "Join metals by welding.",
    },
    {
        "code": "5223",
        "title": "Metal working production and maintenance fitters",
        "group": "5",
        "description": "Fit and maintain metalwork machinery.",
    },
    {
        "code": "5231",
        "title": "Vehicle technicians, mechanics and electricians",
        "group": "5",
        "description": "Repair and maintain vehicles.",
    },
    {
        "code": "5241",
        "title": "Electricians and electrical fitters",
        "group": "5",
        "description": "Install and maintain electrical systems.",
    },
    {
        "code": "5312",
        "title": "Bricklayers and masons",
        "group": "5",
        "description": "Lay bricks and build masonry structures.",
    },
    {
        "code": "5314",
        "title": "Plumbers, heating and ventilating engineers",
        "group": "5",
        "description": "Install and repair plumbing/heating.",
    },
    {
        "code": "5315",
        "title": "Carpenters and joiners",
        "group": "5",
        "description": "Construct and repair wooden structures.",
    },
    {
        "code": "5316",
        "title": "Glaziers, window fabricators and fitters",
        "group": "5",
        "description": "Install glass and window components.",
    },
    {
        "code": "5411",
        "title": "Weavers and knitters",
        "group": "5",
        "description": "Produce woven and knitted textiles.",
    },
    # Group 6 — Caring, Leisure and Other Service Occupations
    {
        "code": "6111",
        "title": "Nursing auxiliaries and assistants",
        "group": "6",
        "description": "Assist qualified nursing staff.",
    },
    {
        "code": "6121",
        "title": "Nursery nurses and assistants",
        "group": "6",
        "description": "Care for young children.",
    },
    {
        "code": "6123",
        "title": "Teaching assistants",
        "group": "6",
        "description": "Assist teachers in classrooms.",
    },
    {
        "code": "6131",
        "title": "Care workers and home carers",
        "group": "6",
        "description": "Provide domiciliary care.",
    },
    {
        "code": "6139",
        "title": "Caring personal services n.e.c.",
        "group": "6",
        "description": "Provide personal care services.",
    },
    {
        "code": "6211",
        "title": "Sports and leisure assistants",
        "group": "6",
        "description": "Support sports and leisure activities.",
    },
    {
        "code": "6214",
        "title": "Air travel assistants",
        "group": "6",
        "description": "Assist airline passengers.",
    },
    {
        "code": "6231",
        "title": "Housekeepers and related occupations",
        "group": "6",
        "description": "Manage household cleaning services.",
    },
    # Group 7 — Sales and Customer Service Occupations
    {
        "code": "7111",
        "title": "Sales and retail assistants",
        "group": "7",
        "description": "Sell goods to customers.",
    },
    {
        "code": "7112",
        "title": "Retail cashiers and check-out operators",
        "group": "7",
        "description": "Process retail transactions.",
    },
    {
        "code": "7113",
        "title": "Telephone salespersons",
        "group": "7",
        "description": "Sell products by telephone.",
    },
    {
        "code": "7114",
        "title": "Pharmacy and other dispensing assistants",
        "group": "7",
        "description": "Assist with dispensing tasks.",
    },
    {
        "code": "7125",
        "title": "Merchandisers and window dressers",
        "group": "7",
        "description": "Arrange and display merchandise.",
    },
    {
        "code": "7211",
        "title": "Call and contact centre occupations",
        "group": "7",
        "description": "Handle customer calls and queries.",
    },
    {
        "code": "7213",
        "title": "Debt, rent and other cash collectors",
        "group": "7",
        "description": "Collect payments.",
    },
    # Group 8 — Process, Plant and Machine Operatives
    {
        "code": "8111",
        "title": "Food, drink and tobacco process operatives",
        "group": "8",
        "description": "Operate food processing machinery.",
    },
    {
        "code": "8117",
        "title": "Textile process operatives",
        "group": "8",
        "description": "Operate textile machinery.",
    },
    {
        "code": "8121",
        "title": "Paper and wood machine operatives",
        "group": "8",
        "description": "Operate paper and wood machinery.",
    },
    {
        "code": "8125",
        "title": "Metal working machine operatives",
        "group": "8",
        "description": "Operate metalworking machines.",
    },
    {
        "code": "8131",
        "title": "Assemblers (vehicles and metal goods)",
        "group": "8",
        "description": "Assemble metal and vehicle components.",
    },
    {
        "code": "8141",
        "title": "Scaffolders, stagers and riggers",
        "group": "8",
        "description": "Erect scaffolding and rigging.",
    },
    {
        "code": "8211",
        "title": "Large goods vehicle drivers",
        "group": "8",
        "description": "Drive large goods vehicles.",
    },
    {"code": "8212", "title": "Van drivers", "group": "8", "description": "Drive delivery vans."},
    {
        "code": "8213",
        "title": "Bus and coach drivers",
        "group": "8",
        "description": "Drive buses and coaches.",
    },
    {
        "code": "8214",
        "title": "Taxi and cab drivers and chauffeurs",
        "group": "8",
        "description": "Drive taxis and private vehicles.",
    },
    # Group 9 — Elementary Occupations
    {
        "code": "9111",
        "title": "Farm workers",
        "group": "9",
        "description": "Perform manual farming tasks.",
    },
    {
        "code": "9120",
        "title": "Elementary construction occupations",
        "group": "9",
        "description": "Perform labouring on construction sites.",
    },
    {
        "code": "9132",
        "title": "Industrial cleaning process occupations",
        "group": "9",
        "description": "Clean industrial premises.",
    },
    {
        "code": "9211",
        "title": "Postal workers, mail sorters and messengers",
        "group": "9",
        "description": "Sort and deliver mail.",
    },
    {
        "code": "9219",
        "title": "Elementary administration occupations n.e.c.",
        "group": "9",
        "description": "Perform basic administration.",
    },
    {"code": "9231", "title": "Window cleaners", "group": "9", "description": "Clean windows."},
    {
        "code": "9233",
        "title": "Cleaners and domestics",
        "group": "9",
        "description": "Perform cleaning duties.",
    },
    {
        "code": "9241",
        "title": "Security guards and related occupations",
        "group": "9",
        "description": "Provide security services.",
    },
    {
        "code": "9249",
        "title": "Elementary security occupations n.e.c.",
        "group": "9",
        "description": "Support security operations.",
    },
    {
        "code": "9260",
        "title": "Elementary storage occupations",
        "group": "9",
        "description": "Perform warehouse storage tasks.",
    },
    {
        "code": "9271",
        "title": "Hospital porters",
        "group": "9",
        "description": "Transport equipment and patients in hospitals.",
    },
    {
        "code": "9272",
        "title": "Kitchen and catering assistants",
        "group": "9",
        "description": "Assist in kitchens and catering.",
    },
]

_SOC_MAJOR_GROUPS: dict[str, str] = {
    "1": "Managers, Directors and Senior Officials",
    "2": "Professional Occupations",
    "3": "Associate Professional and Technical Occupations",
    "4": "Administrative and Secretarial Occupations",
    "5": "Skilled Trades Occupations",
    "6": "Caring, Leisure and Other Service Occupations",
    "7": "Sales and Customer Service Occupations",
    "8": "Process, Plant and Machine Operatives",
    "9": "Elementary Occupations",
}


class UKSOCIndex:
    """In-memory UK SOC 2020 occupation index with fuzzy search."""

    def __init__(self, occupations: list[SOCOccupation] | None = None) -> None:
        self._occupations: list[SOCOccupation] = []
        self._by_code: dict[str, SOCOccupation] = {}
        self._by_group: dict[str, list[SOCOccupation]] = {}
        self._titles: list[str] = []
        self._title_to_occ: dict[str, SOCOccupation] = {}
        self._load(occupations)

    def _load(self, occupations: list[SOCOccupation] | None) -> None:
        if occupations is None:
            source = [
                SOCOccupation(
                    code=entry["code"],
                    title=entry["title"],
                    group=entry["group"],
                    description=entry.get("description", ""),
                )
                for entry in _SOC_OCCUPATIONS
            ]
        else:
            source = occupations
        for occ in source:
            self._occupations.append(occ)
            self._by_code[occ.code] = occ
            grp = occ.group
            if grp not in self._by_group:
                self._by_group[grp] = []
            self._by_group[grp].append(occ)
            key = occ.title.lower()
            self._titles.append(key)
            self._title_to_occ[key] = occ

    def lookup(self, code: str) -> SOCOccupation | None:
        return self._by_code.get(code.strip())

    def search(self, query: str, limit: int = 5) -> list[SOCOccupation]:
        """Fuzzy search occupations by title."""
        cleaned = query.strip().lower()
        if not cleaned:
            return []

        matches = rfprocess.extract(
            cleaned,
            self._titles,
            scorer=fuzz.WRatio,
            limit=limit,
        )
        results: list[SOCOccupation] = []
        for title, score, _ in matches:
            if score < 50:
                continue
            results.append(self._title_to_occ[title])
        return results[:limit]

    def get_group(self, group_code: str) -> list[SOCOccupation]:
        """Return all occupations in a major/sub-major group."""
        return list(self._by_group.get(group_code.strip(), []))

    @staticmethod
    def major_group_name(group_code: str) -> str | None:
        return _SOC_MAJOR_GROUPS.get(group_code.strip())

    @property
    def occupations(self) -> list[SOCOccupation]:
        return list(self._occupations)
