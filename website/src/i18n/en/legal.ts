// Page metadata and shared labels for the privacy notice and the legal notice.
// The long-form texts live in src/content/legal/*.tsx.
export const legal = {
  privacy: {
    title: "Privacy notice",
    description:
      "How the Warren website handles personal data: no cookies, no forms, no analytics. Hosting logs by Vercel, and emails you choose to send us.",
  },
  notice: {
    title: "Legal notice",
    description:
      "Who runs the Warren website, who hosts it, and the trademarks it mentions. A non-commercial project for the AI Hackathon 2026.",
  },
  footer: {
    version: "Version",
    effective: "Effective from",
  },
};

export type LegalDictionary = typeof legal;
