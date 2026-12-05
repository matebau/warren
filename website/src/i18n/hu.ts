import type { Dictionary } from "./en";
import { about } from "./hu/about";
import { contact } from "./hu/contact";
import { legal } from "./hu/legal";

export const hu = {
  scaffold: {
    routes: {
      home: "Főoldal",
      test: "Teszt",
      about: "Rólunk",
      contact: "Kapcsolat",
      privacy: "Adatkezelés",
      legal: "Impresszum",
    },
    notFound: {
      title: "Az oldal nem található",
      body: "Ez az oldal nem létezik.",
    },
  },
  legal,
  about,
  contact,
} satisfies Dictionary;
