"""Idempotent seed data for Nigerian Army reference structures."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.personnel import Corps, Department, OfficerType, Rank, Unit

OFFICER_TYPE_SEED: tuple[dict[str, str], ...] = (
    {
        "code": "REG",
        "name": "Regular Combatant",
        "description": "Commissioned through the Nigerian Defence Academy regular cadre.",
    },
    {
        "code": "REC",
        "name": "Recruit",
        "description": "Enlisted recruit undergoing basic military training.",
    },
    {
        "code": "DSSC",
        "name": "Direct Short Service Commission",
        "description": "Professionals commissioned directly into specialist appointments.",
    },
    {
        "code": "SSC",
        "name": "Short Service Commission",
        "description": "Officers serving on a fixed short service commission.",
    },
    {
        "code": "TERR",
        "name": "Territorial",
        "description": "Territorial force officers mobilized for limited service.",
    },
    {
        "code": "CONV",
        "name": "Converted",
        "description": "Soldiers converted to commissioned officer status.",
    },
)

RANK_SEED: tuple[dict[str, object], ...] = (
    {
        "code": "PTE",
        "title": "Private",
        "abbreviation": "Pte",
        "category": "non_commissioned",
        "precedence": 10,
    },
    {
        "code": "LCPL",
        "title": "Lance Corporal",
        "abbreviation": "LCpl",
        "category": "non_commissioned",
        "precedence": 20,
    },
    {
        "code": "CPL",
        "title": "Corporal",
        "abbreviation": "Cpl",
        "category": "non_commissioned",
        "precedence": 30,
    },
    {
        "code": "SGT",
        "title": "Sergeant",
        "abbreviation": "Sgt",
        "category": "non_commissioned",
        "precedence": 40,
    },
    {
        "code": "SSGT",
        "title": "Staff Sergeant",
        "abbreviation": "SSgt",
        "category": "non_commissioned",
        "precedence": 50,
    },
    {
        "code": "WO",
        "title": "Warrant Officer",
        "abbreviation": "WO",
        "category": "non_commissioned",
        "precedence": 60,
    },
    {
        "code": "2LT",
        "title": "Second Lieutenant",
        "abbreviation": "2Lt",
        "category": "commissioned",
        "precedence": 100,
    },
    {
        "code": "LT",
        "title": "Lieutenant",
        "abbreviation": "Lt",
        "category": "commissioned",
        "precedence": 110,
    },
    {
        "code": "CAPT",
        "title": "Captain",
        "abbreviation": "Capt",
        "category": "commissioned",
        "precedence": 120,
    },
    {
        "code": "MAJ",
        "title": "Major",
        "abbreviation": "Maj",
        "category": "commissioned",
        "precedence": 130,
    },
    {
        "code": "LTCOL",
        "title": "Lieutenant Colonel",
        "abbreviation": "Lt Col",
        "category": "commissioned",
        "precedence": 140,
    },
    {
        "code": "COL",
        "title": "Colonel",
        "abbreviation": "Col",
        "category": "commissioned",
        "precedence": 150,
    },
    {
        "code": "BRIGGEN",
        "title": "Brigadier General",
        "abbreviation": "Brig Gen",
        "category": "commissioned",
        "precedence": 160,
    },
    {
        "code": "MAJGEN",
        "title": "Major General",
        "abbreviation": "Maj Gen",
        "category": "commissioned",
        "precedence": 170,
    },
    {
        "code": "LTGEN",
        "title": "Lieutenant General",
        "abbreviation": "Lt Gen",
        "category": "commissioned",
        "precedence": 180,
    },
    {
        "code": "GEN",
        "title": "General",
        "abbreviation": "Gen",
        "category": "commissioned",
        "precedence": 190,
    },
)

CORPS_SEED: tuple[dict[str, str], ...] = (
    {
        "code": "INF",
        "name": "Nigerian Army Infantry Corps",
        "description": "The core manoeuvre arm of the Nigerian Army.",
    },
    {
        "code": "ARM",
        "name": "Nigerian Army Armoured Corps",
        "description": "Armoured warfare and mechanised manoeuvre.",
    },
    {
        "code": "ART",
        "name": "Nigerian Army Corps of Artillery",
        "description": "Indirect fire support and air defence artillery.",
    },
    {
        "code": "ENG",
        "name": "Nigerian Army Corps of Engineers",
        "description": "Combat engineering, construction, and infrastructure.",
    },
    {
        "code": "SIG",
        "name": "Nigerian Army Signals Corps",
        "description": "Communications, information systems, and cyber support.",
    },
    {
        "code": "INT",
        "name": "Nigerian Army Intelligence Corps",
        "description": "Military intelligence collection and analysis.",
    },
    {
        "code": "AVN",
        "name": "Nigerian Army Aviation Corps",
        "description": "Army aviation, air mobility, and aerial reconnaissance.",
    },
    {
        "code": "MED",
        "name": "Nigerian Army Medical Corps",
        "description": "Medical, dental, and health service support.",
    },
    {
        "code": "ORD",
        "name": "Nigerian Army Ordnance Corps",
        "description": "Weapons, ammunition, and equipment management.",
    },
    {
        "code": "EME",
        "name": "Nigerian Army Electrical and Mechanical Engineers",
        "description": "Equipment maintenance, recovery, and technical support.",
    },
    {
        "code": "ST",
        "name": "Nigerian Army Supply and Transport Corps",
        "description": "Logistics, supply, and transport operations.",
    },
    {
        "code": "MP",
        "name": "Nigerian Army Military Police Corps",
        "description": "Military policing, discipline, and prisoner administration.",
    },
    {
        "code": "EDN",
        "name": "Nigerian Army Education Corps",
        "description": "Education, training development, and academic support.",
    },
    {
        "code": "LEG",
        "name": "Nigerian Army Legal Corps",
        "description": "Legal advice, discipline, and military justice.",
    },
    {
        "code": "CHA",
        "name": "Nigerian Army Chaplain Corps",
        "description": "Religious affairs and pastoral support.",
    },
    {
        "code": "FIN",
        "name": "Nigerian Army Finance Corps",
        "description": "Pay, accounting, and financial administration.",
    },
    {
        "code": "PR",
        "name": "Nigerian Army Public Relations Corps",
        "description": "Public information and civil-military communication.",
    },
    {
        "code": "PT",
        "name": "Nigerian Army Physical Training Corps",
        "description": "Physical training, sports, and fitness standards.",
    },
    {
        "code": "BAND",
        "name": "Nigerian Army Band Corps",
        "description": "Ceremonial music and band support.",
    },
)

DEPARTMENT_SEED: tuple[dict[str, str], ...] = (
    {
        "code": "DAPP",
        "name": "Department of Army Policy and Plans",
        "description": "Strategy, policy, and force development.",
    },
    {
        "code": "DAO",
        "name": "Department of Army Operations",
        "description": "Operational planning, employment, and command coordination.",
    },
    {
        "code": "DAL",
        "name": "Department of Army Logistics",
        "description": "Logistics policy, sustainment, and equipment support.",
    },
    {
        "code": "DAA",
        "name": "Department of Army Administration",
        "description": "Personnel administration, welfare, and manpower.",
    },
    {
        "code": "DAT",
        "name": "Department of Army Training",
        "description": "Training policy, standards, and course management.",
    },
    {
        "code": "DCMA",
        "name": "Department of Civil-Military Affairs",
        "description": "Civil-military cooperation and community engagement.",
    },
    {
        "code": "DOF",
        "name": "Department of Finance",
        "description": "Budget, finance, and accounting oversight.",
    },
    {
        "code": "DPM",
        "name": "Department of Personnel Management",
        "description": "Officer and soldier career management.",
    },
)

UNIT_SEED: tuple[dict[str, str], ...] = (
    {
        "code": "ARMYHQ",
        "name": "Army Headquarters",
        "unit_type": "headquarters",
        "location": "Abuja",
        "parent": "",
    },
    {
        "code": "TRADOC",
        "name": "Training and Doctrine Command",
        "unit_type": "command",
        "location": "Minna",
        "parent": "ARMYHQ",
    },
    {
        "code": "AHQGAR",
        "name": "Army Headquarters Garrison",
        "unit_type": "garrison",
        "location": "Abuja",
        "parent": "ARMYHQ",
    },
    {
        "code": "1DIV",
        "name": "1 Division",
        "unit_type": "division",
        "location": "Kaduna",
        "parent": "ARMYHQ",
    },
    {
        "code": "2DIV",
        "name": "2 Division",
        "unit_type": "division",
        "location": "Ibadan",
        "parent": "ARMYHQ",
    },
    {
        "code": "3DIV",
        "name": "3 Division",
        "unit_type": "division",
        "location": "Jos",
        "parent": "ARMYHQ",
    },
    {
        "code": "6DIV",
        "name": "6 Division",
        "unit_type": "division",
        "location": "Port Harcourt",
        "parent": "ARMYHQ",
    },
    {
        "code": "8DIV",
        "name": "8 Division",
        "unit_type": "division",
        "location": "Sokoto",
        "parent": "ARMYHQ",
    },
    {
        "code": "81DIV",
        "name": "81 Division",
        "unit_type": "division",
        "location": "Lagos",
        "parent": "ARMYHQ",
    },
    {
        "code": "82DIV",
        "name": "82 Division",
        "unit_type": "division",
        "location": "Enugu",
        "parent": "ARMYHQ",
    },
    {
        "code": "NDA",
        "name": "Nigerian Defence Academy",
        "unit_type": "institution",
        "location": "Kaduna",
        "parent": "",
    },
    {
        "code": "AWCN",
        "name": "Army War College Nigeria",
        "unit_type": "institution",
        "location": "Abuja",
        "parent": "",
    },
    {
        "code": "NACOL",
        "name": "Nigerian Army College of Logistics",
        "unit_type": "institution",
        "location": "Lagos",
        "parent": "",
    },
    {
        "code": "NARC",
        "name": "Nigerian Army Resource Centre",
        "unit_type": "institution",
        "location": "Abuja",
        "parent": "",
    },
)


@dataclass(frozen=True, slots=True)
class ReferenceSummary:
    ranks: int
    corps: int
    departments: int
    units: int
    officer_types: int


async def seed_reference_data(session: AsyncSession) -> ReferenceSummary:
    """Upsert ranks, corps, departments, formations, and officer types by stable codes."""
    ranks = {rank.code: rank for rank in (await session.scalars(select(Rank))).all()}
    for entry in RANK_SEED:
        code = str(entry["code"])
        rank = ranks.get(code)
        if rank is None:
            rank = Rank(code=code)
            ranks[code] = rank
            session.add(rank)
        rank.title = str(entry["title"])
        rank.abbreviation = str(entry["abbreviation"])
        rank.category = str(entry["category"])
        rank.precedence = int(entry["precedence"])  # type: ignore[arg-type]

    corps_by_code = {corps.code: corps for corps in (await session.scalars(select(Corps))).all()}
    for entry in CORPS_SEED:
        corps = corps_by_code.get(entry["code"])
        if corps is None:
            corps = Corps(code=entry["code"])
            corps_by_code[entry["code"]] = corps
            session.add(corps)
        corps.name = entry["name"]
        corps.description = entry["description"]

    departments = {
        department.code: department
        for department in (await session.scalars(select(Department))).all()
    }
    for entry in DEPARTMENT_SEED:
        department = departments.get(entry["code"])
        if department is None:
            department = Department(code=entry["code"])
            departments[entry["code"]] = department
            session.add(department)
        department.name = entry["name"]
        department.description = entry["description"]

    units = {unit.code: unit for unit in (await session.scalars(select(Unit))).all()}
    for entry in UNIT_SEED:
        unit = units.get(entry["code"])
        if unit is None:
            unit = Unit(code=entry["code"])
            units[entry["code"]] = unit
            session.add(unit)
        unit.name = entry["name"]
        unit.unit_type = entry["unit_type"]
        unit.location = entry["location"]

    officer_types = {
        officer_type.code: officer_type
        for officer_type in (await session.scalars(select(OfficerType))).all()
    }
    for entry in OFFICER_TYPE_SEED:
        officer_type = officer_types.get(entry["code"])
        if officer_type is None:
            officer_type = OfficerType(code=entry["code"])
            officer_types[entry["code"]] = officer_type
            session.add(officer_type)
        officer_type.name = entry["name"]
        officer_type.description = entry["description"]
        officer_type.is_active = True

    await session.flush()

    for entry in UNIT_SEED:
        parent_code = entry["parent"]
        units[entry["code"]].parent_unit_id = units[parent_code].id if parent_code else None

    await session.flush()
    return ReferenceSummary(
        ranks=len(RANK_SEED),
        corps=len(CORPS_SEED),
        departments=len(DEPARTMENT_SEED),
        units=len(UNIT_SEED),
        officer_types=len(OFFICER_TYPE_SEED),
    )
