"""Redaction: raw rows (with personal data) -> public ``Transaction`` rows.

Approach
--------
A statement row arrives as printed: a description (several printed lines joined with
" | ") and sometimes a separate counterparty column. From that we keep only a short
"merchant" string: where the money went or came from. Everything else is cut.

The merchant source is the counterparty if the layout has one, otherwise the description.
For card rows without a counterparty the first description line is tried first, because
banks print their clean merchant name there ("Coop | To: ... | Card: ..."). Rows of kind
``internal`` (own savings/pockets/currency exchange/top-ups) never go through the person
rule and keep currency codes ("Exchange to EUR"). Each " | " segment is cleaned on its
own, in this order:

1. **Pattern scrub** - regexes remove IBANs, Hungarian 8-8(-8) account numbers, full or
   masked card numbers (``4567 89** **** 1234``, ``****1234``, ``*1234``), e-mails, phone
   numbers, dates and times.
2. **Statement secrets** - every string the bank adapter harvested from the statement
   header (``StatementContext``: holder names, account numbers, addresses, other secrets)
   is removed, matched case- and accent-insensitively with any separators in between.
3. **Free-text labels** - "Közlemény:", "Megjegyzés:", "Reference:", address/phone/e-mail
   labels and the like: the label AND the rest of the segment are dropped, because the
   value is free text typed by a person (it can contain anything).
4. **English direction prefixes** - "To", "From", "Payment from", "Sent money to", ...
   are stripped and remembered: what follows is a counterparty name.
5. **Boilerplate** - transaction-type words in Hungarian and English ("Vásárlás",
   "Kártyás vásárlás", "POS", "Card payment", "Átutalás", "Terhelés", "Jóváírás",
   "Megbízó", "Kedvezményezett", "Ref", "Tranzakció azonosító", currency codes, ...)
   are removed. The merchant text itself is kept.
6. **Token filter** - the segment is split into words. Number-like words (amounts,
   references, digit runs, masked numbers), words with 6+ digits and IBAN stubs are
   dropped. Then:

   * a segment made only of holder-name words is an *own-account* marker;
   * for kinds ``transfer``/``other``/``direct_debit``, a segment that looks like a private
     person (2-4 capitalised name words, no company marker, not a known brand, and a common
     Hungarian given/family name, a "-né" form or an English "To/From" prefix) is a
     *person* marker;
   * otherwise every word that matches a holder-name / address / secret token is dropped
     and the rest is kept as merchant text.

The row then becomes: the kept merchant text (if any) -> else ``PRIVATE_TRANSFER`` (a
person was the only counterparty) -> else "Own transfer" (only the holder's own name was
there) -> else ``UNKNOWN_MERCHANT``. If the counterparty gives nothing usable the
description is tried the same way.

Finally the merchant goes through the very same detector that ``assert_no_leaks`` uses; a
merchant that still trips it becomes ``UNKNOWN_MERCHANT``. ``assert_no_leaks`` is kept as
an independent defence-in-depth check for the pipeline: it raises ``LeakError`` naming
only the leak kind and the row index, never the leaked value.

Pure stdlib (``re``, ``unicodedata``).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from .models import PRIVATE_TRANSFER, UNKNOWN_MERCHANT, RawTransaction, StatementContext, Transaction

OWN_TRANSFER = "Own transfer"
MAX_MERCHANT_LEN = 60

# Kinds whose counterparty can be a private person.
_PERSON_KINDS = frozenset({"transfer", "other", "direct_debit"})
# Kinds where a row naming only the holder is a move between the holder's own accounts.
_OWN_KINDS = _PERSON_KINDS | {"internal"}


class LeakError(RuntimeError):
    """A redacted row still contains personal data from the statement."""


# --------------------------------------------------------------------------------------
# Text folding
# --------------------------------------------------------------------------------------


def _fold_char(ch: str) -> str:
    decomposed = unicodedata.normalize("NFKD", ch)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def _fold(text: str) -> str:
    """Casefold and strip accents: "Kovácsné ÉVA" -> "kovacsne eva"."""
    return "".join(_fold_char(c) for c in text)


def _fold_with_map(text: str) -> tuple[str, list[int]]:
    """Folded text plus, for every folded char, the index of the original char."""
    out: list[str] = []
    index: list[int] = []
    for i, ch in enumerate(text):
        for c in _fold_char(ch):
            out.append(c)
            index.append(i)
    return "".join(out), index


def _remove_folded(text: str, pattern: re.Pattern[str]) -> str:
    """Remove every match of ``pattern`` (written for folded text) from the original text."""
    folded, index = _fold_with_map(text)
    pieces: list[str] = []
    last = 0
    for m in pattern.finditer(folded):
        if m.start() == m.end():
            continue
        start, end = index[m.start()], index[m.end() - 1] + 1
        pieces.append(text[last:start])
        pieces.append(" ")
        last = end
    pieces.append(text[last:])
    return "".join(pieces)


def _cut_at_folded(text: str, pattern: re.Pattern[str]) -> tuple[str, bool]:
    """Truncate the original text where ``pattern`` first matches its folded form."""
    folded, index = _fold_with_map(text)
    m = pattern.search(folded)
    if not m:
        return text, False
    return text[: index[m.start()]] if m.start() < len(index) else text, True


def _words_re(phrases: list[str], suffix: str = "") -> re.Pattern[str]:
    """Whole-word, accent-insensitive regex for a list of (multi-word) phrases."""
    alts = []
    for phrase in sorted({_fold(p) for p in phrases}, key=len, reverse=True):
        words = [re.escape(w) for w in phrase.split()]
        alts.append(r"[\s.\-]*".join(words))
    return re.compile(r"(?<!\w)(?:" + "|".join(alts) + r")(?!\w)" + suffix)


# --------------------------------------------------------------------------------------
# Patterns for personal data that needs no context
# --------------------------------------------------------------------------------------

# Spec-wide IBAN (2 letters, 2 digits, 10-30 alnum, optional single spaces). Used by the
# leak detector. For cleaning we use the conservative form below so the regex does not
# swallow the merchant name printed right after an IBAN.
_IBAN_ANY = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]){10,30}\b")
_IBAN_CLEAN = [
    re.compile(r"\b[A-Z]{2}\d{2} ?[A-Z0-9]{4}(?: ?\d{4}){1,7}(?: ?\d{1,3})?\b"),
    re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{10,30}\b"),
]
_HU_ACCOUNT = re.compile(r"(?<!\d)\d{8}[\s\-]\d{8}(?:[\s\-]\d{8})?(?!\d)")
_CARD = [
    # 4567 89** **** 1234 / 4567-89XX-XXXX-1234 / 4567891234561234
    re.compile(r"(?<![\w*])\d{4}[ \-]?[\d*Xx]{2,4}[ \-]?[\d*Xx]{4}[ \-]?\d{2,4}(?![\w*])"),
    # **** 1234 / ****1234 / XXXX XXXX XXXX 1234
    re.compile(r"(?<![\w*])(?:[*Xx]{4}[ \-]?){1,3}\d{4}(?!\w)"),
    # *1234 / **34
    re.compile(r"(?<![\w*])\*+ ?\d{2,4}(?!\w)"),
]
_EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_PHONE = [
    re.compile(r"(?:\+|(?<![\w\-])00)\d{1,3}[\s/\-]?\(?\d{1,3}\)?(?:[\s/\-]?\d{2,4}){2,3}(?!\d)"),
    re.compile(r"(?<!\d)06[\s/\-]?\(?\d{1,2}\)?[\s/\-]?\d{3}[\s/\-]?\d{3,4}(?!\d)"),
]
_LONG_DIGITS = re.compile(r"\d(?:[\s\-]?\d){5,}")

_MONTHS = (
    "januar jan februar febr feb marcius marc aprilis apr majus maj junius jun julius jul "
    "augusztus aug szeptember szept okt oktober november nov december dec "
    "january march mar april may june july august september sep sept october oct"
).split()
_MONTH_RE = "(?:" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + r")\.?"
_DATE_TIME = [
    re.compile(r"(?<!\d)\d{4}[.\-/] ?\d{1,2}[.\-/] ?\d{1,2}\.?(?!\d)"),
    re.compile(r"(?<!\d)\d{1,2}[.\-/]\d{1,2}[.\-/]\d{2,4}\.?(?!\d)"),
    re.compile(r"(?<!\d)\d{1,2}:\d{2}(?::\d{2})?(?!\d)"),
]
# Dates with month names; matched on folded text ("márc." -> "marc.").
_DATE_WORDS = [
    re.compile(r"(?<!\w)(?:\d{4}\.? )?" + _MONTH_RE + r" ?\d{1,2}\.?(?:,? \d{4})?(?!\w)"),
    re.compile(r"(?<!\w)\d{1,2}\.? " + _MONTH_RE + r"(?: \d{4})?(?!\w)"),
]

# --------------------------------------------------------------------------------------
# Word lists
# --------------------------------------------------------------------------------------

# Labels whose VALUE is free text (message, address, contact): drop label + rest of segment.
_FREE_TEXT_LABELS = _words_re(
    [
        "közlemény", "közl", "megjegyzés", "üzenet", "leírás", "kozlemeny/megjegyzes",
        "reference", "payment reference", "note", "notes", "message", "memo",
    ],
    suffix=r"(?:\s*:|\s|$)",
)
_SENSITIVE_LABELS = _words_re(
    [
        "cím", "lakcím", "address", "számlatulajdonos", "tulajdonos", "account holder",
        "számlaszám", "számlaszáma", "partner számlaszáma", "ellenszámla", "számla",
        "account number", "account", "iban", "bic", "swift",
        "ügyfélazonosító", "ügyfélszám", "ügyfél azonosító", "ügyfél", "customer id",
        "adóazonosító", "adószám", "adóazonosító jel", "tax id",
        "e-mail", "email", "telefon", "telefonszám", "tel", "phone", "mobile",
        "kártyaszám", "kártya", "bankkártya száma", "card", "card number",
    ],
    suffix=r"\s*:",
)

# Prefixes in front of a counterparty name (mostly neobanks). Stripped and remembered.
_NAME_PREFIX = re.compile(
    r"^\s*(?:" + "|".join(
        sorted(
            [
                "to", "from", "payment to", "payment from", "transfer to", "transfer from",
                "sent to", "sent money to", "money sent to", "received from",
                "received money from", "money received from", "money added from",
                "paid to", "paid by", "payment received from",
            ],
            key=len,
            reverse=True,
        )
    ) + r")(?:\s*:\s*|\s+)",
)

_BOILERPLATE = [
    # Hungarian transaction types and column labels
    "vásárlás", "kártyás vásárlás", "bankkártyás vásárlás", "vásárlás kártyával", "kártyával",
    "kártyavásárlás", "pos vásárlás", "pos", "pos terminál", "terminál", "érintéses",
    "érintés nélküli", "kártyatranzakció", "átutalás", "forint átutalás", "deviza átutalás",
    "azonnali átutalás", "eseti átutalás", "bejövő átutalás", "kimenő átutalás",
    "rendszeres átutalás", "állandó átutalás", "átvezetés", "átutalási megbízás",
    "csoportos beszedés", "csoportos beszedési megbízás", "beszedési megbízás", "beszedés",
    "megbízás", "terhelés", "jóváírás", "jóv", "jóv.kód", "megbízó", "megbízó neve",
    "kedvezményezett", "kedvezményezett neve", "jogosult", "jogosult neve", "partner",
    "partner neve", "kereskedő", "kereskedo", "elfogadó", "helyszín", "név", "neve",
    "ref", "referencia", "hivatkozás", "tranzakció azonosító", "tranzakcióazonosító",
    "tranzakció", "azonosító", "engedélyszám", "engedélyezési kód", "eng", "auth",
    "auth kód", "auth code", "authorisation code", "authorization code", "könyvelés",
    "könyvelés dátuma", "könyvelési dátum", "értéknap", "ért", "tranzakció dátuma", "dátum",
    "összeg", "eredeti összeg", "árfolyam", "foglalás", "zárolás", "részére", "javára",
    "belföldi", "külföldi", "bankkártya", "kártya",
    # English
    "card payment", "card purchase", "card transaction", "card transaction of", "purchase",
    "payment", "pos purchase", "contactless", "transfer", "bank transfer", "incoming transfer",
    "outgoing transfer", "incoming payment", "outgoing payment", "sepa", "sepa transfer",
    "instant transfer", "direct debit", "standing order", "debit", "credit", "transaction",
    "transaction id", "transaction date", "terminal id", "merchant", "beneficiary", "payee",
    "payer", "sender", "recipient", "exchange rate", "value date", "booking date", "amount",
    "original amount", "issued by", "card ending in", "card ending", "visa", "mastercard",
    "maestro", "apple pay", "google pay", "id", "card",
]
_BOILERPLATE_RE = _words_re(_BOILERPLATE, suffix=r"\.?:?")
# Currency words are noise in a merchant, except in internal moves ("Exchange to EUR").
_CURRENCY_RE = _words_re(
    "huf ft forint eur euro usd gbp chf pln czk ron sek nok dkk jpy cad aud rsd bgn".split(),
    suffix=r"\.?:?",
)

# Leftover glue words at the edges of a merchant ("Top-Up by", "of SPAR").
_EDGE_STOPWORDS = frozenset(
    "by to from via at for of on in the a an and és a az re ra nak nek tol tól u".split()
)

_EDGE_PUNCT = " \t,;:|*#()[]{}<>\"'`.!?_~=+-/\\"

# Legal forms and organisation words: a name containing one is never a private person.
_COMPANY_MARKERS = frozenset(_fold(w) for w in """
    kft zrt nyrt bt kkt rt kht ev e.v nonprofit közhasznú ltd limited gmbh inc llc sa bv ag
    plc srl sro spa sas sarl oy ab as nv kg ohg co corp corporation company
    egyesület alapítvány önkormányzat hivatal kormányhivatal nav bank biztosító iskola
    egyetem főiskola szolgáltató szövetkezet takarék takarékszövetkezet pénztár
    egészségpénztár nyugdíjpénztár társasház közös képviselet kamara kórház klinika rendelő
    patika gyógyszertár étterem bisztró kávézó cukrászda pékség büfé pizzéria hotel szálloda
    panzió áruház bolt üzlet shop store market piac központ intézet óvoda bölcsőde gimnázium
    templom plébánia egyház klub club sport kiadó stúdió iroda ügyvédi közjegyző posta művek
    közművek vízművek telekom energia gáz áram foundation trust group holding services
    service international global hungary magyarország europe center centre szent állami
    rendőrség kincstár ügynökség tv rádió media online net com hu travel tours airlines
    airways parking parkoló autópálya benzinkút töltőállomás automata atm kft. zrt. nyrt.
    savings vault pocket account számla megtakarítás
""".split())

# Brands that must never be mistaken for a person's name.
_BRANDS = frozenset(_fold(w) for w in """
    spar tesco lidl aldi auchan penny cba coop príma rossmann dm müller ikea obi praktiker
    decathlon mediamarkt emag alza wolt foodora netpincér bolt uber mol omv shell bkk máv
    volán volánbusz telekom yettel telenor vodafone digi netflix spotify hbo disney apple
    google amazon microsoft steam paypal revolut wise otp erste cib mbh raiffeisen unicredit
    granit magnet mcdonalds mcdonald's kfc burger starbucks costa zara pepco tedi kika jysk
    libri alexandra humanic deichmann bipa mvm elmű főgáz főtáv díjnet benu euronics
    allianz generali groupama uniqa posta
""".split())

_GIVEN_NAMES = frozenset(_fold(w) for w in """
    Ádám Adrián Ákos Aladár Albert Alex Alexander András Andor Antal Árpád Attila Balázs
    Bálint Barnabás Béla Bence Bendegúz Benedek Bertalan Botond Csaba Dániel Dávid Dénes
    Dezső Domonkos Dominik Elemér Endre Erik Ernő Ervin Ferenc Gábor Gergely Gergő Géza
    György Gyula Imre István Iván Jakab János Jenő József Kálmán Károly Kristóf Krisztián
    László Lajos Lőrinc Levente Marcell Márton Márk Máté Mátyás Mihály Miklós Milán Nándor
    Norbert Olivér Oszkár Ottó Pál Patrik Péter Richárd Róbert Roland Rudolf Sándor Sebestyén
    Szabolcs Tamás Tibor Tivadar Vince Viktor Vilmos Zalán Zoltán Zsolt Zsombor Barna Benjámin
    Ágnes Ágota Anikó Anita Anna Annamária Beáta Boglárka Borbála Brigitta Csilla Dóra Dorina
    Dorottya Edit Emese Emma Enikő Erika Erzsébet Eszter Éva Fanni Flóra Gabriella Gizella
    Hajnalka Hanna Ibolya Ildikó Ilona Irén Irma Jolán Judit Júlia Julianna Kata Katalin Kinga
    Kitti Klára Krisztina Laura Lilla Lili Lívia Luca Magdolna Margit Mária Marianna Márta
    Melinda Mónika Nikolett Nikoletta Nóra Noémi Orsolya Petra Piroska Réka Rita Róza Rózsa
    Sára Szilvia Tímea Valéria Veronika Viktória Viola Vivien Zita Zoé Zsófia Zsuzsanna Zsuzsa
    Gyöngyi Henrietta Adrienn Andrea Barbara Bernadett Diána Dalma Evelin Helga Ivett Jázmin
    Kamilla Kornélia Mariann Rebeka Szandra Tünde Mia Bianka Alexandra Natasa Olga Teréz
    Aranka Etelka Kriszta Hedvig Erna Lenke Panna Csenge Zorka Dorka Villő Liliána
    John James Michael William Thomas George Paul Mark Peter Daniel David Sarah Emily Mary
    Jennifer Elizabeth Anne Maria Anna Laura
""".split())

_SURNAMES = frozenset(_fold(w) for w in """
    Nagy Kovács Tóth Szabó Horváth Varga Kiss Molnár Németh Farkas Balogh Papp Takács Juhász
    Lakatos Mészáros Oláh Simon Rácz Fekete Szilágyi Török Fehér Balázs Gál Kis Szűcs Kocsis
    Orsós Pintér Fodor Szalai Sipos Lukács Gulyás Biró Király Balog László Katona Jakab
    Bogdán Sándor Boros Fazekas Kelemen Antal Somogyi Orosz Fülöp Veres Vincze Hegedűs Budai
    Deák Pap Bálint Pál Illés Vörös Vass Bognár Lengyel Fábián Bodnár Hajdu Halász Jónás
    Kozma Máté Székely Gáspár Pásztor Bakos Dudás Major Orbán Barta Kun Pataki Bencze Szekeres
""".split())

_HONORIFICS = frozenset("dr dr. ifj ifj. id id. özv özv. prof prof. mr mrs ms miss mx".split())

# Words that occur in addresses but identify nobody; not treated as address secrets.
_GENERIC_ADDRESS_WORDS = frozenset(_fold(w) for w in """
    utca út útja tér körút krt sétány köz sor fasor sugárút lépcsőház emelet ajtó em hrsz
    budapest hungary magyarország street road avenue ave square district kerület ker floor
    door apartment apt flat house lakás
""".split())


# --------------------------------------------------------------------------------------
# Secrets from the statement header
# --------------------------------------------------------------------------------------


@dataclass
class _Secrets:
    phrases: list[str] = field(default_factory=list)  # folded, whitespace-collapsed strings
    numbers: list[str] = field(default_factory=list)  # digits-only forms with >= 6 digits
    tokens: set[str] = field(default_factory=set)  # folded alnum words (names, streets, ...)
    holder_tokens: set[str] = field(default_factory=set)
    phrase_re: re.Pattern[str] | None = None  # numbers, addresses, other secrets
    holder_re: re.Pattern[str] | None = None  # holder names (kept apart to spot own transfers)


def _alnum_words(folded: str) -> list[str]:
    return re.findall(r"[^\W_]+", folded)


def _build_secrets(ctx: StatementContext) -> _Secrets:
    s = _Secrets()
    groups = [
        (ctx.holder_names, "name"),
        (ctx.addresses, "address"),
        (ctx.account_numbers, "number"),
        (ctx.other_secrets, "other"),
    ]
    regexes: dict[str, list[str]] = {"name": [], "rest": []}
    for values, group in groups:
        for value in values:
            if not value or not value.strip():
                continue
            folded = " ".join(_fold(value).split())
            digits = re.sub(r"\D", "", folded)
            if len(digits) >= 6:
                s.numbers.append(digits)
            if len(folded) >= 4:
                s.phrases.append(folded)
                chunks = _alnum_words(folded)
                if chunks:
                    regexes["name" if group == "name" else "rest"].append(
                        r"[\W_]*".join(re.escape(c) for c in chunks)
                    )
            if "@" in folded:  # e-mail: matched as a whole, its pieces (".com") are not names
                continue
            for word in _alnum_words(folded):
                if len(word) < 3 or word.isdigit() or word in _HONORIFICS:
                    continue
                if group == "number":
                    continue
                if group in ("address", "other") and (
                    word in _GENERIC_ADDRESS_WORDS or any(ch.isdigit() for ch in word)
                ):
                    continue
                s.tokens.add(word)
                if group == "name":
                    s.holder_tokens.add(word)
    def compile_any(alts: list[str]) -> re.Pattern[str] | None:
        if not alts:
            return None
        body = "|".join(sorted(alts, key=len, reverse=True))
        return re.compile(r"(?<![^\W_])(?:" + body + r")(?![^\W_])")

    s.phrase_re = compile_any(regexes["rest"])
    s.holder_re = compile_any(regexes["name"])
    return s


# --------------------------------------------------------------------------------------
# Leak detection (shared by cleaning and ``assert_no_leaks``)
# --------------------------------------------------------------------------------------


def _find_leak(merchant: str, secrets: _Secrets) -> str | None:
    """Return the KIND of personal data found in ``merchant`` (never the value), or None."""
    if not merchant:
        return None
    folded = " ".join(_fold(merchant).split())
    for phrase in secrets.phrases:
        if re.search(r"(?<![^\W_])" + re.escape(phrase) + r"(?![^\W_])", folded):
            return "statement header value"
    compact = re.sub(r"[\s\-]", "", folded)
    if any(num in compact for num in secrets.numbers):
        return "statement account/ID number"
    if secrets.tokens.intersection(_alnum_words(folded)):
        return "holder name/address token"
    checks: list[tuple[str, list[re.Pattern[str]]]] = [
        ("IBAN", [_IBAN_ANY]),
        ("account number", [_HU_ACCOUNT]),
        ("card number", _CARD),
        ("e-mail address", [_EMAIL]),
        ("phone number", _PHONE),
        ("long digit run", [_LONG_DIGITS]),
    ]
    for kind, patterns in checks:
        if any(p.search(merchant) for p in patterns):
            return kind
    return None


# --------------------------------------------------------------------------------------
# Segment cleaning
# --------------------------------------------------------------------------------------


@dataclass
class _Segment:
    text: str = ""  # safe merchant text left in this segment
    person: bool = False  # the segment named a private person
    holder: bool = False  # the segment named only the account holder


def _scrub_patterns(text: str) -> str:
    for p in [_EMAIL, *_IBAN_CLEAN, _HU_ACCOUNT, *_CARD, *_PHONE, *_DATE_TIME]:
        text = p.sub(" ", text)
    for p in _DATE_WORDS:
        text = _remove_folded(text, p)
    return text


def _is_numberish(word: str) -> bool:
    """Amounts, references, masked numbers, IBAN stubs: no merchant information."""
    if re.fullmatch(r"[\d*xX.,:/\-+()%]+", word) and re.search(r"[\d*]", word):
        return True
    if re.fullmatch(r"[*xX]{3,}", word):
        return True
    if sum(c.isdigit() for c in word) >= 6:
        return True
    if re.fullmatch(r"[A-Z]{2}\d{2}", word):  # IBAN country + check digits
        return True
    return False


def _name_like(word: str) -> bool:
    """Capitalised (Title or ALL CAPS) alphabetic word, hyphens and apostrophes allowed."""
    parts = re.split(r"[\-']", word)
    for part in parts:
        if not part or not part.isalpha() or not part[0].isupper():
            return False
        if len(part) > 1 and not (part[1:].islower() or part[1:].isupper()):
            return False
    return True


def _is_title(word: str) -> bool:
    return any(c.islower() for c in word)


def _looks_like_person(words: list[str], kind: str, had_prefix: bool) -> bool:
    if kind not in _PERSON_KINDS:
        return False
    core = [
        w for w in words
        if _fold(w) not in _HONORIFICS and not re.fullmatch(r"[A-ZÁÉÍÓÖŐÚÜŰ]\.", w)
    ]
    if not core or len(core) > 4:
        return False
    if not all(_name_like(w) for w in core):
        return False
    folded = [_fold(w) for w in core]
    for f in folded:
        parts = set(re.split(r"[\-'.]", f)) | {f, f.replace(".", "")}
        if parts & _COMPANY_MARKERS or parts & _BRANDS:
            return False

    def given(f: str) -> bool:
        parts = re.split(r"[\-']", f)
        return any(p in _GIVEN_NAMES or (p.endswith("ne") and p[:-2] in _GIVEN_NAMES) for p in parts)

    has_given = any(given(f) for f in folded)
    ne_form = any(w.endswith(("né", "NÉ")) for w in core)
    has_surname = any(p in _SURNAMES for f in folded for p in re.split(r"[\-']", f))
    all_title = all(_is_title(w) for w in core)

    if len(core) == 1:
        # "To Gábor": a lone word is only a person behind a prefix and with a known name.
        return had_prefix and has_given
    if had_prefix or has_given or ne_form:
        return True
    if has_surname and all_title:
        return True
    # Fallback for transfers: "Kertész Ottokár" - Title Case, 2-3 words, nothing company-like.
    return kind == "transfer" and all_title and len(core) <= 3


def _clean_segment(segment: str, kind: str, secrets: _Secrets) -> tuple[_Segment, bool]:
    """Clean one printed line. Returns the segment and whether a free-text label ended it."""
    text = " ".join(segment.split())
    text = _scrub_patterns(text)
    if secrets.phrase_re is not None:
        text = _remove_folded(text, secrets.phrase_re)
    text, cut_free = _cut_at_folded(text, _FREE_TEXT_LABELS)
    text, cut_sensitive = _cut_at_folded(text, _SENSITIVE_LABELS)
    # Put a space after colons so "Partner:Nagy" splits; times are already gone.
    text = text.replace(":", ": ")

    had_prefix = False
    folded = _fold(text)
    m = _NAME_PREFIX.match(folded)
    if m:
        had_prefix = True
        _, index = _fold_with_map(text)
        text = text[index[m.end() - 1] + 1 :] if m.end() <= len(index) else ""

    text = _remove_folded(text, _BOILERPLATE_RE)
    if kind != "internal":
        text = _remove_folded(text, _CURRENCY_RE)
    holder_seen = False
    if secrets.holder_re is not None:
        without_holder = _remove_folded(text, secrets.holder_re)
        holder_seen = without_holder != text
        text = without_holder

    words = []
    for raw in text.split():
        w = raw.strip(_EDGE_PUNCT)
        if not w or _is_numberish(w):
            continue
        words.append(w)
    while words and _fold(words[0]) in _EDGE_STOPWORDS:
        words.pop(0)
    while words and _fold(words[-1]) in _EDGE_STOPWORDS:
        words.pop()

    seg = _Segment()
    ended = cut_free and not (text.strip(_EDGE_PUNCT))
    if not words:
        seg.holder = holder_seen
        return seg, ended

    word_tokens = [_alnum_words(_fold(w)) for w in words]
    if all(toks and set(toks) <= secrets.holder_tokens for toks in word_tokens):
        seg.holder = True
        return seg, ended
    if _looks_like_person(words, kind, had_prefix):
        seg.person = True
        return seg, ended

    kept = [w for w, toks in zip(words, word_tokens) if not secrets.tokens.intersection(toks)]
    while kept and _fold(kept[0]) in _EDGE_STOPWORDS:
        kept.pop(0)
    while kept and _fold(kept[-1]) in _EDGE_STOPWORDS:
        kept.pop()
    seg.text = " ".join(kept)
    return seg, ended


def _cap(text: str) -> str:
    if len(text) <= MAX_MERCHANT_LEN:
        return text
    cut = text[: MAX_MERCHANT_LEN + 1]
    if " " in cut:
        cut = cut[: cut.rindex(" ")]
    return cut[:MAX_MERCHANT_LEN].rstrip(_EDGE_PUNCT)


def _merchant_from(source: str, kind: str, secrets: _Secrets) -> str | None:
    """Merchant for one source string, a placeholder, or None if nothing was there."""
    segments: list[_Segment] = []
    skip_next = False
    for part in re.split(r"\s*\|\s*|\n", source):
        if skip_next:
            skip_next = False
            continue
        seg, ended_on_label = _clean_segment(part, kind, secrets)
        segments.append(seg)
        skip_next = ended_on_label  # "Közlemény:" alone on its line: the next line is its value

    # De-duplicate lines that fold to the same text ("Számlavezetési díj | SZAMLAVEZETESI DIJ").
    # The later one wins: the merchant line is usually printed after the type header.
    by_key: dict[str, str] = {}
    for seg in segments:
        if seg.text:
            key = _fold(seg.text)
            by_key.pop(key, None)
            by_key[key] = seg.text
    texts = list(by_key.values())
    if texts:
        merchant = _cap(" ".join(texts))
        return merchant if _find_leak(merchant, secrets) is None else UNKNOWN_MERCHANT
    if any(seg.person for seg in segments):
        return PRIVATE_TRANSFER
    if any(seg.holder for seg in segments):
        return OWN_TRANSFER if kind in _OWN_KINDS else UNKNOWN_MERCHANT
    return None


def _clean_merchant(tx: RawTransaction, secrets: _Secrets) -> str:
    sources = [tx.counterparty, tx.description]
    if tx.kind == "card" and not (tx.counterparty and tx.counterparty.strip()):
        # Card rows: the first printed line is usually the bank's clean merchant name
        # ("Coop | To: Example Kft. ... | Card: ..."). Fall back to the whole description.
        sources.insert(0, re.split(r"\s*\|\s*|\n", tx.description, maxsplit=1)[0])
    for source in sources:
        if source and source.strip():
            merchant = _merchant_from(source, tx.kind, secrets)
            if merchant and merchant != UNKNOWN_MERCHANT:
                return merchant
    return UNKNOWN_MERCHANT


# --------------------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------------------


def redact_transactions(ctx: StatementContext, raw: list[RawTransaction]) -> list[Transaction]:
    """Turn raw statement rows into public rows. Zero-amount rows are skipped."""
    secrets = _build_secrets(ctx)
    out: list[Transaction] = []
    for tx in raw:
        if tx.amount == 0:
            continue
        out.append(
            Transaction(
                date=tx.booking_date,
                amount=abs(tx.amount),
                currency=tx.currency,
                direction="out" if tx.amount < 0 else "in",
                merchant=_clean_merchant(tx, secrets),
                kind=tx.kind,
            )
        )
    return out


def assert_no_leaks(ctx: StatementContext, txs: list[Transaction]) -> None:
    """Raise ``LeakError`` if any merchant still contains personal data.

    The message names the kind of data and the row index only, never the value.
    """
    secrets = _build_secrets(ctx)
    for i, tx in enumerate(txs):
        kind = _find_leak(tx.merchant, secrets)
        if kind is not None:
            raise LeakError(f"row {i}: merchant contains personal data ({kind})")
