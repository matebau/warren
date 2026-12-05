import type { ContactDictionary } from "../en/contact";

export const contact = {
  meta: {
    title: "Kapcsolat",
    description: "Írj e-mailt a Warren csapatának, vagy nézd meg a forráskódot a GitHubon.",
  },
  title: "Kapcsolat",
  lead: "Kérdésed van, visszajeleznél, vagy valami nem működik a demóban? Írj nekünk!",
  email: {
    heading: "E-mail",
    note: "Kis csapat vagyunk, és hackathonra építjük a Warrent, ezért a válasz pár napig is eltarthat.",
  },
  code: {
    heading: "Forráskód",
    body: "A Warren kódja nyilvános a GitHubon:",
  },
  privacy: {
    heading: "Miért nincs kapcsolatfelvételi űrlap?",
    body: "A tárhelyszolgáltató technikai naplóin kívül ez az oldal semmilyen adatot nem gyűjt, hacsak nem írsz nekünk. Ha írsz, megkapjuk az e-mail-címedet és az üzenetedet. Ezeket csak a válaszhoz használjuk, és 12 hónapon belül töröljük.",
    link: "Az adatkezelési tájékoztató",
  },
} satisfies ContactDictionary;
