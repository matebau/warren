"""Deterministic 60-day synthetic Google Calendar & Neptun mock data generator.

Generates ``google_calendars.json`` and ``google_events.json`` in Google Calendar
API v3 format covering 60 days (``2026-11-01`` through ``2026-12-30``,
``Europe/Budapest`` ``+01:00``) for a Hungarian physics student across four
distinct behavioral phases:

  1. Phase 1 (2026-11-01 .. 2026-11-21, Weeks 1-3): Normal Semester
  2. Phase 2 (2026-11-22 .. 2026-12-05, Weeks 4-5): ZH / Midterm Crunch
  3. Phase 3 (2026-12-06 .. 2026-12-19, Weeks 6-7): Exam Period (Vizsgaidoszak)
  4. Phase 4 (2026-12-20 .. 2026-12-30, Weeks 8-9): Post-Exam Recovery & Holiday

Pure Python standard library only. Re-running always produces identical output.
"""

from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

TZ_NAME = "Europe/Budapest"
TZ_OFFSET = "+01:00"  # Nov-Dec is winter CET (UTC+1) in Budapest

PRIMARY_CAL_ID = "primary"
NEPTUN_CAL_ID = "neptun_orarend@group.calendar.google.com"

START_DATE = date(2026, 11, 1)
NUM_DAYS = 60  # 2026-11-01 .. 2026-12-30 inclusive


def _timed_event(
    event_id: str,
    day: date,
    start_hm: str,
    end_hm: str,
    summary: str,
    description: str = "",
    location: str = "",
) -> dict[str, Any]:
    return {
        "kind": "calendar#event",
        "id": event_id,
        "status": "confirmed",
        "summary": summary,
        "description": description,
        "location": location,
        "start": {
            "dateTime": f"{day.isoformat()}T{start_hm}:00{TZ_OFFSET}",
            "timeZone": TZ_NAME,
        },
        "end": {
            "dateTime": f"{day.isoformat()}T{end_hm}:00{TZ_OFFSET}",
            "timeZone": TZ_NAME,
        },
    }


def _all_day_event(
    event_id: str,
    day: date,
    summary: str,
    description: str = "",
    location: str = "",
) -> dict[str, Any]:
    next_day = day + timedelta(days=1)
    return {
        "kind": "calendar#event",
        "id": event_id,
        "status": "confirmed",
        "summary": summary,
        "description": description,
        "location": location,
        "start": {"date": day.isoformat()},
        "end": {"date": next_day.isoformat()},
    }


def build_calendars_payload() -> dict[str, Any]:
    """Return Google Calendar API v3 ``calendarList`` fixture."""
    return {
        "kind": "calendar#calendarList",
        "etag": '"mock-calendar-list-v2"',
        "items": [
            {
                "kind": "calendar#calendarListEntry",
                "id": PRIMARY_CAL_ID,
                "summary": "Attila - Személyes & Munka",
                "description": "Személyes programok, diákmunka műszakok, tanulás és határidők",
                "timeZone": TZ_NAME,
                "primary": True,
                "selected": True,
                "accessRole": "owner",
                "backgroundColor": "#f59e0b",
            },
            {
                "kind": "calendar#calendarListEntry",
                "id": NEPTUN_CAL_ID,
                "summary": "Neptun - Fizika Órarend",
                "description": "Neptunból feliratkozott egyetemi órák, laborok, ZH-k és vizsgák",
                "timeZone": TZ_NAME,
                "primary": False,
                "selected": True,
                "accessRole": "reader",
                "backgroundColor": "#2563eb",
            },
        ],
    }


def _add_regular_neptun_classes(
    neptun_items: list[dict[str, Any]],
    day: date,
    *,
    skip_slots: set[str] | None = None,
) -> None:
    """Append standard weekly ELTE physics Neptun classes for Mon-Fri."""
    skip = skip_slots or set()
    wd = day.weekday()
    tag = day.strftime("%Y%m%d")

    if wd == 0:  # Monday
        if "mon_ed" not in skip:
            neptun_items.append(
                _timed_event(
                    f"neptun_{tag}_ed_01",
                    day,
                    "08:00",
                    "10:00",
                    "Elektrodinamika előadás",
                    "FIZ-303 Elektromágneses mezők és hullámok",
                    "Északi Tömb 0.83",
                )
            )
        if "mon_labsem" not in skip:
            neptun_items.append(
                _timed_event(
                    f"neptun_{tag}_labsem_02",
                    day,
                    "10:15",
                    "12:00",
                    "Kísérleti fizika szeminárium",
                    "FIZ-306 Mérési módszerek és hibaszámítás",
                    "Északi Tömb 1.71",
                )
            )
    elif wd == 1:  # Tuesday
        if "tue_qm" not in skip:
            neptun_items.append(
                _timed_event(
                    f"neptun_{tag}_qm_01",
                    day,
                    "08:15",
                    "10:00",
                    "Kvantummechanika előadás",
                    "FIZ-301 Kvantummechanika I.",
                    "Északi Tömb 0.83",
                )
            )
        if "tue_lab" not in skip:
            neptun_items.append(
                _timed_event(
                    f"neptun_{tag}_lab_02",
                    day,
                    "10:15",
                    "13:15",
                    "Kísérleti fizika labor",
                    "FIZ-305 Optikai és modern fizikai mérések",
                    "Északi Tömb Labor 2.15",
                )
            )
    elif wd == 2:  # Wednesday
        if "wed_stat" not in skip:
            neptun_items.append(
                _timed_event(
                    f"neptun_{tag}_stat_01",
                    day,
                    "10:00",
                    "12:00",
                    "Statisztikus fizika szeminárium",
                    "FIZ-312 Kanonikus sokaság feladatmegoldás",
                    "Északi Tömb 1.71",
                )
            )
    elif wd == 3:  # Thursday
        if "thu_ed" not in skip:
            neptun_items.append(
                _timed_event(
                    f"neptun_{tag}_ed_gyak_01",
                    day,
                    "08:30",
                    "10:30",
                    "Elektrodinamika gyakorlat",
                    "FIZ-304 Maxwell-egyenletek számolási gyakorlat",
                    "Északi Tömb 0.81 (Ortvay terem)",
                )
            )
        if "thu_comp" not in skip:
            neptun_items.append(
                _timed_event(
                    f"neptun_{tag}_comp_02",
                    day,
                    "11:00",
                    "13:00",
                    "Számítógépes fizika gyakorlat",
                    "FIZ-318 Numerikus differenciálegyenletek Pythonban",
                    "Északi Tömb Gépterem 4.12",
                )
            )
    elif wd == 4:  # Friday
        if "fri_qm" not in skip:
            neptun_items.append(
                _timed_event(
                    f"neptun_{tag}_qm_gyak_01",
                    day,
                    "09:00",
                    "11:00",
                    "Kvantummechanika gyakorlat",
                    "FIZ-302 Perturbációszámítás és operátoralgebra",
                    "Északi Tömb 2.54",
                )
            )


def _populate_phase_1_normal(
    day: date,
    week_idx: int,
    primary_items: list[dict[str, Any]],
    neptun_items: list[dict[str, Any]],
) -> None:
    """Phase 1 (2026-11-01 .. 2026-11-21): Normal semester rhythm."""
    wd = day.weekday()
    tag = day.strftime("%Y%m%d")

    _add_regular_neptun_classes(neptun_items, day)

    if wd == 0:  # Monday: classes (3h45m) + work (3h) = 6h45m
        primary_items.append(
            _timed_event(
                f"gcal_{tag}_work_01",
                day,
                "13:30",
                "16:30",
                "Diákmunka - Kutatócsoport",
                "Mérési adatok elemzése és heti szinkron",
                "ELTE Északi Tömb, Fizikai Intézet 3.40",
            )
        )
        if week_idx % 2 == 1:
            primary_items.append(
                _timed_event(
                    f"gcal_{tag}_gym_02",
                    day,
                    "18:00",
                    "19:00",
                    "Konditerem - Erősítés",
                    "Hétindító felsőtest edzés",
                    "ELTE BEAC Edzőterem",
                )
            )
    elif wd == 1:  # Tuesday: classes (4h45m) + run (1h) = 5h45m
        primary_items.append(
            _timed_event(
                f"gcal_{tag}_run_01",
                day,
                "17:30",
                "18:30",
                "Edzés / Futás - Margitsziget",
                "Könnyű 6 km esti futás",
                "Margitsziget futókör",
            )
        )
    elif wd == 2:  # Wednesday: class (2h) + work (3h) + optional coffee = 5h
        primary_items.append(
            _timed_event(
                f"gcal_{tag}_work_01",
                day,
                "13:30",
                "16:30",
                "Diákmunka - Adatfeldolgozás",
                "Spektroszkópiai adatsor tisztítása és grafikonok",
                "Home Office",
            )
        )
        if week_idx == 2:
            primary_items.append(
                _timed_event(
                    f"gcal_{tag}_social_02",
                    day,
                    "18:00",
                    "19:30",
                    "Vacsora barátokkal",
                    "Közös főzés az évfolyamtársakkal",
                    "Budapest XI. kerület",
                )
            )
    elif wd == 3:  # Thursday: classes (4h) + work/consult (2.5h) = 6h30m
        if week_idx in (1, 3):
            primary_items.append(
                _timed_event(
                    f"gcal_{tag}_work_01",
                    day,
                    "14:00",
                    "16:30",
                    "Diákmunka - Kutatócsoport",
                    "Szimulációs szkriptek tesztelése",
                    "ELTE Északi Tömb, Fizikai Intézet 3.40",
                )
            )
        else:
            primary_items.append(
                _timed_event(
                    f"gcal_{tag}_consult_01",
                    day,
                    "14:00",
                    "15:30",
                    "Konzultáció - Témavezetővel",
                    "Féléves kutatási mérföldkövek átbeszélése",
                    "Fizikai Intézet 3.42",
                )
            )
        primary_items.append(
            _timed_event(
                f"gcal_{tag}_gym_02",
                day,
                "18:00",
                "19:00",
                "Edzés / Futás - Kopaszi-gát",
                "5 km tempófutás",
                "Kopaszi-gát",
            )
        )
    elif wd == 4:  # Friday: class (2h) + light afternoon + run = 3h30m
        if day == date(2026, 11, 13):
            primary_items.append(
                _all_day_event(
                    f"gcal_{tag}_allday_01",
                    day,
                    "Laborjegyzőkönyv leadási határidő",
                    "Egész napos emlékeztető - optika mérés feltöltése Moodle-be",
                    "Online / Moodle",
                )
            )
        primary_items.append(
            _timed_event(
                f"gcal_{tag}_consult_01",
                day,
                "11:30",
                "12:30",
                "Konzultáció - Laborjegyzőkönyv",
                "Hibaszámítás és grafikonok ellenőrzése",
                "Online / Teams",
            )
        )
        primary_items.append(
            _timed_event(
                f"gcal_{tag}_run_02",
                day,
                "16:30",
                "17:30",
                "Konditerem - Nyújtás és core",
                "Péntek délutáni levezetés",
                "ELTE BEAC Edzőterem",
            )
        )
    elif wd == 5:  # Saturday: morning run + wide free weekend
        primary_items.append(
            _timed_event(
                f"gcal_{tag}_run_01",
                day,
                "09:30",
                "11:00",
                "Edzés / Futás - Városliget",
                "Hétvégi hosszabb futás és nyújtás",
                "Városliget",
            )
        )
        if week_idx == 2:
            primary_items.append(
                _timed_event(
                    f"gcal_{tag}_shop_02",
                    day,
                    "14:00",
                    "15:00",
                    "Heti bevásárlás",
                    "Tervezett piac és szupermarket kör",
                    "Fehérvári úti piac",
                )
            )
    elif wd == 6:  # Sunday: family lunch + relaxed afternoon
        primary_items.append(
            _timed_event(
                f"gcal_{tag}_family_01",
                day,
                "12:30",
                "14:30",
                "Családi ebéd",
                "Vasárnapi közös ebéd és pihenés",
                "Budapest",
            )
        )


def _populate_phase_2_zh_crunch(
    day: date,
    primary_items: list[dict[str, Any]],
    neptun_items: list[dict[str, Any]],
) -> None:
    """Phase 2 (2026-11-22 .. 2026-12-05): ZH / Midterm Crunch.

    Preserves exact v001 test scenarios on Dec 1 (overlap), Dec 2 (all-day),
    and Dec 3 (cross-calendar duplicate Elektrodinamika ZH).
    """
    tag = day.strftime("%Y%m%d")

    # ---- Week 4 (2026-11-22 .. 2026-11-29): Intense ZH crunch ----
    if day == date(2026, 11, 22):  # Sun: early ZH prep starts
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_family_01",
                    day,
                    "12:00",
                    "13:30",
                    "Családi ebéd",
                    "Gyors vasárnapi ebéd ZH-hét előtt",
                    "Budapest",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "14:30",
                    "19:00",
                    "Önálló tanulás - Kvantummechanika",
                    "Hullámfüggvények és potenciálgödrök ismétlése",
                    "ELTE Kari Könyvtár",
                ),
            ]
        )
    elif day == date(2026, 11, 23):  # Mon: heavy day before QM ZH (9h45m)
        _add_regular_neptun_classes(neptun_items, day)
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_work_01",
                    day,
                    "13:00",
                    "16:30",
                    "Diákmunka - Kutatócsoport",
                    "Mérési kiértékelés lezárása",
                    "ELTE Északi Tömb, Fizikai Intézet 3.40",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "17:30",
                    "20:00",
                    "Önálló tanulás - Kvantummechanika",
                    "Mintafeladatok megoldása keddi ZH-ra",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 11, 24):  # Tue: Kvantummechanika ZH + lab + study (9h15m)
        _add_regular_neptun_classes(neptun_items, day, skip_slots={"tue_qm"})
        neptun_items.append(
            _timed_event(
                f"neptun_{tag}_qm_zh_01",
                day,
                "08:15",
                "10:00",
                "Kvantummechanika ZH",
                "FIZ-301 2. zárthelyi dolgozat (Schrödinger-egyenlet)",
                "Északi Tömb 0.83",
            )
        )
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_work_01",
                    day,
                    "14:00",
                    "17:00",
                    "Diákmunka - Adatfeldolgozás",
                    "Adattisztítás határidős projekthez",
                    "Home Office",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "18:30",
                    "20:00",
                    "Feladatmegoldás - Statisztikus fizika",
                    "Kanonikus eloszlás típuspéldák",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 11, 25):  # Wed: class + work + late study (8h30m)
        _add_regular_neptun_classes(neptun_items, day)
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_work_01",
                    day,
                    "13:00",
                    "17:00",
                    "Diákmunka - Kutatócsoport",
                    "Kísérleti ábrák véglegesítése",
                    "ELTE Északi Tömb, Fizikai Intézet 3.40",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "18:00",
                    "20:30",
                    "Könyvtári felkészülés - Statisztikus fizika",
                    "Fázisátalakulások és állapotösszeg gyakorlás",
                    "ELTE Kari Könyvtár",
                ),
            ]
        )
    elif day == date(2026, 11, 26):  # Thu: classes + work + late study before Stat ZH (9h30m)
        _add_regular_neptun_classes(neptun_items, day)
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_work_01",
                    day,
                    "13:30",
                    "16:30",
                    "Diákmunka - Adatfeldolgozás",
                    "Féléves mérési összegzés",
                    "Home Office",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "17:30",
                    "20:00",
                    "Önálló tanulás - Statisztikus fizika",
                    "Utolsó átnézés pénteki zárthelyi előtt",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 11, 27):  # Fri: Statisztikus fizika ZH + consult + work (7h30m)
        neptun_items.append(
            _timed_event(
                f"neptun_{tag}_stat_zh_01",
                day,
                "09:00",
                "11:00",
                "Statisztikus fizika ZH",
                "FIZ-312 Zárthelyi dolgozat (Termodinamika és statisztika)",
                "Északi Tömb 1.71",
            )
        )
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_consult_01",
                    day,
                    "11:30",
                    "13:00",
                    "Konzultáció - Témavezetővel",
                    "Kutatási jegyzőkönyv átnézése",
                    "Fizikai Intézet 3.42",
                ),
                _timed_event(
                    f"gcal_{tag}_work_02",
                    day,
                    "14:00",
                    "18:00",
                    "Diákmunka - Kutatócsoport",
                    "Heti mérési adatok archiválása",
                    "ELTE Északi Tömb, Fizikai Intézet 3.40",
                ),
            ]
        )
    elif day == date(2026, 11, 28):  # Sat: brief recovery + light prep
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_run_01",
                    day,
                    "10:00",
                    "11:00",
                    "Edzés / Futás - Margitsziget",
                    "Stresszlevezető hétvégi futás",
                    "Margitsziget futókör",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "15:00",
                    "17:30",
                    "Önálló tanulás - Elektrodinamika",
                    "Maxwell-egyenletek jegyzet átnézése",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 11, 29):  # Sun: family lunch + afternoon prep
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_family_01",
                    day,
                    "12:30",
                    "14:00",
                    "Családi ebéd",
                    "Vasárnapi ebéd",
                    "Budapest",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "15:30",
                    "19:00",
                    "Feladatmegoldás - Elektrodinamika",
                    "Hullámterjedés és határfeltételek gyakorlás",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 11, 30):  # Mon: heavy crunch day (9h15m)
        _add_regular_neptun_classes(neptun_items, day)
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_work_01",
                    day,
                    "13:00",
                    "17:00",
                    "Diákmunka - Kutatócsoport",
                    "Heti mérések és kódrefaktorálás",
                    "ELTE Északi Tömb, Fizikai Intézet 3.40",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "18:00",
                    "19:30",
                    "Önálló tanulás - Elektrodinamika",
                    "Csütörtöki ZH mintafeladatok",
                    "Otthon",
                ),
            ]
        )
    # ---- Preserved v001 anchor days (2026-12-01 .. 2026-12-05) ----
    elif day == date(2026, 12, 1):
        # Overlap test case: 14:00-18:30 & 17:30-19:00 -> merged 14:00-19:00 (total 585m)
        neptun_items.extend(
            [
                _timed_event(
                    "neptun_20261201_qm_01",
                    day,
                    "08:15",
                    "10:00",
                    "Kvantummechanika előadás",
                    "FIZ-301 Kvantummechanika I.",
                    "Északi Tömb 0.83",
                ),
                _timed_event(
                    "neptun_20261201_lab_02",
                    day,
                    "10:15",
                    "13:15",
                    "Kísérleti fizika labor",
                    "FIZ-305 Optikai interferometria mérés",
                    "Északi Tömb Labor 2.15",
                ),
            ]
        )
        primary_items.extend(
            [
                _timed_event(
                    "gcal_20261201_work_01",
                    day,
                    "14:00",
                    "18:30",
                    "Diákmunka - Kutatócsoport",
                    "Mérési adatok elemzése és Python szkriptek futtatása",
                    "ELTE Északi Tömb, Fizikai Intézet 3.40",
                ),
                _timed_event(
                    "gcal_20261201_consult_02",
                    day,
                    "17:30",
                    "19:00",
                    "Konzultáció - Témavezetővel",
                    "Átfedő megbeszélés a kutatócsoport műszak végén (interval union demo)",
                    "Fizikai Intézet 3.42",
                ),
            ]
        )
    elif day == date(2026, 12, 2):
        # All-day test case: scholarship deadline does not block waking hours
        neptun_items.append(
            _timed_event(
                "neptun_20261202_stat_01",
                day,
                "10:00",
                "12:00",
                "Statisztikus fizika szeminárium",
                "FIZ-312 Kanonikus sokaság feladatmegoldás",
                "Északi Tömb 1.71",
            )
        )
        primary_items.extend(
            [
                _all_day_event(
                    "gcal_20261202_allday_01",
                    day,
                    "Ösztöndíj beadási határidő",
                    "Egész napos emlékeztető - ösztöndíj pályázat leadása",
                    "Neptun / Online",
                ),
                _timed_event(
                    "gcal_20261202_work_02",
                    day,
                    "13:30",
                    "16:00",
                    "Diákmunka - Adatfeldolgozás",
                    "Spektroszkópiai adatsor tisztítása",
                    "Home Office",
                ),
                _timed_event(
                    "gcal_20261202_run_03",
                    day,
                    "18:00",
                    "19:00",
                    "Edzés / Futás - Margitsziget",
                    "Könnyű 6 km esti futás",
                    "Margitsziget futókör",
                ),
            ]
        )
    elif day == date(2026, 12, 3):
        # Cross-calendar duplicate test case: Elektrodinamika ZH in both Neptun & Primary
        neptun_items.extend(
            [
                _timed_event(
                    "neptun_20261203_ed_zh_01",
                    day,
                    "08:30",
                    "10:30",
                    "Elektrodinamika ZH",
                    "FIZ-304 2. zárthelyi dolgozat (Maxwell-egyenletek)",
                    "Északi Tömb 0.81 (Ortvay terem)",
                ),
                _timed_event(
                    "neptun_20261203_comp_02",
                    day,
                    "11:00",
                    "13:00",
                    "Számítógépes fizika gyakorlat",
                    "FIZ-318 Numerikus differenciálegyenletek",
                    "Északi Tömb Gépterem 4.12",
                ),
            ]
        )
        primary_items.extend(
            [
                _timed_event(
                    "gcal_20261203_exam_dup",
                    day,
                    "08:30",
                    "10:30",
                    "Elektrodinamika ZH",
                    "Saját naptárba is beírt emlékeztető (deduplikáció teszt)",
                    "",
                ),
                _timed_event(
                    "gcal_20261203_work_01",
                    day,
                    "13:30",
                    "18:00",
                    "Diákmunka - Kutatócsoport",
                    "Szimulációk és heti státusz összefoglaló",
                    "ELTE Északi Tömb, Fizikai Intézet 3.40",
                ),
            ]
        )
    elif day == date(2026, 12, 4):
        neptun_items.append(
            _timed_event(
                "neptun_20261204_qm_gyak_01",
                day,
                "09:00",
                "11:00",
                "Kvantummechanika gyakorlat",
                "FIZ-302 Perturbációszámítás gyakorlat",
                "Északi Tömb 2.54",
            )
        )
        primary_items.extend(
            [
                _timed_event(
                    "gcal_20261204_consult_01",
                    day,
                    "11:30",
                    "12:30",
                    "Konzultáció - Laborjegyzőkönyv",
                    "Mérési hibaszámítás átbeszélése",
                    "Online / Teams",
                ),
                _timed_event(
                    "gcal_20261204_run_02",
                    day,
                    "17:00",
                    "18:30",
                    "Edzés / Futás",
                    "Péntek délutáni levezetés",
                    "Kopaszi-gát",
                ),
            ]
        )
    elif day == date(2026, 12, 5):
        primary_items.append(
            _timed_event(
                "gcal_20261205_run_01",
                day,
                "09:30",
                "11:00",
                "Edzés / Futás - Hétvégi kör",
                "Hosszabb hétvégi futás és nyújtás",
                "Városliget",
            )
        )


def _populate_phase_3_exam_period(
    day: date,
    primary_items: list[dict[str, Any]],
    neptun_items: list[dict[str, Any]],
) -> None:
    """Phase 3 (2026-12-06 .. 2026-12-19): Intense Exam Period (Vizsgaidoszak).

    Features 5 major exams, 9-11h study/exam/work marathons, minimal free slots,
    and skipped workouts -- prime mindset-driven comfort spending risk period.
    """
    tag = day.strftime("%Y%m%d")

    if day == date(2026, 12, 6):  # Sun: exam period kickoff + heavy afternoon study (8h)
        primary_items.extend(
            [
                _all_day_event(
                    f"gcal_{tag}_allday_01",
                    day,
                    "Neptun vizsgajelentkezés ellenőrzés",
                    "Vizsgaidőszak indulása - termek és időpontok ellenőrzése",
                    "Neptun / Online",
                ),
                _timed_event(
                    f"gcal_{tag}_study_01",
                    day,
                    "09:00",
                    "11:30",
                    "Tételkidolgozás - Kísérleti fizika",
                    "Optika és atomfizika tételek áttekintése",
                    "Otthon",
                ),
                _timed_event(
                    "gcal_20261206_family_01",
                    day,
                    "12:30",
                    "14:30",
                    "Családi ebéd",
                    "Vasárnapi közös ebéd vizsgaidőszak előtt",
                    "Budapest",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "16:00",
                    "19:30",
                    "Önálló tanulás - Kísérleti fizika",
                    "Mérési módszerek és hibaszámítás ismétlés",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 12, 7):  # Mon: 10h45m marathon before Kollokvium
        neptun_items.extend(
            [
                _timed_event(
                    "neptun_20261207_ed_01",
                    day,
                    "08:00",
                    "10:00",
                    "Elektrodinamika előadás",
                    "FIZ-303 Utolsó összefoglaló előadás",
                    "Északi Tömb 0.83",
                ),
                _timed_event(
                    "neptun_20261207_lab_sem_02",
                    day,
                    "10:15",
                    "12:00",
                    "Kísérleti fizika szeminárium",
                    "FIZ-306 Kollokviumi felkészítő szeminárium",
                    "Északi Tömb 1.71",
                ),
            ]
        )
        primary_items.extend(
            [
                _timed_event(
                    "gcal_20261207_work_01",
                    day,
                    "13:00",
                    "17:30",
                    "Diákmunka - Kutatócsoport",
                    "Hétindító mérés és riportkészítés",
                    "ELTE Északi Tömb, Fizikai Intézet 3.40",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "18:30",
                    "21:00",
                    "Tételkidolgozás - Kísérleti fizika",
                    "Esti utolsó átismétlés keddi kollokvium előtt",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 12, 8):  # Tue: EXAM #1 - Kiserleti fizika kollokvium (10h)
        neptun_items.append(
            _timed_event(
                f"neptun_{tag}_koll_01",
                day,
                "09:00",
                "11:30",
                "Kísérleti fizika kollokvium",
                "FIZ-305 Szóbeli és írásbeli kollokvium",
                "Északi Tömb 0.83",
            )
        )
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_work_01",
                    day,
                    "13:00",
                    "16:30",
                    "Diákmunka - Adatfeldolgozás",
                    "Adatsor ellenőrzés és heti export",
                    "Home Office",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "17:00",
                    "21:00",
                    "Könyvtári felkészülés - Elektrodinamika",
                    "Potenciálelmélet és sugárzási tételek",
                    "ELTE Kari Könyvtár",
                ),
            ]
        )
    elif day == date(2026, 12, 9):  # Wed: 10h30m study + work marathon
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_study_01",
                    day,
                    "08:30",
                    "12:30",
                    "Tételkidolgozás - Elektrodinamika",
                    "Relativisztikus elektrodinamika és Lorentz-transzformáció",
                    "ELTE Kari Könyvtár",
                ),
                _timed_event(
                    f"gcal_{tag}_work_02",
                    day,
                    "13:30",
                    "17:00",
                    "Diákmunka - Kutatócsoport",
                    "Szimulációs hibakeresés és dokumentáció",
                    "ELTE Északi Tömb, Fizikai Intézet 3.40",
                ),
                _timed_event(
                    f"gcal_{tag}_study_03",
                    day,
                    "18:00",
                    "21:00",
                    "Feladatmegoldás - Elektrodinamika",
                    "Korábbi évek példasorainak végigszámolása",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 12, 10):  # Thu: 10h30m crunch before Elektrodinamika vizsga
        primary_items.extend(
            [
                _all_day_event(
                    f"gcal_{tag}_allday_01",
                    day,
                    "Féléves laborjegyzőkönyv pótleadási határidő",
                    "Utolsó nap a kiegészített mérési jegyzőkönyvek feltöltésére",
                    "Neptun / Moodle",
                ),
                _timed_event(
                    f"gcal_{tag}_study_01",
                    day,
                    "08:30",
                    "13:00",
                    "Könyvtári felkészülés - Elektrodinamika",
                    "Összes levezetés begyakorlása",
                    "ELTE Kari Könyvtár",
                ),
                _timed_event(
                    f"gcal_{tag}_consult_02",
                    day,
                    "14:00",
                    "16:00",
                    "Konzultáció - Elektrodinamika",
                    "Kérdéses tételek tisztázása gyakorlatvezetővel",
                    "Északi Tömb 1.71",
                ),
                _timed_event(
                    f"gcal_{tag}_study_03",
                    day,
                    "17:00",
                    "21:00",
                    "Önálló tanulás - Elektrodinamika",
                    "Esti főpróba pénteki nagy megmérettetés előtt",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 12, 11):  # Fri: EXAM #2 - Elektrodinamika vizsga (9h30m)
        neptun_items.append(
            _timed_event(
                f"neptun_{tag}_ed_vizsga_01",
                day,
                "08:30",
                "11:30",
                "Elektrodinamika vizsga",
                "FIZ-303 Félév végi írásbeli és szóbeli vizsga",
                "Északi Tömb 0.81 (Ortvay terem)",
            )
        )
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_work_01",
                    day,
                    "13:00",
                    "16:00",
                    "Diákmunka - Kutatócsoport",
                    "Heti státusz és adatelemzés",
                    "ELTE Északi Tömb, Fizikai Intézet 3.40",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "17:00",
                    "20:30",
                    "Tételkidolgozás - Statisztikus fizika",
                    "Fermi-Dirac és Bose-Einstein eloszlások",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 12, 12):  # Sat: 9h30m weekend study marathon
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_study_01",
                    day,
                    "09:00",
                    "13:30",
                    "Könyvtári felkészülés - Statisztikus fizika",
                    "Nagykanonikus sokaság és kémiai potenciál",
                    "ELTE Kari Könyvtár",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "15:00",
                    "20:00",
                    "Feladatmegoldás - Statisztikus fizika",
                    "Ising-modell és kritikus exponensek",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 12, 13):  # Sun: 9h30m final prep before Stat vizsga
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_study_01",
                    day,
                    "08:30",
                    "13:00",
                    "Tételkidolgozás - Statisztikus fizika",
                    "Összes tétel hangos felmondása",
                    "Otthon",
                ),
                _timed_event(
                    f"gcal_{tag}_walk_02",
                    day,
                    "13:30",
                    "14:15",
                    "Rövid séta és nyújtás",
                    "45 perces friss levegő tanulás közben",
                    "Gellért-hegy alja",
                ),
                _timed_event(
                    f"gcal_{tag}_study_03",
                    day,
                    "15:00",
                    "19:15",
                    "Önálló tanulás - Statisztikus fizika",
                    "Képletlapok és bizonyítások végső átnézése",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 12, 14):  # Mon: EXAM #3 - Statisztikus fizika vizsga (10h)
        neptun_items.append(
            _timed_event(
                f"neptun_{tag}_stat_vizsga_01",
                day,
                "09:00",
                "12:00",
                "Statisztikus fizika vizsga",
                "FIZ-312 Írásbeli és szóbeli félévzáró vizsga",
                "Északi Tömb 1.71",
            )
        )
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_work_01",
                    day,
                    "13:30",
                    "16:30",
                    "Diákmunka - Adatfeldolgozás",
                    "Év végi adatsorok előkészítése",
                    "Home Office",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "17:00",
                    "21:00",
                    "Tételkidolgozás - Kvantummechanika",
                    "Impulzusmomentum, spin és hidrogénatom",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 12, 15):  # Tue: 10h30m QM marathon
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_study_01",
                    day,
                    "08:30",
                    "13:00",
                    "Könyvtári felkészülés - Kvantummechanika",
                    "Perturbációszámítás és variációs elv",
                    "ELTE Kari Könyvtár",
                ),
                _timed_event(
                    f"gcal_{tag}_work_02",
                    day,
                    "14:00",
                    "17:00",
                    "Diákmunka - Kutatócsoport",
                    "Év végi záró riport leadása",
                    "ELTE Északi Tömb, Fizikai Intézet 3.40",
                ),
                _timed_event(
                    f"gcal_{tag}_study_03",
                    day,
                    "18:00",
                    "21:00",
                    "Feladatmegoldás - Kvantummechanika",
                    "Szóráselmélet és Born-közelítés",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 12, 16):  # Wed: 11h peak marathon before QM vizsga
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_study_01",
                    day,
                    "08:00",
                    "13:00",
                    "Könyvtári felkészülés - Kvantummechanika",
                    "Teljes tételsor átismétlése csoporttársakkal",
                    "ELTE Kari Könyvtár",
                ),
                _timed_event(
                    f"gcal_{tag}_consult_02",
                    day,
                    "14:00",
                    "16:00",
                    "Konzultáció - Kvantummechanika",
                    "Utolsó elméleti kérdések tisztázása",
                    "Északi Tömb 2.54",
                ),
                _timed_event(
                    f"gcal_{tag}_study_03",
                    day,
                    "17:00",
                    "21:00",
                    "Önálló tanulás - Kvantummechanika",
                    "Esti intenzív ismétlés csütörtöki megmérettetés előtt",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 12, 17):  # Thu: EXAM #4 - Kvantummechanika vizsga + mirror dup (9h30m)
        neptun_items.append(
            _timed_event(
                f"neptun_{tag}_qm_vizsga_01",
                day,
                "08:30",
                "11:30",
                "Kvantummechanika vizsga",
                "FIZ-301 Félévzáró nagyvizsga (írásbeli + szóbeli)",
                "Északi Tömb 0.83",
            )
        )
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_qm_vizsga_dup",
                    day,
                    "08:30",
                    "11:30",
                    "Kvantummechanika vizsga",
                    "Saját emlékeztető a nagyvizsgára (deduplikáció teszt)",
                    "",
                ),
                _timed_event(
                    f"gcal_{tag}_work_01",
                    day,
                    "13:30",
                    "16:30",
                    "Diákmunka - Adatfeldolgozás",
                    "Utolsó decemberi műszak lezárása",
                    "Home Office",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "17:30",
                    "21:00",
                    "Feladatmegoldás - Számítógépes fizika",
                    "Runge-Kutta és Monte-Carlo kódok áttekintése",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 12, 18):  # Fri: 9h30m final push before last exam
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_study_01",
                    day,
                    "08:30",
                    "13:00",
                    "Könyvtári felkészülés - Számítógépes fizika",
                    "Numerikus stabilitás és FFT algoritmusok",
                    "ELTE Kari Könyvtár",
                ),
                _timed_event(
                    f"gcal_{tag}_study_02",
                    day,
                    "14:30",
                    "19:30",
                    "Önálló tanulás - Számítógépes fizika",
                    "Gyakorlati kódolási főpróba utolsó megmérettetésre",
                    "Otthon",
                ),
            ]
        )
    elif day == date(2026, 12, 19):  # Sat: EXAM #5 - Szamitogepes fizika kollokvium (finishes!)
        neptun_items.append(
            _timed_event(
                f"neptun_{tag}_comp_koll_01",
                day,
                "09:00",
                "11:30",
                "Számítógépes fizika kollokvium",
                "FIZ-318 Géptermi és szóbeli kollokvium",
                "Északi Tömb Gépterem 4.12",
            )
        )
        primary_items.append(
            _timed_event(
                f"gcal_{tag}_dinner_02",
                day,
                "18:00",
                "20:30",
                "Ünneplő vacsora évfolyamtársakkal",
                "Félévzárás megünneplése az utolsó kollokvium után",
                "Budapest Belváros",
            )
        )


def _populate_phase_4_recovery(
    day: date,
    primary_items: list[dict[str, Any]],
) -> None:
    """Phase 4 (2026-12-20 .. 2026-12-30): Post-Exam Recovery & Holiday."""
    tag = day.strftime("%Y%m%d")

    if day == date(2026, 12, 20):  # Sun
        primary_items.append(
            _timed_event(
                f"gcal_{tag}_family_01",
                day,
                "12:30",
                "14:30",
                "Családi ebéd",
                "Pihenős vasárnapi ebéd",
                "Budapest",
            )
        )
    elif day == date(2026, 12, 21):  # Mon
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_run_01",
                    day,
                    "10:00",
                    "11:15",
                    "Edzés / Futás - Margitsziget",
                    "Visszatérő könnyű 7 km futás",
                    "Margitsziget futókör",
                ),
                _timed_event(
                    f"gcal_{tag}_shop_02",
                    day,
                    "15:00",
                    "16:30",
                    "Karácsonyi bevásárlás",
                    "Tervezett ajándék- és alapanyag-beszerzés költségkerettel",
                    "Allee / Fehérvári úti piac",
                ),
            ]
        )
    elif day == date(2026, 12, 22):  # Tue
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_gym_01",
                    day,
                    "10:30",
                    "11:45",
                    "Konditerem - Könnyű átmozgatás",
                    "Teljes test újrakezdő edzés",
                    "ELTE BEAC Edzőterem",
                ),
                _timed_event(
                    f"gcal_{tag}_coffee_02",
                    day,
                    "16:00",
                    "17:30",
                    "Kávézás barátokkal",
                    "Karácsony előtti találkozó",
                    "Bartók Béla út",
                ),
            ]
        )
    elif day == date(2026, 12, 23):  # Wed
        primary_items.append(
            _timed_event(
                f"gcal_{tag}_cook_01",
                day,
                "14:00",
                "16:30",
                "Közös karácsonyi főzés és sütés",
                "Bejgli és halászlé előkészítés otthon",
                "Családi otthon",
            )
        )
    elif day == date(2026, 12, 24):  # Thu: Szenteste
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_walk_01",
                    day,
                    "10:00",
                    "11:30",
                    "Reggeli séta - Normafa",
                    "Szenteste délelőtti frissítő séta",
                    "Normafa",
                ),
                _timed_event(
                    f"gcal_{tag}_eve_02",
                    day,
                    "17:30",
                    "21:00",
                    "Szenteste - Családi vacsora",
                    "Karácsonyfa és közös ünnepi vacsora",
                    "Családi otthon",
                ),
            ]
        )
    elif day == date(2026, 12, 25):  # Fri: Karacsony
        primary_items.extend(
            [
                _all_day_event(
                    f"gcal_{tag}_allday_01",
                    day,
                    "Karácsony - Ünnepnap",
                    "Pihenőnap, családi ünneplés",
                    "Budapest",
                ),
                _timed_event(
                    f"gcal_{tag}_lunch_02",
                    day,
                    "12:30",
                    "15:00",
                    "Karácsonyi családi ebéd",
                    "Ünnepi ebéd a nagyszülőknél",
                    "Budapest",
                ),
            ]
        )
    elif day == date(2026, 12, 26):  # Sat
        primary_items.append(
            _timed_event(
                f"gcal_{tag}_hike_01",
                day,
                "10:30",
                "13:00",
                "Téli túra - János-hegy",
                "Ingyenes szabadtéri kirándulás barátokkal",
                "Budai-hegység",
            )
        )
    elif day == date(2026, 12, 27):  # Sun
        primary_items.append(
            _timed_event(
                f"gcal_{tag}_run_01",
                day,
                "10:00",
                "11:15",
                "Edzés / Futás - Városliget",
                "Könnyű téli futás és nyújtás",
                "Városliget",
            )
        )
    elif day == date(2026, 12, 28):  # Mon
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_gym_01",
                    day,
                    "11:00",
                    "12:15",
                    "Konditerem - Erősítés",
                    "Év végi teljes test edzés",
                    "ELTE BEAC Edzőterem",
                ),
                _timed_event(
                    f"gcal_{tag}_social_02",
                    day,
                    "17:00",
                    "19:30",
                    "Társasjáték és vacsora barátokkal",
                    "Költséghatékony otthoni est",
                    "Budapest XI. kerület",
                ),
            ]
        )
    elif day == date(2026, 12, 29):  # Tue
        primary_items.append(
            _timed_event(
                f"gcal_{tag}_shop_01",
                day,
                "11:00",
                "12:30",
                "Év végi bevásárlás és főzés",
                "Árfigyelő alapján összeállított heti kosár",
                "Budapest",
            )
        )
    elif day == date(2026, 12, 30):  # Wed
        primary_items.extend(
            [
                _timed_event(
                    f"gcal_{tag}_run_01",
                    day,
                    "09:30",
                    "10:45",
                    "Edzés / Futás - Kopaszi-gát",
                    "Évzáró 8 km futás",
                    "Kopaszi-gát",
                ),
                _timed_event(
                    f"gcal_{tag}_coffee_02",
                    day,
                    "15:00",
                    "16:30",
                    "Év végi kávézás és céltervezés",
                    "2027-es költségvetés és féléves tervek átgondolása",
                    "Budapest",
                ),
            ]
        )


def build_events_payload() -> dict[str, Any]:
    """Generate the full 60-day synthetic Google Calendar API v3 events payload."""
    primary_items: list[dict[str, Any]] = []
    neptun_items: list[dict[str, Any]] = []

    for offset in range(NUM_DAYS):
        day = START_DATE + timedelta(days=offset)
        week_idx = (offset // 7) + 1

        if day <= date(2026, 11, 21):
            _populate_phase_1_normal(day, week_idx, primary_items, neptun_items)
        elif day <= date(2026, 12, 5):
            _populate_phase_2_zh_crunch(day, primary_items, neptun_items)
        elif day <= date(2026, 12, 19):
            _populate_phase_3_exam_period(day, primary_items, neptun_items)
        else:
            _populate_phase_4_recovery(day, primary_items)

    end_date = START_DATE + timedelta(days=NUM_DAYS - 1)
    return {
        "description": (
            f"Synthetic 60-day Google Calendar API v3 mock payload "
            f"({START_DATE.isoformat()} to {end_date.isoformat()}, "
            f"{TZ_NAME} {TZ_OFFSET}) for a Hungarian physics student across "
            "4 behavioral phases: Normal Semester, ZH Crunch, Exam Period, "
            "and Post-Exam Recovery."
        ),
        "calendars": {
            PRIMARY_CAL_ID: {
                "kind": "calendar#events",
                "summary": "Attila - Személyes & Munka",
                "timeZone": TZ_NAME,
                "items": primary_items,
            },
            NEPTUN_CAL_ID: {
                "kind": "calendar#events",
                "summary": "Neptun - Fizika Órarend",
                "timeZone": TZ_NAME,
                "items": neptun_items,
            },
        },
    }


def generate_mock_files(out_dir: Path | str | None = None) -> tuple[Path, Path, dict[str, int]]:
    """Write ``google_calendars.json`` and ``google_events.json`` to ``out_dir``."""
    target_dir = Path(out_dir) if out_dir is not None else Path(__file__).resolve().parent
    target_dir.mkdir(parents=True, exist_ok=True)

    calendars_payload = build_calendars_payload()
    events_payload = build_events_payload()

    cal_path = target_dir / "google_calendars.json"
    ev_path = target_dir / "google_events.json"

    cal_path.write_text(
        json.dumps(calendars_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    ev_path.write_text(
        json.dumps(events_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    primary_count = len(events_payload["calendars"][PRIMARY_CAL_ID]["items"])
    neptun_count = len(events_payload["calendars"][NEPTUN_CAL_ID]["items"])
    stats = {
        "days": NUM_DAYS,
        "calendars": len(calendars_payload["items"]),
        "primary_events": primary_count,
        "neptun_events": neptun_count,
        "total_events": primary_count + neptun_count,
    }
    return cal_path, ev_path, stats


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate 60-day deterministic mock Google/Neptun calendar JSON files."
    )
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Target directory (defaults to mock_data/ next to this script)",
    )
    args = parser.parse_args()
    cal_path, ev_path, stats = generate_mock_files(args.out_dir)
    print(
        f"[Warren Mock Generator] Wrote {stats['total_events']} events "
        f"({stats['primary_events']} primary + {stats['neptun_events']} Neptun) "
        f"across {stats['days']} days ({START_DATE.isoformat()} .. "
        f"{(START_DATE + timedelta(days=NUM_DAYS - 1)).isoformat()})."
    )
    print(f"  - {cal_path}")
    print(f"  - {ev_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
