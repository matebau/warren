// Source dictionary. The HU dictionary must satisfy this type, so a missing key fails the build.
// Each namespace lives in its own file under src/i18n/en/ (and src/i18n/hu/).
import { about, type AboutDictionary } from "./en/about";
import { contact, type ContactDictionary } from "./en/contact";
import { legal, type LegalDictionary } from "./en/legal";

export type Dictionary = {
  scaffold: {
    routes: {
      home: string;
      test: string;
      about: string;
      contact: string;
      privacy: string;
      legal: string;
    };
    notFound: {
      title: string;
      body: string;
    };
  };
  legal: LegalDictionary;
  about: AboutDictionary;
  contact: ContactDictionary;
};

export const en: Dictionary = {
  scaffold: {
    routes: {
      home: "Home",
      test: "Test",
      about: "About",
      contact: "Contact",
      privacy: "Privacy",
      legal: "Legal notice",
    },
    notFound: {
      title: "Page not found",
      body: "This page does not exist.",
    },
  },
  legal,
  about,
  contact,
};
