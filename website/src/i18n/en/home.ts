// Home page strings. Owned by the web-motion agent.
// All figures are synthetic demo values for one sample day (10.5 h shift, 2 140 steps, 6 890 Ft takeaway).
// Numbers are formatted in code (lib/format) where they are computed; fixed figures are written with a
// thin space (U+202F) between digit groups and a no-break space before "Ft".

export type HomeDict = {
  meta: { title: string; description: string };
  hero: {
    titleLead: string;
    titleMark: string;
    sub: string;
    cta: string;
    download: string;
    reassurance: string;
    chipSteps: string;
    chipSaving: string;
    note: string;
    deviceLabel: string;
  };
  screens: {
    demo: string;
    today: string;
    date: string;
    shift: string;
    shiftValue: string;
    steps: string;
    stepsValue: string;
    spent: string;
    spentValue: string;
    patternTitle: string;
    calendarTitle: string;
    shiftName: string;
    shiftRange: string;
    shiftHours: string;
    freeEvening: string;
    stepsTitle: string;
    stepsGoal: string;
    stepsWorkout: string;
    receiptTitle: string;
    receiptSource: string;
    receiptStore: string;
    receiptLines: { name: string; amount: number }[];
    receiptTotal: string;
    nudgeTitle: string;
    nudgeBody: string;
    nudgeSaving: string;
    nudgeBasket: string;
    nudgeStores: { store: string; price: number }[];
  };
  worksWith: { lead: string; items: string[] };
  story: {
    title: string;
    sub: string;
    progressLabel: string;
    note: string;
    deviceLabel: string;
    beats: {
      /** Clock time of the moment, printed after the body like a serial (never above the heading). */
      time?: string;
      title: string;
      body: string;
    }[];
    shiftCard: { label: string; range: string; heading: string };
    stepsCard: { heading: string; label: string; value: string };
    receiptCard: { store: string; date: string; totalLabel: string };
    nudgeCard: { title: string; body: string; saving: string };
  };
  how: {
    title: string;
    steps: { title: string; body: string }[];
  };
  bento: {
    title: string;
    sub: string;
    note: string;
    receipts: { title: string; body: string; total: string; lines: { name: string; amount: number }[] };
    health: { title: string; body: string; label: string; value: string };
    patterns: { title: string; body: string; longDays: string; otherDays: string; label: string };
    prices: { title: string; body: string; product: string; best: string };
    deals: { title: string; body: string; items: { name: string; store: string; off: string }[] };
    calendar: { title: string; body: string; days: string[]; label: string };
  };
  routes: {
    title: string;
    sub: string;
    note: string;
    mapLabel: string;
    home: string;
    badge: string;
    options: { name: string; time: string; distance: string; saving: number }[];
    why: string;
  };
  privacy: {
    title: string;
    points: { title: string; body: string }[];
    link: string;
  };
  testCta: { title: string; sub: string; cta: string };
  faq: { title: string; items: { q: string; a: string }[] };
  download: {
    title: string;
    sub: string;
    soon: string;
    platforms: { name: string; detail: string }[];
    demo: string;
  };
};

export const homeEn: HomeDict = {
  meta: {
    title: "Warren: every day leaves a pattern",
    description:
      "Warren links your receipts to the day you had (steps, shifts, workouts) and shows where the same basket is cheaper. Try the demo in your browser, no sign-up.",
  },
  hero: {
    titleLead: "Every day leaves a pattern.",
    titleMark: "Warren reads it.",
    sub: "Warren links your receipts to the day you had (steps, shifts, workouts) and shows where the same basket is cheaper.",
    cta: "Try the demo",
    download: "Download",
    reassurance: "No sign-up. Runs in your browser.",
    chipSteps: "2 140 steps",
    chipSaving: "−18 400 Ft / mo",
    note: "Sample day. Synthetic demo data.",
    deviceLabel:
      "Warren’s Today screen for a sample day: a 10.5-hour shift, 2 140 steps and 6 890 Ft spent, with a nudge that could save about 18 400 Ft a month. Demo data.",
  },
  screens: {
    demo: "Demo",
    today: "Today",
    date: "Tue 1 Dec",
    shift: "Shift",
    shiftValue: "10.5 h",
    steps: "Steps",
    stepsValue: "2 140",
    spent: "Spent",
    spentValue: "6 890 Ft",
    patternTitle: "Today’s pattern",
    calendarTitle: "Calendar",
    shiftName: "Shift",
    shiftRange: "08:00–18:30",
    shiftHours: "10 h 30 min",
    freeEvening: "Evening free",
    stepsTitle: "Steps",
    stepsGoal: "of 8 000",
    stepsWorkout: "No workout today",
    receiptTitle: "New receipt",
    receiptSource: "via eNyugta · 19:45",
    receiptStore: "Takeaway order",
    receiptLines: [
      { name: "Pizza, large", amount: 4590 },
      { name: "Delivery", amount: 1500 },
      { name: "Soft drink", amount: 800 },
    ],
    receiptTotal: "Total",
    nudgeTitle: "Warren noticed",
    nudgeBody: "Long, low-step days cost you about 18 400 Ft a month in takeaway.",
    nudgeSaving: "−18 400 Ft / mo",
    nudgeBasket: "Sunday prep basket",
    nudgeStores: [
      { store: "Lidl", price: 7420 },
      { store: "Spar", price: 9180 },
    ],
  },
  worksWith: {
    lead: "Built to read",
    items: ["NAV eNyugta", "Árfigyelő (GVH)", "Health Connect", "Apple Health", "Google Calendar"],
  },
  story: {
    title: "A Tuesday, through Warren",
    sub: "Four moments from one ordinary day. Scroll, and watch the pattern take shape.",
    progressLabel: "Moments of the day",
    note: "Sample day. Synthetic demo data.",
    deviceLabel: "Warren app screens for each moment of the day: calendar, steps, receipt and Warren’s insight. Demo data.",
    beats: [
      {
        time: "08:00–18:30",
        title: "A long shift",
        body: "Your calendar shows ten and a half hours at work. Warren notes the shape of the day, not the details.",
      },
      {
        time: "18:30",
        title: "A quiet day on your feet",
        body: "Your health app logged 2 140 steps and no workout. That’s context, not a judgement.",
      },
      {
        time: "19:45",
        title: "Takeaway, 6 890 Ft",
        body: "The receipt arrives through eNyugta: pizza, delivery and a drink. Warren files every line.",
      },
      {
        title: "The pattern, and a way out",
        body: "Long, low-step days cost you about 18 400 Ft a month in takeaway. Sunday prep could save most of it, and Warren shows where that basket is cheapest.",
      },
    ],
    shiftCard: { label: "Shift from 08:00 to 18:30", range: "08:00–18:30 · 10 h 30 min", heading: "Calendar" },
    stepsCard: { heading: "Steps", label: "Steps by hour, 2 140 in total", value: "2 140 steps" },
    receiptCard: { store: "Takeaway order", date: "1 Dec · 19:45", totalLabel: "Total" },
    nudgeCard: {
      title: "Long, low-step days cost more",
      body: "On days like this you order takeaway. Sunday prep could save most of it.",
      saving: "−18 400 Ft / month",
    },
  },
  how: {
    title: "How it works",
    steps: [
      { title: "Scan a receipt", body: "Snap a photo, or let NAV’s eNyugta send it in. Every line is itemised." },
      { title: "Connect health and calendar", body: "Steps, workouts and shifts. Only what you choose to connect." },
      { title: "Warren spots the pattern", body: "It links what you spent to the day you had, across weeks." },
      { title: "Get a nudge and a cheaper option", body: "One concrete step, priced at real Hungarian shops." },
    ],
  },
  bento: {
    title: "One app reads the whole day",
    sub: "Each piece is useful alone. Together they explain where the money went.",
    note: "Demo data. Prices are illustrative.",
    receipts: {
      title: "Receipts",
      body: "Photo or eNyugta, itemised line by line.",
      total: "Total",
      lines: [
        { name: "Tejföl 20% 450 g", amount: 389 },
        { name: "Kenyér 500 g", amount: 459 },
        { name: "Alma 1 kg", amount: 549 },
      ],
    },
    health: { title: "Health link", body: "Steps and workouts from Health Connect or Apple Health.", label: "Steps by hour on a sample day", value: "2 140 steps" },
    patterns: {
      title: "Patterns, not categories",
      body: "On long, low-step days, takeaway spending runs higher.",
      longDays: "Long, low-step days",
      otherDays: "Other days",
      label: "Average takeaway spend per day",
    },
    prices: { title: "Price compare", body: "Your basket, checked against Árfigyelő prices.", product: "Tejföl 20% 450 g", best: "Cheapest" },
    deals: {
      title: "Deals",
      body: "Offers on things you actually buy.",
      items: [
        { name: "Csirkemell filé 1 kg", store: "Penny", off: "−25%" },
        { name: "Zabpehely 500 g", store: "Aldi", off: "−30%" },
      ],
    },
    calendar: {
      title: "Calendar context",
      body: "Shift lengths explain the tired-evening orders.",
      days: ["Mon", "Tue", "Wed", "Thu", "Fri"],
      label: "Shift lengths this week: 8, 10.5, 7.5, 10 and 6 hours",
    },
  },
  routes: {
    title: "Worth the detour?",
    sub: "Warren weighs time against money. We won’t send you 500 m to save 200 Ft.",
    note: "Demo data. Prices and routes are illustrative.",
    mapLabel: "Map sketch of three routes from home to the shops: fastest, optimal and cheapest.",
    home: "Home",
    badge: "Best",
    options: [
      { name: "Fastest", time: "9 min", distance: "1.2 km · Spar", saving: 0 },
      { name: "Optimal", time: "14 min", distance: "1.9 km · Lidl", saving: 1640 },
      { name: "Cheapest", time: "26 min", distance: "3.4 km · Aldi", saving: 1900 },
    ],
    why: "Optimal saves 1 640 Ft for 5 extra minutes. Cheapest adds another 12 minutes for 260 Ft more, so Warren doesn’t push it.",
  },
  privacy: {
    title: "Your data stays on your phone.",
    points: [
      { title: "Stored on your device", body: "Receipts and health data live in the app, on your phone. Nothing is sold." },
      { title: "No account needed", body: "Open the app and start. There’s nothing to sign up for." },
      { title: "You choose what to connect", body: "Health, calendar and receipts are separate switches. Turn any of them off." },
    ],
    link: "Read the privacy notice",
  },
  testCta: { title: "See it work in 30 seconds.", sub: "No sign-up. Runs in your browser.", cta: "Try the demo" },
  faq: {
    title: "Questions",
    items: [
      {
        q: "Is Warren free?",
        a: "The demo on this site is free and needs no sign-up. Warren is a hackathon build, so there’s no pricing yet.",
      },
      {
        q: "Which stores does it compare?",
        a: "Everyday chains such as Aldi, Lidl, Tesco, Spar and Penny. Prices come from Árfigyelő; in the demo they are illustrative.",
      },
      {
        q: "Which health apps does it use?",
        a: "Health Connect on Android and Apple Health on iPhone, for steps and workouts. Android is the platform for the live demo.",
      },
      {
        q: "Does my data leave my phone?",
        a: "No. The app keeps your data on your device and you choose what to connect. This website collects nothing: no account, no cookies, no tracking.",
      },
      {
        q: "Is there an iPhone app?",
        a: "Not yet. Android comes first; iPhone and desktop builds are planned.",
      },
      {
        q: "What is Árfigyelő?",
        a: "The official Hungarian price monitor run by the competition authority (GVH). It publishes shop prices for everyday products, and Warren uses them to find the cheaper basket.",
      },
      {
        q: "Is this a finished product?",
        a: "No. Warren is a hackathon build made for the AI Hackathon 2026. The numbers on this site are synthetic examples, not results from real users.",
      },
    ],
  },
  download: {
    title: "Get Warren",
    sub: "Warren is a hackathon build. There is no installable version yet: builds and the source code live on GitHub.",
    soon: "On GitHub",
    platforms: [
      { name: "Android", detail: "Health Connect, the demo platform" },
      { name: "iPhone", detail: "Apple Health" },
      { name: "Desktop", detail: "macOS, Windows and Linux" },
    ],
    demo: "Try the demo meanwhile",
  },
};
