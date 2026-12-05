import Link from "next/link";
import { POSTAL_ADDRESS } from "@/lib/site";
import { ContactEmail, ExternalLink, GMAIL, NAIH, VERCEL } from "./parts";

// Privacy notice (EN). Structure follows PLAN.md §8.1 and GDPR Art. 13.
// Every factual claim here must match what the site actually does.
export function PrivacyEn() {
  return (
    <>
      <h1>Privacy notice</h1>
      <p>
        This notice explains what personal data the Warren website handles, why, and what rights
        you have. It is written to meet Article 13 of the General Data Protection Regulation (EU)
        2016/679 (GDPR) and the Hungarian Act CXII of 2011 on informational self-determination
        and freedom of information (Infotv.).
      </p>

      <section aria-labelledby="privacy-short">
        <h2 id="privacy-short">The short version</h2>
        <ul>
          <li>No cookies, no local storage, no analytics, no ads and no trackers.</li>
          <li>No accounts and no forms. You can contact us by email only.</li>
          <li>The test demo runs entirely in your browser. Nothing you pick is sent to us.</li>
          <li>
            Our host, Vercel, keeps short-lived technical logs of each request, including your IP
            address.
          </li>
          <li>If you email us, we keep your message only to reply to it.</li>
        </ul>
      </section>

      <section aria-labelledby="privacy-controller">
        <h2 id="privacy-controller">1. Who is responsible for your data</h2>
        <p>The data controller for this website is:</p>
        <dl>
          <dt>Controller</dt>
          <dd>
            The Warren team (AI Hackathon 2026)
          </dd>
          <dt>Postal address</dt>
          <dd>
            {POSTAL_ADDRESS.en}
          </dd>
          <dt>Email</dt>
          <dd>
            <ContactEmail />
          </dd>
        </dl>
        <p>
          We have not appointed a data protection officer, because the conditions in Article 37
          GDPR that would require one do not apply to us.
        </p>
      </section>

      <section aria-labelledby="privacy-scope">
        <h2 id="privacy-scope">2. What this notice covers</h2>
        <p>
          This notice covers this website, including its interactive test demo. It does not cover
          the Warren app itself.
        </p>
        <p>
          A short note on the app, which is still a hackathon build and not yet available in app
          stores: it is designed to process your data on your device. Health data such as steps
          and workouts is a special category of personal data (Article 9(1) GDPR), and the app
          will only use it with your explicit consent (Article 9(2)(a) GDPR). The app will have its
          own privacy notice before it is released.
        </p>
      </section>

      <section aria-labelledby="privacy-processing">
        <h2 id="privacy-processing">3. What we process on this website, and why</h2>

        <h3>3.1 Hosting and server logs</h3>
        <p>
          The website is hosted by {VERCEL.name}, {VERCEL.address.join(", ")}. Like any web
          server, Vercel automatically records technical data when your browser requests a page.
        </p>
        <dl>
          <dt>Data</dt>
          <dd>
            Your IP address, the date and time of the request, the page or file requested, the
            response status, your browser and operating system (user agent), and an approximate
            location (country or city) that Vercel derives from the IP address.
          </dd>
          <dt>Purpose</dt>
          <dd>To deliver the website to you, keep it secure and find errors.</dd>
          <dt>Legal basis</dt>
          <dd>
            Our legitimate interest in running a secure, working website (Article 6(1)(f) GDPR).
            You can object to this; see section 4.
          </dd>
          <dt>Who processes it</dt>
          <dd>
            Vercel, as our processor under its{" "}
            <ExternalLink href={VERCEL.dpa}>Data Processing Addendum</ExternalLink>. Vercel also
            processes some usage data as an independent controller for its own purposes, as
            described in{" "}
            <ExternalLink href={VERCEL.privacyNotice}>Vercel’s privacy notice</ExternalLink>.
          </dd>
          <dt>How long</dt>
          <dd>
            On our current Vercel plan (Hobby), the request logs we can see are kept for one hour.
            We do not copy, export or analyse them. Vercel may keep some log data longer for its
            own security and operational purposes, as its privacy notice describes.
          </dd>
          <dt>Transfer outside the EU</dt>
          <dd>
            Vercel is based in the United States and serves the website through a global network.
            Transfers to Vercel rely on its participation in the EU–US Data Privacy Framework,
            which the European Commission found adequate on 10 July 2023 (Article 45 GDPR), and on
            the European Commission’s standard contractual clauses (Decision (EU) 2021/914) in
            Vercel’s Data Processing Addendum (Article 46(2)(c) GDPR).
          </dd>
        </dl>

        <h3>3.2 Choosing your language</h3>
        <p>
          When you open the site’s main address, we read the language preference your browser
          sends (the Accept-Language header) only to send you to the English or Hungarian version.
          We do not store this preference. The request itself appears in the hosting logs above.
        </p>

        <h3>3.3 Emails you send us</h3>
        <dl>
          <dt>Data</dt>
          <dd>
            Your email address, your name if you include it, and anything you write or attach.
          </dd>
          <dt>Purpose</dt>
          <dd>To read and answer your message.</dd>
          <dt>Legal basis</dt>
          <dd>
            Our legitimate interest in answering messages you choose to send us (Article 6(1)(f)
            GDPR).
          </dd>
          <dt>Where it is stored</dt>
          <dd>
            In our team mailbox at {GMAIL.name}, provided in the EEA by {GMAIL.provider},{" "}
            {GMAIL.address.join(", ")}. Google may also process data in the United States; Google
            LLC has certified under the{" "}
            <ExternalLink href={GMAIL.frameworks}>EU–US Data Privacy Framework</ExternalLink>. See{" "}
            <ExternalLink href={GMAIL.privacyPolicy}>Google’s privacy policy</ExternalLink>.
          </dd>
          <dt>How long</dt>
          <dd>
            We delete your messages within 12 months of the last message in the conversation, or
            when the hackathon project ends, whichever comes first.
          </dd>
        </dl>

        <h3>3.4 The test demo</h3>
        <p>
          The demo runs entirely in your browser and uses synthetic example data. Nothing you
          choose is sent to us or to anyone else, and nothing is stored on your device. The demo
          may show your choices in the address bar after a “#” sign so that you can share a view;
          browsers do not send that part of the address to any server.
        </p>

        <h3>3.5 Cookies and similar technologies</h3>
        <p>
          This website does not set cookies and does not store or read anything on your device
          (no local storage, no fingerprinting). It has no analytics, advertising, social media
          plugins or other trackers. That is why there is no cookie banner: consent is only needed
          for storing or reading information on your device (Article 5(3) of Directive
          2002/58/EC and section 155(4) of the Hungarian Act C of 2003 on electronic
          communications, Eht.). If we ever add analytics, we will update this notice first.
        </p>

        <h3>3.6 Fonts and other third parties</h3>
        <p>
          Fonts and images are served from this website’s own domain, so loading a page does not
          contact Google Fonts or any other third-party service. The site embeds no content from
          other websites. If you follow a link to another site, such as GitHub, that site’s own
          privacy notice applies.
        </p>

        <h3>3.7 What we don’t do</h3>
        <p>
          We do not sell your data or share it beyond what this notice describes. We do not build
          profiles or make automated decisions about you (Article 22 GDPR).
        </p>
      </section>

      <section aria-labelledby="privacy-rights">
        <h2 id="privacy-rights">4. Your rights</h2>
        <p>Under the GDPR you have the right to:</p>
        <ul>
          <li>access the personal data we hold about you (Article 15);</li>
          <li>have inaccurate data corrected (Article 16);</li>
          <li>have your data erased (Article 17);</li>
          <li>have the processing restricted (Article 18);</li>
          <li>
            receive your data in a portable format (Article 20). This right applies to data
            processed on the basis of consent or a contract, so it does not cover the processing
            described here, which is based on legitimate interest.
          </li>
        </ul>

        <h3>Your right to object</h3>
        <p>
          <strong>
            Because we rely on our legitimate interest, you can object at any time, on grounds
            relating to your particular situation, to the processing described in section 3
            (Article 21 GDPR).
          </strong>{" "}
          We will then stop, unless we can show compelling legitimate grounds that override your
          interests, or we need the data to establish, exercise or defend legal claims.
        </p>

        <h3>How to use your rights</h3>
        <p>
          Email us at <ContactEmail />. We will answer without undue delay and within one month.
          If a request is complex, we may extend this by two further months and will tell you why
          within the first month (Article 12(3) GDPR). It is free of charge. We may ask for
          information to confirm your identity. We cannot usually link an IP address in the
          hosting logs to a person, so if your request concerns log data, please tell us the IP
          address and the approximate time of your visit (Article 11 GDPR).
        </p>
      </section>

      <section aria-labelledby="privacy-remedies">
        <h2 id="privacy-remedies">5. Complaints and remedies</h2>
        <p>
          We would like the chance to fix a problem first, so please contact us. But you do not
          have to: you can go directly to the data protection authority or to court.
        </p>

        <h3>Complaint to the Hungarian data protection authority</h3>
        <p>
          You can lodge a complaint with the {NAIH.nameEn} ({NAIH.nameHu}, NAIH) (Article 77
          GDPR; section 52 Infotv.):
        </p>
        <address>
          {NAIH.nameHu}
          <br />
          Address: {NAIH.address}
          <br />
          Postal address: {NAIH.postal}
          <br />
          Phone: <a href={NAIH.phoneHref}>{NAIH.phone}</a>
          <br />
          Email: <a href={`mailto:${NAIH.email}`}>{NAIH.email}</a>
          <br />
          Website: <ExternalLink href={NAIH.web}>naih.hu</ExternalLink>
        </address>
        <p>
          NAIH does not accept formal complaints by email. Its{" "}
          <ExternalLink href={NAIH.contactPage}>contact page</ExternalLink> explains how to submit
          one online or in person. You may also complain to the supervisory authority of the EU
          country where you live or work, or where the alleged infringement took place.
        </p>

        <h3>Going to court</h3>
        <p>
          You can take legal action against us if you believe your data protection rights have
          been infringed (Article 79 GDPR; section 23 Infotv.). In Hungary these cases are heard
          by the regional courts (törvényszék), and you can choose to bring the case before the
          court for the place where you live or are staying. You also have the right to a judicial
          remedy against a legally binding decision of a supervisory authority (Article 78 GDPR).
        </p>
      </section>

      <section aria-labelledby="privacy-changes">
        <h2 id="privacy-changes">6. Changes to this notice</h2>
        <p>
          We will update this notice when the website changes in a way that affects your data,
          for example if we add analytics. The version and effective date are shown below. The
          Hungarian version is{" "}
          <Link href="/hu/privacy" hrefLang="hu" lang="hu">
            Adatkezelési tájékoztató
          </Link>
          .
        </p>
      </section>
    </>
  );
}
