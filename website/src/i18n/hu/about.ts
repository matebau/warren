import type { AboutDictionary } from "../en/about";

export const about = {
  meta: {
    title: "Rólunk",
    description:
      "A Warren összeköti a költéseidet a napoddal, és megmutatja, hol olcsóbb ugyanaz a kosár. Hackathonra készült projekt (AI Hackathon 2026).",
  },
  title: "A Warrenről",
  lead: "A Warren pénzügyi app, amely összeköti a költéseidet azzal, milyen napod volt.",
  what: {
    heading: "Mit csinál a Warren?",
    body: "A Warren beolvassa a magyar blokkjaidat (fotóról vagy a NAV eNyugtából), az egészségadataidat, például a lépésszámot és az edzéseidet, valamint a munkahelyi naptáradat. Ezekből mintázatokat keres – például hogy a hosszú, kevés mozgással töltött munkanapokon többet költesz-e ételrendelésre –, és olcsóbb vagy egészségesebb megoldást javasol.",
    prices:
      "A vásárolt termékeket összeveti az Árfigyelő hivatalos áraival, és szól, ha egy másik boltban olcsóbb. Azt is megmondja, ha nem éri meg a kerülőt.",
  },
  why: {
    heading: "Miért csináltuk?",
    body: "A legtöbb költségkövető app kategóriákba sorolja a tételeidet, és ennyi. Pedig a költésnek oka van: egy hosszú műszak, egy mozgás nélküli nap, egy nehéz hét. Olyan appot akartunk, amely megmutatja a számok mögötti okot, és egy konkrét lépést javasol – magyar árakkal, magyar boltokkal.",
  },
  data: {
    heading: "Az adataid",
    body: "Az app a telefonodon tárolja az adataidat. Nem kell fiókot létrehoznod, te döntöd el, mit kapcsolsz össze, és az adataidat soha nem adjuk el. Ez a weboldal sem használ sütiket vagy követőkódokat.",
    link: "Az adatkezelési tájékoztató",
  },
  status: {
    heading: "Hol tart a projekt?",
    body: "A Warren hackathonprojekt, az AI Hackathon 2026‑ra készül. Még nincs fent az App Store-ban és a Google Playen, és néhány funkción még dolgozunk. Az oldalon és a demóban látható számok kitalált példák, nem valódi felhasználók eredményei.",
    demo: "Próbáld ki a demót",
  },
  team: {
    heading: "A csapat",
    body: "Négyen fejlesztjük a Warrent: M, A, L és ZS. Mindenki a saját AI-ágenseivel dolgozik.",
    code: "A forráskód nyilvános a GitHubon.",
  },
} satisfies AboutDictionary;
