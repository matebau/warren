import type { HomeDict } from "../en/home";

// Főoldali szövegek (tegező hangnem). A számok szintetikus demóadatok egy mintanapra.

export const homeHu = {
  meta: {
    title: "Warren: minden nap mintát hagy",
    description:
      "A Warren összeköti a blokkjaidat a napoddal (lépések, műszak, edzés), és megmutatja, hol olcsóbb ugyanaz a kosár. Próbáld ki a böngésződben, regisztráció nélkül.",
  },
  hero: {
    titleLead: "Minden nap mintát hagy.",
    titleMark: "A Warren kiolvassa.",
    sub: "A Warren összeköti a blokkjaidat a napoddal (lépések, műszak, edzés), és megmutatja, hol olcsóbb ugyanaz a kosár.",
    cta: "Próbáld ki",
    download: "Letöltés",
    reassurance: "Regisztráció nélkül, a böngésződben fut.",
    chipSteps: "2 140 lépés",
    chipSaving: "−18 400 Ft / hó",
    note: "Mintanap, szintetikus demóadatok.",
    deviceLabel:
      "A Warren Ma képernyője egy mintanapról: 10,5 órás műszak, 2 140 lépés, 6 890 Ft költés, és egy javaslat, amivel havonta kb. 18 400 Ft spórolható. Demóadatok.",
  },
  screens: {
    demo: "Demó",
    today: "Ma",
    date: "dec. 1., kedd",
    shift: "Műszak",
    shiftValue: "10,5 ó",
    steps: "Lépés",
    stepsValue: "2 140",
    spent: "Költés",
    spentValue: "6 890 Ft",
    patternTitle: "A mai minta",
    calendarTitle: "Naptár",
    shiftName: "Műszak",
    shiftRange: "08:00–18:30",
    shiftHours: "10 ó 30 p",
    freeEvening: "Szabad este",
    stepsTitle: "Lépések",
    stepsGoal: "/ 8 000",
    stepsWorkout: "Ma nem volt edzés",
    receiptTitle: "Új blokk",
    receiptSource: "eNyugtán át · 19:45",
    receiptStore: "Ételrendelés",
    receiptLines: [
      { name: "Pizza, nagy", amount: 4590 },
      { name: "Kiszállítás", amount: 1500 },
      { name: "Üdítő", amount: 800 },
    ],
    receiptTotal: "Összesen",
    nudgeTitle: "A Warren észrevette",
    nudgeBody: "A hosszú, kevés lépéses napok havi kb. 18 400 Ft ételrendelésbe kerülnek.",
    nudgeSaving: "−18 400 Ft / hó",
    nudgeBasket: "Vasárnapi főzős kosár",
    nudgeStores: [
      { store: "Lidl", price: 7420 },
      { store: "Spar", price: 9180 },
    ],
  },
  worksWith: {
    lead: "Ezekből olvas",
    items: ["NAV eNyugta", "Árfigyelő (GVH)", "Health Connect", "Apple Health", "Google Naptár"],
  },
  story: {
    title: "Egy kedd, a Warren szemével",
    sub: "Egy átlagos nap négy pillanata. Görgess, és nézd, ahogy kirajzolódik a minta.",
    progressLabel: "A nap pillanatai",
    note: "Mintanap, szintetikus demóadatok.",
    deviceLabel: "A Warren képernyői a nap minden pillanatához: naptár, lépések, blokk és a Warren javaslata. Demóadatok.",
    beats: [
      {
        time: "08:00–18:30",
        title: "Hosszú műszak",
        body: "A naptárad szerint tíz és fél órát dolgoztál. A Warren a nap formáját jegyzi fel, nem a részleteit.",
      },
      {
        time: "18:30",
        title: "Csendes nap, kevés lépés",
        body: "Az egészség-appod 2 140 lépést rögzített, edzés nélkül. Ez háttér, nem ítélet.",
      },
      {
        time: "19:45",
        title: "Rendelés, 6 890 Ft",
        body: "A blokk az eNyugtán keresztül érkezik: pizza, kiszállítás, üdítő. A Warren minden tételt elment.",
      },
      {
        title: "A minta, és a kiút",
        body: "A hosszú, kevés lépéses napok havi kb. 18 400 Ft ételrendelésbe kerülnek. Egy vasárnapi előfőzés ennek a nagy részét megspórolhatja, és a Warren megmutatja, hol a legolcsóbb hozzá a kosár.",
      },
    ],
    shiftCard: { label: "Műszak 08:00‑tól 18:30‑ig", range: "08:00–18:30 · 10 ó 30 p", heading: "Naptár" },
    stepsCard: { heading: "Lépések", label: "Lépések óránként, összesen 2 140", value: "2 140 lépés" },
    receiptCard: { store: "Ételrendelés", date: "dec. 1. · 19:45", totalLabel: "Összesen" },
    nudgeCard: {
      title: "A hosszú, mozgásszegény nap drágább",
      body: "Az ilyen napokon rendelni szoktál. Egy vasárnapi előfőzés ennek a nagy részét megspórolhatja.",
      saving: "−18 400 Ft / hó",
    },
  },
  how: {
    title: "Így működik",
    steps: [
      { title: "Beolvasod a blokkot", body: "Fotózd le, vagy jöjjön magától a NAV eNyugtáról. Minden tétel külön sorba kerül." },
      { title: "Összekötöd az egészség-appot és a naptárat", body: "Lépések, edzések, műszakok. Csak az, amit te engedsz." },
      { title: "A Warren észreveszi a mintát", body: "Hetekre visszamenőleg összeköti, mire költöttél, és milyen napod volt." },
      { title: "Kapsz egy javaslatot és egy olcsóbb opciót", body: "Egy konkrét lépés, valódi magyar boltok áraival." },
    ],
  },
  bento: {
    title: "Egy app, ami az egész napot látja",
    sub: "Minden darab önmagában is hasznos. Együtt megmutatják, hová ment a pénz.",
    note: "Demóadatok, az árak tájékoztató jellegűek.",
    receipts: {
      title: "Blokkok",
      body: "Fotóról vagy eNyugtáról, tételesen.",
      total: "Összesen",
      lines: [
        { name: "Tejföl 20% 450 g", amount: 389 },
        { name: "Kenyér 500 g", amount: 459 },
        { name: "Alma 1 kg", amount: 549 },
      ],
    },
    health: { title: "Egészségadatok", body: "Lépések és edzések a Health Connectből vagy az Apple Health-ből.", label: "Lépések óránként egy mintanapon", value: "2 140 lépés" },
    patterns: {
      title: "Minták, nem kategóriák",
      body: "A hosszú, kevés lépéses napokon többet költesz rendelésre.",
      longDays: "Hosszú, kevés lépéses nap",
      otherDays: "Többi nap",
      label: "Átlagos napi ételrendelés",
    },
    prices: { title: "Árösszehasonlítás", body: "A kosarad az Árfigyelő áraival összevetve.", product: "Tejföl 20% 450 g", best: "Legolcsóbb" },
    deals: {
      title: "Akciók",
      body: "Ajánlatok arra, amit tényleg megveszel.",
      items: [
        { name: "Csirkemell filé 1 kg", store: "Penny", off: "−25%" },
        { name: "Zabpehely 500 g", store: "Aldi", off: "−30%" },
      ],
    },
    calendar: {
      title: "Naptár",
      body: "A műszakok hossza megmagyarázza a fáradt esti rendeléseket.",
      days: ["H", "K", "Sze", "Cs", "P"],
      label: "A heti műszakok hossza: 8; 10,5; 7,5; 10 és 6 óra",
    },
  },
  routes: {
    title: "Megéri a kitérő?",
    sub: "A Warren mérlegeli az időt és a pénzt. Nem küldünk el 500 méterre 200 forintért.",
    note: "Demóadatok, az árak és útvonalak tájékoztató jellegűek.",
    mapLabel: "Térképvázlat három útvonalról otthonról a boltokig: leggyorsabb, optimális, legolcsóbb.",
    home: "Otthon",
    badge: "Legjobb",
    options: [
      { name: "Leggyorsabb", time: "9 perc", distance: "1,2 km · Spar", saving: 0 },
      { name: "Optimális", time: "14 perc", distance: "1,9 km · Lidl", saving: 1640 },
      { name: "Legolcsóbb", time: "26 perc", distance: "3,4 km · Aldi", saving: 1900 },
    ],
    why: "Az optimális út 5 perccel több, és 1 640 Ft‑ot spórol. A legolcsóbb még 12 perc, csak 260 Ft‑tal többért, ezért a Warren nem erőlteti.",
  },
  privacy: {
    title: "Az adataid a telefonodon maradnak.",
    points: [
      { title: "A készülékeden tárolva", body: "A blokkok és az egészségadatok az appban, a telefonodon vannak. Semmit nem adunk el." },
      { title: "Nem kell fiók", body: "Megnyitod az appot, és kezdheted. Nincs mire regisztrálni." },
      { title: "Te döntöd el, mit kötsz be", body: "Egészség, naptár és blokkok külön kapcsolóval. Bármelyiket kikapcsolhatod." },
    ],
    link: "Az adatkezelési tájékoztató",
  },
  testCta: { title: "Nézd meg működés közben, 30 másodperc alatt.", sub: "Regisztráció nélkül, a böngésződben fut.", cta: "Próbáld ki" },
  faq: {
    title: "Kérdések",
    items: [
      {
        q: "Ingyenes a Warren?",
        a: "Az oldalon lévő demó ingyenes, és nem kell hozzá regisztráció. A Warren hackathonra készült, így árazása még nincs.",
      },
      {
        q: "Mely boltokat hasonlítja össze?",
        a: "A mindennapi láncokat, például az Aldit, a Lidlt, a Tescót, a Spart és a Pennyt. Az árak az Árfigyelőből jönnek; a demóban tájékoztató jellegűek.",
      },
      {
        q: "Mely egészség-appokkal működik?",
        a: "Androidon a Health Connecttel, iPhone-on az Apple Health-szel, a lépésekhez és az edzésekhez. Az élő demó Androidon fut.",
      },
      {
        q: "Elhagyják az adataim a telefonomat?",
        a: "Nem. Az app a készülékeden tárolja az adataidat, és te döntöd el, mit kötsz be. Ez a weboldal semmit nem gyűjt: nincs fiók, nincs süti, nincs követés.",
      },
      {
        q: "Van iPhone-os app?",
        a: "Még nincs. Először az androidos változat készül el, az iPhone-os és az asztali változat később jön.",
      },
      {
        q: "Mi az az Árfigyelő?",
        a: "A Gazdasági Versenyhivatal (GVH) hivatalos árfigyelő rendszere. Boltonként közli a mindennapi termékek árait, és a Warren ezekből keresi meg az olcsóbb kosarat.",
      },
      {
        q: "Kész termék ez?",
        a: "Nem. A Warren az AI Hackathon 2026‑ra készült. Az oldalon szereplő számok szintetikus példák, nem valódi felhasználók eredményei.",
      },
    ],
  },
  download: {
    title: "Töltsd le a Warrent",
    sub: "A Warren hackathonra készült. Telepíthető változat még nincs: a buildek és a forráskód a GitHubon vannak.",
    soon: "GitHubon",
    platforms: [
      { name: "Android", detail: "Health Connect, a demó platformja" },
      { name: "iPhone", detail: "Apple Health" },
      { name: "Asztali gép", detail: "macOS, Windows és Linux" },
    ],
    demo: "Addig is próbáld ki a demót",
  },
} satisfies HomeDict;
