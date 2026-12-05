export const about = {
  meta: {
    title: "About",
    description:
      "Warren connects your spending to the day you had and points to where the same basket is cheaper. A hackathon build for the AI Hackathon 2026.",
  },
  title: "About Warren",
  lead: "Warren is a personal finance app that connects what you spend to the day you had.",
  what: {
    heading: "What Warren does",
    body: "Warren reads your Hungarian receipts, from a photo or from NAV’s eNyugta, and your health data, such as steps and workouts. It also looks at your work calendar. From these it spots patterns, like spending more on takeaway after long workdays with few steps, and suggests a cheaper or healthier option.",
    prices:
      "It checks what you bought against Árfigyelő, the official Hungarian price monitor, and tells you when another shop is cheaper. It also tells you when the detour isn’t worth it.",
  },
  why: {
    heading: "Why we built it",
    body: "Most budgeting apps sort your transactions into categories and stop there. But spending has reasons: a long shift, no time to move, a hard week. We wanted an app that shows the reason behind the numbers and turns it into one concrete step, with Hungarian prices and Hungarian shops.",
  },
  data: {
    heading: "Your data",
    body: "The app keeps your data on your phone. You don’t need an account, you choose what to connect, and your data is never sold. This website doesn’t use cookies or trackers either.",
    link: "Read the privacy notice",
  },
  status: {
    heading: "Where it stands",
    body: "Warren is a hackathon build, made for the AI Hackathon 2026. It isn’t on the App Store or Google Play yet, and some features are still in progress. The numbers on this site and in the demo are synthetic examples, not results from real users.",
    demo: "Try the demo",
  },
  team: {
    heading: "The team",
    body: "Four of us build Warren: M, A, L and ZS. Each of us works with our own AI coding agents.",
    code: "The source code is public on GitHub.",
  },
};

export type AboutDictionary = typeof about;
