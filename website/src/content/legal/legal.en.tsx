import Link from "next/link";
import { POSTAL_ADDRESS } from "@/lib/site";
import { ContactEmail, ExternalLink, VERCEL } from "./parts";

// Legal notice / impresszum (EN). Structure: PLAN.md §8.2. Apple line verbatim from PLAN.md §5.1.
export function LegalEn() {
  return (
    <>
      <h1>Legal notice</h1>
      <p>Who runs this website and who hosts it (in Hungarian: impresszum).</p>

      <section aria-labelledby="legal-operator">
        <h2 id="legal-operator">Operator</h2>
        <dl>
          <dt>Operated by</dt>
          <dd>
            The Warren team (AI Hackathon 2026)
          </dd>
          <dt>Address</dt>
          <dd>
            {POSTAL_ADDRESS.en}
          </dd>
          <dt>Email</dt>
          <dd>
            <ContactEmail />
          </dd>
        </dl>
        <p>
          The website and the Warren app are a non-commercial project made for the AI Hackathon
          2026. Nothing is sold on this website and it carries no advertising.
        </p>
      </section>

      <section aria-labelledby="legal-hosting">
        <h2 id="legal-hosting">Hosting provider</h2>
        <address>
          {VERCEL.name}
          {VERCEL.address.map((line) => (
            <span key={line}>
              <br />
              {line}
            </span>
          ))}
          <br />
          <ExternalLink href={VERCEL.web}>vercel.com</ExternalLink>
        </address>
      </section>

      <section aria-labelledby="legal-content">
        <h2 id="legal-content">Content and demo data</h2>
        <p>
          Warren is a hackathon build and is not yet available in app stores. All figures shown on
          this website and in the test demo, including prices, savings and health data, are
          synthetic examples. They are not results from real users. Nothing on this website is
          financial, health or legal advice.
        </p>
        <p>
          How the website handles personal data is described in the{" "}
          <Link href="/en/privacy">privacy notice</Link>.
        </p>
      </section>

      <section aria-labelledby="legal-trademarks">
        <h2 id="legal-trademarks">Trademarks and data sources</h2>
        <p>iPhone is a trademark of Apple Inc., registered in the U.S. and other countries.</p>
        <p>
          Árfigyelő is the price-monitoring service of the Hungarian Competition Authority
          (Gazdasági Versenyhivatal, GVH). eNyugta is the electronic receipt system of the
          Hungarian National Tax and Customs Administration (Nemzeti Adó- és Vámhivatal, NAV). We
          name them only as data sources Warren is designed to use.
        </p>
        <p>
          Other product and company names mentioned on this website belong to their respective
          owners and are used only to describe compatibility or data sources. Naming them does not
          mean that their owners endorse, sponsor or are affiliated with Warren.
        </p>
      </section>

      <section aria-labelledby="legal-copyright">
        <h2 id="legal-copyright">Copyright</h2>
        <p>
          © 2026 Warren team. The source code is public on GitHub; see the{" "}
          <Link href="/en/contact">Contact</Link> page.
        </p>
      </section>
    </>
  );
}
