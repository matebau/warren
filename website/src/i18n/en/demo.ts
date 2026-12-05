// Strings for the /test demo. Owned by the web-demo agent. {placeholders} are filled by fill() in ../demo.ts.
type ById<K extends string, V> = Record<K, V>;

export type DemoDict = {
  meta: { title: string; description: string };
  title: string;
  lead: string;
  label: string;
  engraved: { caption: string; aria: string };
  days: {
    legend: string;
    items: ById<"long" | "gym" | "weekend", { name: string; blurb: string }>;
    shift: string;
    dayOff: string;
    steps: string;
    workout: string;
    noWorkout: string;
    stepsAria: string;
    shiftAria: string;
    dateLabel: string;
  };
  receipts: {
    legend: string;
    items: ById<"lidl" | "tesco" | "takeaway", { name: string; store: string }>;
    count: string;
    scan: { name: string; note: string };
    total: string;
  };
  result: {
    heading: string;
    empty: string;
    reset: string;
    patternMore: string;
    patternLess: string;
    patternMeta: string;
    nudge: {
      titles: ById<"swap" | "store" | "best", string>;
      swap: ById<"long" | "gym" | "weekend", string>;
      store: string;
      best: string;
      dayNote: ById<"long" | "gym" | "weekend", string>;
      saving: string;
    };
    prices: {
      heading: ById<"grocery" | "takeaway", string>;
      cheapest: string;
      paid: ById<"grocery" | "takeaway", string>;
      details: string;
      product: string;
      tableCaption: string;
    };
    routes: {
      heading: string;
      fastest: string;
      optimal: string;
      cheapest: string;
      badge: string;
      minutes: string;
      verdict: ById<"single" | "worth" | "notWorth" | "middle", string>;
      assumption: string;
    };
  };
};

export const demoEn: DemoDict = {
  meta: {
    title: "Try the demo",
    description: "Pick a kind of day and a receipt, and see how Warren links the day to the spending, the price at five stores and the route. Synthetic demo data, nothing leaves your browser.",
  },
  title: "Try Warren on a day",
  lead: "Pick a kind of day and a receipt. The pattern, the nudge, the prices and the routes all change with it. Nothing is sent anywhere.",
  label: "Demo data. Prices are illustrative.",
  engraved: {
    caption: "Engraved from this day",
    aria: "Guilloché rosette drawn from the chosen day: shift length, steps, workout and spending.",
  },
  days: {
    legend: "Pick a kind of day",
    items: {
      long: { name: "Long shift, few steps", blurb: "Tired by the evening" },
      gym: { name: "Gym day", blurb: "Active, shorter shift" },
      weekend: { name: "Weekend", blurb: "No shift, time to spare" },
    },
    shift: "{h} h shift",
    dayOff: "Day off",
    steps: "{n} steps",
    workout: "{m} min workout",
    noWorkout: "No workout",
    stepsAria: "Steps through the day, {n} in total",
    shiftAria: "Shift from {from} to {to}",
    dateLabel: "{date}",
  },
  receipts: {
    legend: "Pick a receipt",
    items: {
      lidl: { name: "Lidl grocery shop", store: "Lidl" },
      tesco: { name: "Tesco grocery shop", store: "Tesco" },
      takeaway: { name: "Takeaway order", store: "Takeaway" },
    },
    count: "{n} items",
    scan: { name: "Scan your own", note: "Available in the app" },
    total: "Total",
  },
  result: {
    heading: "What Warren sees",
    empty: "Pick a receipt to see what Warren makes of it.",
    reset: "Try another day",
    patternMore: "On days like this you spend {x}× more on takeaway.",
    patternLess: "On days like this you spend {pct}% less on takeaway.",
    patternMeta: "Synthetic pattern for this kind of day",
    nudge: {
      titles: { swap: "A home dinner is closer than it looks", store: "Same basket, lower price", best: "You already shop smart" },
      swap: {
        long: "After a long shift the takeaway is the easy call, and that is fine. The same evening at home costs {home} instead of {order}. Try it on {n} evenings a month.",
        gym: "After training you want something filling, and that is fine. The same evening at home costs {home} instead of {order}. Try it once a month, no pressure.",
        weekend: "A weekend leaves time to cook. The same evening at home costs {home} instead of {order}. Try it on {n} weekend evenings a month.",
      },
      store: "This basket costs {cheap} at {store} instead of {paid} at {from}. Warren checks the route below before it suggests a switch.",
      best: "{store} is already the cheapest for this basket. Warren only nudges when it finds a real saving.",
      dayNote: {
        long: "After a long shift every extra minute counts for more.",
        gym: "On an active day a longer walk to the store costs less.",
        weekend: "A weekend leaves room for the farther store.",
      },
      saving: "{amount} / month",
    },
    prices: {
      heading: { grocery: "The same basket at five stores", takeaway: "The same evening cooked at home, at five stores" },
      cheapest: "Cheapest",
      paid: { grocery: "You paid {amount} at {store}", takeaway: "The order cost {amount}" },
      details: "Item by item",
      product: "Product",
      tableCaption: "Price of each product at five stores, in forints. The lowest price in each row is highlighted.",
    },
    routes: {
      heading: "Fastest, optimal, cheapest",
      fastest: "Fastest",
      optimal: "Optimal",
      cheapest: "Cheapest",
      badge: "Best for today",
      minutes: "{n} min",
      verdict: {
        single: "{store} is both the closest and the cheapest, so there is nothing to trade off.",
        worth: "{cheap} is {min} min further than {fast} but saves {saving} on the basket. That beats the {breakEven} the extra time is worth on a day like this, so the detour is worth it.",
        notWorth: "Not worth the detour. {cheap} saves {saving}, but the extra {min} min is worth {breakEven} on a day like this. {optimal} wins.",
        middle: "{optimal} is the best trade: neither the closest nor the cheapest, but the lowest cost once your time counts.",
      },
      assumption: "Times are round trips. Demo assumption: on this kind of day your time is worth {value} a minute.",
    },
  },
};
