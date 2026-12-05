import type { DemoDict } from "../en/demo";

export const demoHu: DemoDict = {
  meta: {
    title: "Próbáld ki",
    description: "Válassz egy napot és egy blokkot, és nézd meg, hogyan kapcsolja össze a Warren a napot a költéssel, az öt bolt árait és az útvonalat. Szemléltető adatok, semmi sem hagyja el a böngészőt.",
  },
  title: "Próbáld ki a Warrent egy napon",
  lead: "Válassz egy napot és egy blokkot. A minta, a javaslat, az árak és az útvonalak is vele változnak. Semmi sem megy sehova.",
  label: "Bemutató adatok. Az árak csak szemléltetők.",
  engraved: {
    caption: "Ebből a napból metszve",
    aria: "A kiválasztott napból rajzolt guilloche rozetta: műszak hossza, lépések, edzés és költés.",
  },
  days: {
    legend: "Válassz egy napot",
    items: {
      long: { name: "Hosszú műszak, kevés lépés", blurb: "Estére elfáradsz" },
      gym: { name: "Edzésnap", blurb: "Aktív nap, rövidebb műszak" },
      weekend: { name: "Hétvége", blurb: "Nincs műszak, van idő" },
    },
    shift: "{h} órás műszak",
    dayOff: "Szabadnap",
    steps: "{n} lépés",
    workout: "{m} perc edzés",
    noWorkout: "Nincs edzés",
    stepsAria: "Lépések a nap folyamán, összesen {n}",
    shiftAria: "Műszak {from} és {to} között",
    dateLabel: "{date}",
  },
  receipts: {
    legend: "Válassz egy blokkot",
    items: {
      lidl: { name: "Lidl bevásárlás", store: "Lidl" },
      tesco: { name: "Tesco bevásárlás", store: "Tesco" },
      takeaway: { name: "Ételrendelés", store: "Ételrendelés" },
    },
    count: "{n} tétel",
    scan: { name: "Saját blokk beolvasása", note: "Az alkalmazásban érhető el" },
    total: "Összesen",
  },
  result: {
    heading: "Amit a Warren lát",
    empty: "Válassz egy blokkot, és megmutatjuk, mit olvas ki belőle a Warren.",
    reset: "Másik nap kipróbálása",
    patternMore: "Az ilyen napokon {x}‑szor annyit költesz kiszállított ételre.",
    patternLess: "Az ilyen napokon {pct}%‑kal kevesebbet költesz kiszállított ételre.",
    patternMeta: "Szemléltető minta erre a napfajtára",
    nudge: {
      titles: { swap: "Az otthoni vacsora közelebb van, mint gondolnád", store: "Ugyanaz a kosár, alacsonyabb áron", best: "Már most okosan vásárolsz" },
      swap: {
        long: "Egy hosszú műszak után a kiszállítás a kézenfekvő választás, és ez rendben van. Ugyanez az este otthon {home}, nem {order}. Próbáld ki havonta {n} estén.",
        gym: "Edzés után laktató kaja kell, és ez rendben van. Ugyanez az este otthon {home}, nem {order}. Próbáld ki havonta egyszer, kényszer nélkül.",
        weekend: "Hétvégén van idő főzni. Ugyanez az este otthon {home}, nem {order}. Próbáld ki havonta {n} hétvégi estén.",
      },
      store: "Ez a kosár {store} üzletében {cheap}, {from} üzletében {paid}. A Warren előbb megnézi az alábbi útvonalat, és csak utána javasol váltást.",
      best: "A(z) {store} már most a legolcsóbb ennél a kosárnál. A Warren csak akkor szól, ha valódi megtakarítást talál.",
      dayNote: {
        long: "Egy hosszú műszak után minden plusz perc többet számít.",
        gym: "Aktív napon kevésbé zavar egy hosszabb séta a boltig.",
        weekend: "Hétvégén jut idő a távolabbi boltra is.",
      },
      saving: "{amount} / hó",
    },
    prices: {
      heading: { grocery: "Ugyanez a kosár öt boltban", takeaway: "Ugyanez az este otthon főzve, öt boltban" },
      cheapest: "Legolcsóbb",
      paid: { grocery: "Fizettél: {amount} ({store})", takeaway: "A rendelés ára {amount} volt" },
      details: "Tételenként",
      product: "Termék",
      tableCaption: "Az egyes termékek ára öt boltban, forintban. Minden sorban a legalacsonyabb ár van kiemelve.",
    },
    routes: {
      heading: "Leggyorsabb, optimális, legolcsóbb",
      fastest: "Leggyorsabb",
      optimal: "Optimális",
      cheapest: "Legolcsóbb",
      badge: "A mai napra a legjobb",
      minutes: "{n} perc",
      verdict: {
        single: "A(z) {store} egyszerre a legközelebbi és a legolcsóbb, így nincs mit mérlegelni.",
        worth: "A(z) {cheap} {min} perccel messzebb van, mint a(z) {fast}, de {saving} megtakarítást hoz a kosáron. Ez többet ér a plusz idő {breakEven} értékénél egy ilyen napon, ezért megéri a kitérőt.",
        notWorth: "Nem éri meg a kitérőt. A(z) {cheap} {saving} megtakarítást hoz, de a plusz {min} perc egy ilyen napon {breakEven} értékű. A(z) {optimal} nyer.",
        middle: "A(z) {optimal} a legjobb kompromisszum: se nem a legközelebbi, se nem a legolcsóbb, de az idődet is beszámítva a legkevesebbe kerül.",
      },
      assumption: "Az idők oda-vissza értendők. Bemutató feltevés: egy ilyen napon az idődet percenként {value} értékűnek vesszük.",
    },
  },
};
