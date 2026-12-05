// Shell strings (nav, footer, skip link, microtext). Owned by the web-shell agent.
export type ShellDict = {
  skip: string;
  nav: {
    label: string;
    home: string;
    about: string;
    test: string;
    download: string;
    contact: string;
    cta: string;
    menuOpen: string;
    menuClose: string;
  };
  locale: { label: string; en: string; hu: string };
  microtext: string;
  notFound: { title: string; body: string; home: string; demo: string };
  noscript: { demo: string };
  footer: {
    tagline: string;
    product: string;
    company: string;
    legal: string;
    test: string;
    download: string;
    about: string;
    contact: string;
    github: string;
    privacy: string;
    legalNotice: string;
    madeFor: string;
    copyright: string;
    apple: string;
  };
};

export const shellEn: ShellDict = {
  skip: "Skip to content",
  nav: {
    label: "Main",
    home: "Warren, home",
    about: "About",
    test: "Test",
    download: "Download",
    contact: "Contact",
    cta: "Try the demo",
    menuOpen: "Open menu",
    menuClose: "Close menu",
  },
  locale: { label: "Language", en: "English", hu: "Hungarian" },
  notFound: {
    title: "Page not found",
    body: "This address does not lead anywhere. It may have moved, or the link may have a typo.",
    home: "Back to the home page",
    demo: "Try the demo",
  },
  noscript: { demo: "The demo needs JavaScript to run. Turn it on for this page and reload, or read how Warren works on the home page." },
  microtext: "WARREN · 10.5 H SHIFT · 2 140 STEPS · 6 890 FT ·",
  footer: {
    tagline: "Reads the day behind the receipt.",
    product: "Product",
    company: "Company",
    legal: "Legal",
    test: "Try the demo",
    download: "Download",
    about: "About",
    contact: "Contact",
    github: "GitHub",
    privacy: "Privacy",
    legalNotice: "Legal notice",
    madeFor: "Made for the AI Hackathon 2026",
    copyright: "© 2026 Warren team",
    apple: "iPhone is a trademark of Apple Inc., registered in the U.S. and other countries.",
  },
};
