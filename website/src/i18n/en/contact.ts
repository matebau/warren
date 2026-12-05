export const contact = {
  meta: {
    title: "Contact",
    description: "Email the Warren team, or find the source code on GitHub.",
  },
  title: "Contact",
  lead: "Questions, feedback, or something broken in the demo? Email us.",
  email: {
    heading: "Email",
    note: "We’re a small team building Warren for a hackathon, so a reply may take a few days.",
  },
  code: {
    heading: "Source code",
    body: "Warren’s code is public on GitHub:",
  },
  privacy: {
    heading: "Why there’s no contact form",
    body: "Apart from the technical logs our host keeps, this site collects nothing unless you write to us. If you do, we get your email address and whatever you write, use it only to reply, and delete it within 12 months.",
    link: "Read the privacy notice",
  },
};

export type ContactDictionary = typeof contact;
