"""Deterministic pure-stdlib mock CSV sheet generator for Warren UI.

Generates four editable CSV files inside ``Attila/user_interface/mock_sheets/``
aligned to the 60-day calendar dataset (``2026-11-01`` .. ``2026-12-30``):

1. ``health_daily.csv``   - 60 daily rows correlated with the 4 stress phases
2. ``spending_log.csv``   - ~105 transactions showing stress/impulse spikes
3. ``deals_list.csv``     - 12 Hungarian Arfigyelo-style text/price comparisons
4. ``public_events.csv``  - 10 Budapest community/public events on real free slots

Pure Python standard library only. Re-running always produces identical files.
"""

from __future__ import annotations

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

START_DATE = date(2026, 11, 1)
NUM_DAYS = 60  # 2026-11-01 .. 2026-12-30 inclusive
SEED = 20261101


def _phase_for_date(day: date) -> str:
    """Return behavioral phase matching Attila/calendar_integration/mock_data."""
    if day <= date(2026, 11, 21):
        return "normal"
    if day <= date(2026, 12, 5):
        return "busy_week"
    if day <= date(2026, 12, 19):
        return "peak_crunch"
    return "recovery"


def build_health_rows(rng: random.Random) -> list[dict[str, object]]:
    """Build 60 daily health rows correlated with the four workload phases."""
    rows: list[dict[str, object]] = []

    for offset in range(NUM_DAYS):
        day = START_DATE + timedelta(days=offset)
        phase = _phase_for_date(day)
        weekday = day.weekday()  # 0=Mon .. 6=Sun

        if phase == "normal":
            # Weeks 1-3: 7,800-10,500 steps, 35-65 active mins, 3-4 workouts/week, 7.2-8.0h sleep
            is_workout_day = weekday in (0, 2, 4, 5) and (weekday != 4 or offset % 2 == 0)
            workout_count = 1 if is_workout_day else 0
            steps = rng.randint(8600, 10500) if is_workout_day else rng.randint(7800, 9300)
            active_minutes = rng.randint(48, 65) if is_workout_day else rng.randint(35, 49)
            sleep_hours = round(rng.uniform(7.2, 8.0), 1)
        elif phase == "busy_week":
            # Weeks 4-5: steps dip to 5,000-7,200, fewer workouts (1-2/wk), 6.2-7.0h sleep
            is_workout_day = weekday == 5 and day <= date(2026, 11, 29) or (weekday == 2 and day == date(2026, 12, 2))
            workout_count = 1 if is_workout_day else 0
            steps = rng.randint(6100, 7200) if is_workout_day else rng.randint(5000, 6600)
            active_minutes = rng.randint(30, 44) if is_workout_day else rng.randint(18, 31)
            sleep_hours = round(rng.uniform(6.2, 7.0), 1)
        elif phase == "peak_crunch":
            # Weeks 6-7: sharp drop to 2,600-4,600 steps, almost zero workouts, 5.4-6.5h sleep
            is_workout_day = day == date(2026, 12, 19)  # single post-crunch unwind walk/workout
            workout_count = 1 if is_workout_day else 0
            if date(2026, 12, 8) <= day <= date(2026, 12, 17):
                steps = rng.randint(2600, 3900)
                active_minutes = rng.randint(8, 20)
                sleep_hours = round(rng.uniform(5.4, 6.2), 1)
            else:
                steps = rng.randint(3400, 4600)
                active_minutes = rng.randint(14, 28)
                sleep_hours = round(rng.uniform(5.8, 6.5), 1)
        else:
            # Weeks 8-9 (Recovery): rebounds to 7,500-11,200 steps, regular runs/walks, 7.8-8.6h sleep
            is_workout_day = weekday in (1, 3, 5, 6)
            workout_count = 1 if is_workout_day else 0
            steps = rng.randint(9000, 11200) if is_workout_day else rng.randint(7500, 9400)
            active_minutes = rng.randint(45, 75) if is_workout_day else rng.randint(30, 50)
            sleep_hours = round(rng.uniform(7.8, 8.6), 1)

        rows.append(
            {
                "date": day.isoformat(),
                "steps": steps,
                "active_minutes": active_minutes,
                "workout_count": workout_count,
                "sleep_hours": f"{sleep_hours:.1f}",
                "source": "mock_health_connect",
            }
        )
    return rows


def build_spending_rows(rng: random.Random) -> list[dict[str, object]]:
    """Build ~101 realistic Hungarian spending rows correlated with stress phases."""
    raw_entries: list[tuple[str, str, str, str, int, str, str]] = []
    # Tuple format: (date_iso, time_hm, merchant, category, amount_huf, is_impulse_risk, note)

    # --- Fixed monthly transit & essentials ---
    raw_entries.extend(
        [
            ("2026-11-02", "08:15", "BKK", "transport", 3450, "false", "Budapest bérlet"),
            ("2026-11-10", "17:45", "dm", "other", 3290, "false", "Tusfürdő, fogkrém, alapvető pipere"),
            ("2026-12-02", "08:10", "BKK", "transport", 3450, "false", "Decemberi Budapest bérlet"),
            ("2026-12-12", "13:45", "dm", "other", 2450, "false", "Kézkrém, vitamin C sűrű időszakra"),
            ("2026-12-23", "11:20", "dm", "other", 4190, "false", "Karácsonyi apróságok"),
        ]
    )

    # --- Phase 1: Normal Weeks (2026-11-01 .. 2026-11-21) ---
    # Planned groceries every 3-4 days + occasional café coffee
    normal_groceries = [
        ("2026-11-01", "16:10", "Lidl", 6480, "Heti alapbevásárlás (csirke, zöldség, zab)"),
        ("2026-11-04", "17:20", "Aldi", 5120, "Tervezett bevásárlás (tej, tojás, kenyér)"),
        ("2026-11-08", "15:40", "Tesco", 7890, "Hétvégi nagybevásárlás"),
        ("2026-11-11", "18:15", "Lidl", 5450, "Köztes bevásárlás (gyümölcs, tészta)"),
        ("2026-11-14", "11:30", "Aldi", 6840, "Heti főzéshez alapanyagok"),
        ("2026-11-18", "17:05", "Spar", 4790, "Gyors tervezett bevásárlás"),
        ("2026-11-21", "11:45", "Lidl", 7320, "Hétvégi főzés + reggeli"),
    ]
    for d, t, m, amt, note in normal_groceries:
        raw_entries.append((d, t, m, "groceries", amt, "false", note))

    normal_coffees = [
        ("2026-11-03", "10:15", "Corner Café", 850, "Reggeli eszpresszó indulás előtt"),
        ("2026-11-06", "11:10", "Corner Café", 920, "Kávé pénteki szünetben"),
        ("2026-11-09", "12:20", "Spar ToGo", 890, "Cappuccino ebéd után"),
        ("2026-11-12", "13:15", "Corner Café", 950, "Kávé délutáni blokk előtt"),
        ("2026-11-16", "12:15", "Corner Café", 890, "Délutáni kávé"),
        ("2026-11-19", "10:40", "Spar ToGo", 940, "Kávé délelőtti megbeszélés előtt"),
    ]
    for d, t, m, amt, note in normal_coffees:
        raw_entries.append((d, t, m, "coffee", amt, "false", note))

    # --- Phase 2: Busy Week / Deadline Stretch (2026-11-22 .. 2026-12-05) ---
    # Regular groceries still happen, but 2026-11-24..2026-11-27 & early Dec have stress spikes
    crunch_groceries = [
        ("2026-11-25", "12:15", "Spar", 4650, "Gyors bevásárlás két program között"),
        ("2026-11-28", "12:00", "Lidl", 6150, "Hétvégi feltöltés"),
        ("2026-12-02", "16:30", "Aldi", 5390, "Tervezett bevásárlás"),
    ]
    for d, t, m, amt, note in crunch_groceries:
        raw_entries.append((d, t, m, "groceries", amt, "false", note))

    crunch_impulse_and_stress = [
        ("2026-11-23", "16:45", "Corner Café", "treats", 1590, "true", "Stressz-nasi: csoki + kakaó hosszú nap után"),
        ("2026-11-24", "13:25", "Spar ToGo", "treats", 1890, "true", "Milka chocolate & energy drink sűrű nap után"),
        ("2026-11-24", "20:25", "Wolt", "delivery", 5290, "true", "Késő esti gyros tál hosszú nap után (fáradt főzéshez)"),
        ("2026-11-25", "17:20", "Corner Café", "treats", 1650, "true", "Energiaital + pogácsa esti teendők előtt"),
        ("2026-11-25", "20:45", "Foodora", "delivery", 4890, "true", "Esti pizza rendelés projekt sprint után"),
        ("2026-11-26", "13:10", "Spar ToGo", "treats", 2150, "true", "Milka chocolate & energy drink + szendvics"),
        ("2026-11-26", "20:20", "Wolt", "delivery", 5640, "true", "Késő esti burger rendelés határidő előtti hajtásban"),
        ("2026-11-27", "11:15", "Corner Café", "treats", 1490, "true", "Kávé + csoki határidős délelőtt után"),
        ("2026-11-27", "18:35", "Foodora", "delivery", 4650, "true", "Péntek esti thai tészta hosszú hét után"),
        ("2026-11-30", "17:15", "Spar ToGo", "treats", 1780, "true", "Sós ropogtatnivaló + kóla esti műszakhoz"),
        ("2026-12-01", "20:05", "Wolt", "delivery", 4950, "true", "Esti burrito rendelés hosszú nap után"),
        ("2026-12-03", "13:15", "Corner Café", "coffee", 1150, "false", "Dupla eszpresszó délutáni műszak előtt"),
        ("2026-12-03", "19:45", "Foodora", "delivery", 4420, "true", "Gyors vacsorarendelés csütörtök este"),
        ("2026-12-04", "11:10", "Corner Café", "coffee", 920, "false", "Reggeli kávé szünetben"),
    ]
    raw_entries.extend(crunch_impulse_and_stress)

    # --- Phase 3: Peak Crunch Period (2026-12-06 .. 2026-12-19) ---
    # Heavy sedentary desk days -> strong spike in late-night delivery & sugar/caffeine treats
    peak_groceries = [
        ("2026-12-06", "14:45", "Spar", 4820, "Alapvető reggeli és gyümölcs"),
        ("2026-12-13", "14:25", "Aldi", 5180, "Gyors hétvégi bevásárlás sűrű héten"),
    ]
    for d, t, m, amt, note in peak_groceries:
        raw_entries.append((d, t, m, "groceries", amt, "false", note))

    peak_impulse_and_stress = [
        ("2026-12-07", "12:20", "Corner Café", "treats", 1790, "true", "Milka chocolate & energy drink sűrű hétkezdéshez"),
        ("2026-12-07", "21:10", "Wolt", "delivery", 5490, "true", "Késő esti ramen rendelés esti munka után"),
        ("2026-12-08", "12:15", "Spar ToGo", "treats", 2290, "true", "Dupla csoki + szendvics sűrű délelőtt után"),
        ("2026-12-08", "21:15", "Foodora", "delivery", 5850, "true", "21:15-ös pizza rendelés hosszú projekt sprint után"),
        ("2026-12-09", "12:50", "Corner Café", "treats", 1690, "true", "Kávé + péksüti + energiaital"),
        ("2026-12-09", "21:10", "Wolt", "delivery", 4790, "true", "Késő esti poke bowl rendelés"),
        ("2026-12-10", "13:20", "Spar ToGo", "treats", 1950, "true", "Milka chocolate & energy drink stressznasi"),
        ("2026-12-10", "21:20", "Foodora", "delivery", 5320, "true", "Késő esti kínai rendelés hosszú nap után"),
        ("2026-12-11", "11:55", "Corner Café", "treats", 1550, "true", "Energiaital + brownie határidő előtt"),
        ("2026-12-11", "20:50", "Wolt", "delivery", 6190, "true", "Péntek esti burger + sültkrumpli stresszlevezetés"),
        ("2026-12-12", "14:15", "Spar ToGo", "treats", 2380, "true", "Édességcsomag hétvégi teendők mellé"),
        ("2026-12-13", "19:40", "Foodora", "delivery", 4980, "true", "Vasárnap esti gyros rendelés másnapi hajtás előtt"),
        ("2026-12-14", "12:30", "Corner Café", "treats", 1850, "true", "Milka chocolate & energy drink sűrű hétfői hajtás után"),
        ("2026-12-14", "21:15", "Wolt", "delivery", 6380, "true", "Késő esti meleg vacsora 21:00-s műszak után"),
        ("2026-12-15", "13:15", "Spar ToGo", "treats", 2050, "true", "Kávé + csoki + ropi két fókuszblokk közt"),
        ("2026-12-15", "21:10", "Foodora", "delivery", 5150, "true", "Késő esti tészta rendelés"),
        ("2026-12-16", "13:25", "Corner Café", "treats", 1620, "true", "Energiaital + szendvics"),
        ("2026-12-16", "21:15", "Wolt", "delivery", 5940, "true", "Késő esti pizza határidős hajrá előestéjén"),
        ("2026-12-17", "12:10", "Spar ToGo", "treats", 2400, "true", "Milka chocolate & energy drink + kóla csúcsstressz napon"),
        ("2026-12-17", "21:20", "Foodora", "delivery", 6290, "true", "Késő esti grillcsirke rendelés sűrű munkanap után"),
        ("2026-12-18", "13:30", "Corner Café", "treats", 1480, "true", "Kávé + süti utolsó hajrában"),
        ("2026-12-18", "20:05", "Wolt", "delivery", 4580, "true", "Esti vacsorarendelés határidő előtt"),
        ("2026-12-19", "14:20", "Corner Café", "coffee", 990, "false", "Nyugodt délutáni kávé sűrű időszak végén"),
    ]
    raw_entries.extend(peak_impulse_and_stress)

    # --- Phase 4: Post-Crunch Recovery & Holiday (2026-12-20 .. 2026-12-30) ---
    # Returns to planned groceries + affordable social outings
    recovery_entries = [
        ("2026-12-20", "15:10", "Lidl", "groceries", 7450, "false", "Tervezett nagybevásárlás otthoni főzéshez"),
        ("2026-12-21", "12:40", "Spar", "coffee", 950, "false", "Kávé séta közben"),
        ("2026-12-22", "16:15", "Aldi", "groceries", 5890, "false", "Friss zöldség, gyümölcs futás után"),
        ("2026-12-24", "10:20", "Tesco", "groceries", 8250, "false", "Ünnepi tervezett bevásárlás"),
        ("2026-12-26", "15:30", "Corner Café", "coffee", 1100, "false", "Forró tea / kávé barátokkal"),
        ("2026-12-27", "14:15", "Lidl", "groceries", 6120, "false", "Hétvégi alapbevásárlás"),
        ("2026-12-28", "17:30", "Spar", "other", 1950, "false", "Közös mozi / társasjáték harapnivaló"),
        ("2026-12-29", "16:10", "Spar ToGo", "coffee", 980, "false", "Kávé program előtt"),
        ("2026-12-30", "11:30", "Aldi", "groceries", 6640, "false", "Év végi tervezett bevásárlás"),
    ]
    raw_entries.extend(recovery_entries)

    # Add a few deterministic, low-noise realistic daily items (BKK ticket / small coffee / groceries)
    # so total row count sits comfortably in 90-120 rows (~96-105 rows).
    extra_normal_items = [
        ("2026-11-02", "12:15", "Corner Café", "coffee", 890, "false", "Ebéd utáni kávé hétfőn"),
        ("2026-11-04", "12:30", "Spar ToGo", "groceries", 1390, "false", "Kész saláta + víz két program között"),
        ("2026-11-05", "13:15", "Spar ToGo", "coffee", 880, "false", "Kávé ebédszünetben"),
        ("2026-11-07", "14:20", "Spar", "other", 1850, "false", "Baráti társasjáték snack (tervezett)"),
        ("2026-11-09", "16:40", "Aldi", "groceries", 2490, "false", "Gyümölcs + joghurt pótlás"),
        ("2026-11-11", "12:20", "Corner Café", "coffee", 910, "false", "Eszpresszó szerda délben"),
        ("2026-11-13", "12:45", "Spar", "groceries", 4590, "false", "Pénteki bevásárlás"),
        ("2026-11-14", "14:15", "Spar ToGo", "coffee", 950, "false", "Séta előtti cappuccino"),
        ("2026-11-15", "16:10", "Tesco", "groceries", 6950, "false", "Vasárnapi bevásárlás"),
        ("2026-11-16", "08:30", "BKK", "transport", 450, "false", "Vonaljegy vendégnek / extra út"),
        ("2026-11-17", "13:30", "Corner Café", "coffee", 890, "false", "Eszpresszó délutáni szünetben"),
        ("2026-11-18", "12:25", "dm", "other", 1690, "false", "Kézfertőtlenítő + papírzsebkendő"),
        ("2026-11-20", "13:15", "Spar ToGo", "coffee", 920, "false", "Péntek délutáni kávé"),
        ("2026-11-22", "13:45", "Aldi", "groceries", 5740, "false", "Hét eleji főzéshez bevásárlás"),
        ("2026-11-23", "12:15", "Corner Café", "coffee", 930, "false", "Kávé hétfői megbeszélés után"),
        ("2026-11-28", "15:30", "Spar ToGo", "coffee", 960, "false", "Délutáni kávé társasjáték előtt"),
        ("2026-11-29", "14:30", "Lidl", "groceries", 6280, "false", "Heti bevásárlás sűrű hétvégén"),
        ("2026-12-01", "13:20", "Corner Café", "coffee", 910, "false", "Kávé két program között"),
        ("2026-12-04", "17:15", "Spar", "groceries", 2890, "false", "Gyors alapanyag pótlás hétvégére"),
        ("2026-12-05", "12:15", "Tesco", "groceries", 5490, "false", "Szombati bevásárlás"),
        ("2026-12-06", "11:45", "Corner Café", "coffee", 940, "false", "Vasárnap délelőtti kávé"),
        ("2026-12-10", "16:15", "dm", "other", 1890, "false", "Magnézium pezsgőtabletta sűrű héten"),
        ("2026-12-19", "18:15", "Spar", "groceries", 3980, "false", "Hajtás végi hűtőfeltöltés"),
        ("2026-12-20", "18:00", "Spar", "other", 2100, "false", "Közös ünnepi vacsora hozzájárulás"),
        ("2026-12-21", "14:20", "BKK", "transport", 900, "false", "Két vonaljegy belvárosi sétához"),
        ("2026-12-22", "11:50", "Spar ToGo", "other", 1150, "false", "Ásványvíz + banán közösségi futás előtt"),
        ("2026-12-23", "17:15", "Corner Café", "other", 1500, "false", "Baráti forralt alma / süti"),
        ("2026-12-25", "13:30", "Spar", "other", 2450, "false", "Ünnepi desszert családi látogatásra"),
        ("2026-12-27", "16:40", "Spar ToGo", "coffee", 960, "false", "Délutáni kávé séta közben"),
        ("2026-12-28", "12:30", "Aldi", "groceries", 4350, "false", "Zöldség és reggeli két ünnep között"),
        ("2026-12-29", "17:20", "Spar ToGo", "other", 1490, "false", "Meleg tea korcsolyázás után"),
        ("2026-12-30", "15:10", "Corner Café", "coffee", 990, "false", "Évzáró kávé év végi összegzéshez"),
    ]
    raw_entries.extend(extra_normal_items)

    # Sort chronologically and assign deterministic IDs
    raw_entries.sort(key=lambda item: (item[0], item[1], item[2]))

    # Deterministic small +-0 Ft check (already exact realistic HUF integers)
    _ = rng.random()

    rows: list[dict[str, object]] = []
    for idx, (d, t, merchant, category, amount, impulse, note) in enumerate(raw_entries, start=1):
        rows.append(
            {
                "id": f"sp_{idx:03d}",
                "date": d,
                "time": t,
                "merchant": merchant,
                "category": category,
                "amount_huf": amount,
                "is_impulse_risk": impulse,
                "note": note,
            }
        )
    return rows


def build_deals_rows() -> list[dict[str, object]]:
    """Build 12 Arfigyelo-style text & indicative-price rows (no images/logos)."""
    items = [
        ("deal_01", "Milka tejcsokoládé 100g", "Spar ToGo", 699, "Lidl", 449, "optimal", 180, "Indicative Árfigyelő price; 36% cheaper than impulse buy"),
        ("deal_02", "Mizo tej 1L 2.8%", "Spar", 549, "Aldi", 389, "fastest", 0, "Indicative price; Aldi is directly along daily route"),
        ("deal_03", "Csirkemell filé 1kg", "Spar", 2490, "Lidl", 1890, "optimal", 220, "Indicative price; strong savings for 220m walk"),
        ("deal_04", "Zabpehely 500g", "Tesco", 599, "Penny", 399, "cheapest", 520, "Indicative price; best paired with weekly shop"),
        ("deal_05", "Banán 1kg", "Spar", 699, "Aldi", 499, "fastest", 50, "Indicative price; near transit stop"),
        ("deal_06", "Gyermelyi spagetti tészta 500g", "Spar", 649, "Lidl", 429, "optimal", 180, "Indicative price; bundle with chicken & passata"),
        ("deal_07", "Trappista sajt 700g", "Tesco", 2790, "Penny", 2190, "cheapest", 490, "Indicative price; 600 Ft savings worth extra walk"),
        ("deal_08", "Tojás M-es 10 db", "Spar", 999, "Aldi", 749, "fastest", 0, "Indicative price; zero detour on walk home"),
        ("deal_09", "Görög joghurt 400g", "Spar", 549, "Lidl", 379, "optimal", 180, "Indicative price; high-protein afternoon snack"),
        ("deal_10", "Pörkölt szemes kávé 250g", "Tesco", 1890, "Penny", 1390, "cheapest", 520, "Indicative price; beats 900 Ft café coffees"),
        ("deal_11", "Teljes kiőrlésű toast kenyér 500g", "Spar", 699, "Aldi", 479, "fastest", 50, "Indicative price; quick stop before 18:00"),
        ("deal_12", "Paradicsom passata 500g", "Tesco", 589, "Lidl", 389, "optimal", 180, "Indicative price; pantry staple deal"),
    ]
    rows: list[dict[str, object]] = []
    for (
        deal_id,
        item_name,
        usual_store,
        usual_price,
        best_store,
        best_price,
        route_option,
        extra_walk_m,
        note,
    ) in items:
        rows.append(
            {
                "id": deal_id,
                "item_name": item_name,
                "usual_store": usual_store,
                "usual_price_huf": usual_price,
                "best_store": best_store,
                "best_price_huf": best_price,
                "savings_huf": usual_price - best_price,
                "route_option": route_option,
                "extra_walk_m": extra_walk_m,
                "note": note,
            }
        )
    return rows


def build_public_events_rows() -> list[dict[str, object]]:
    """Build 10 Budapest community/public events matched to verified calendar FreeSlots."""
    events = [
        # Fits 2026-11-04 Wed FreeSlot 16:30-22:00
        ("evt_01", "2026-11-04", "17:30", "19:30", "Budapest Community Film Club + Popcorn", "Lágymányosi Közösségi Tér, XI. kerület", 0, "Free popcorn & tea", "social"),
        # Fits 2026-11-07 Sat FreeSlot 11:00-22:00
        ("evt_02", "2026-11-07", "15:00", "17:30", "Budapest Museum Open Afternoon", "Magyar Nemzeti Múzeum", 0, "Free entry weekend", "culture"),
        # Fits 2026-11-14 Sat FreeSlot 15:00-22:00
        ("evt_03", "2026-11-14", "16:00", "18:30", "Kopaszi-gát Sunset Walk & Hot Tea", "Kopaszi-gát, XI. kerület", 0, "Free community walk", "outdoor"),
        # Fits 2026-11-20 Fri FreeSlot 17:30-22:00
        ("evt_04", "2026-11-20", "18:00", "20:00", "Budapest Language Exchange + Snacks", "Gólya Közösségi Ház", 0, "Free tea & pogácsa", "social"),
        # Fits 2026-11-28 Sat FreeSlot 17:30-22:00
        ("evt_05", "2026-11-28", "18:00", "20:30", "Budapest Társasjáték Est", "Játszóház Közösségi Tér, IX. kerület", 0, "Free snacks & board games", "community"),
        # Fits 2026-12-04 Fri FreeSlot 12:30-17:00
        ("evt_06", "2026-12-04", "14:00", "16:00", "AI & Personal Finance Open Demo + Free Snacks", "Impact Hub Budapest, Ferenciek tere", 0, "Free sandwiches & snacks", "tech"),
        # Fits 2026-12-05 Sat FreeSlot 11:00-22:00
        ("evt_07", "2026-12-05", "14:00", "16:30", "Budapest Tech & Free Pizza Meetup", "Közösségi Klub, XI. kerület", 0, "Free pizza & drinks", "tech"),
        # Fits 2026-12-19 Sat FreeSlot 11:30-18:00
        ("evt_08", "2026-12-19", "15:00", "18:00", "Weekend Board Game Night (Free)", "Fővárosi Közösségi Klub, VIII. kerület", 0, "Free hot cocoa & games", "community"),
        # Fits 2026-12-22 Tue FreeSlot 11:45-16:00
        ("evt_09", "2026-12-22", "14:00", "15:30", "Margitsziget Community Run (Free)", "Margitsziget Atlétikai Centrum", 0, "Free 5km guided social run", "sport"),
        # Fits 2026-12-29 Tue FreeSlot 12:30-22:00
        ("evt_10", "2026-12-29", "15:00", "17:00", "Városliget Community Ice Skating Meetup", "Városligeti Műjégpálya", 1500, "Discounted group/student ticket", "sport"),
    ]
    rows: list[dict[str, object]] = []
    for eid, d, st, et, title, loc, cost, perk, cat in events:
        rows.append(
            {
                "id": eid,
                "date": d,
                "start_time": st,
                "end_time": et,
                "title": title,
                "location": loc,
                "cost_huf": cost,
                "perk": perk,
                "category": cat,
            }
        )
    return rows


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def generate_all(output_dir: Path) -> dict[str, int]:
    """Generate all four mock CSV sheets in ``output_dir`` and return row counts."""
    rng = random.Random(SEED)

    health_rows = build_health_rows(rng)
    spending_rows = build_spending_rows(rng)
    deals_rows = build_deals_rows()
    events_rows = build_public_events_rows()

    _write_csv(
        output_dir / "health_daily.csv",
        ["date", "steps", "active_minutes", "workout_count", "sleep_hours", "source"],
        health_rows,
    )
    _write_csv(
        output_dir / "spending_log.csv",
        ["id", "date", "time", "merchant", "category", "amount_huf", "is_impulse_risk", "note"],
        spending_rows,
    )
    _write_csv(
        output_dir / "deals_list.csv",
        [
            "id",
            "item_name",
            "usual_store",
            "usual_price_huf",
            "best_store",
            "best_price_huf",
            "savings_huf",
            "route_option",
            "extra_walk_m",
            "note",
        ],
        deals_rows,
    )
    _write_csv(
        output_dir / "public_events.csv",
        ["id", "date", "start_time", "end_time", "title", "location", "cost_huf", "perk", "category"],
        events_rows,
    )

    return {
        "health_daily.csv": len(health_rows),
        "spending_log.csv": len(spending_rows),
        "deals_list.csv": len(deals_rows),
        "public_events.csv": len(events_rows),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Warren UI editable mock CSV sheets.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent,
        help="Directory where the CSV sheets will be written.",
    )
    args = parser.parse_args()
    counts = generate_all(args.output_dir)
    for filename, count in counts.items():
        print(f"Generated {filename}: {count} rows -> {args.output_dir / filename}")


if __name__ == "__main__":
    main()
