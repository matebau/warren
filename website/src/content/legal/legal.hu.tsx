import Link from "next/link";
import { POSTAL_ADDRESS } from "@/lib/site";
import { ContactEmail, ExternalLink, VERCEL } from "./parts";

// Impresszum (HU). Szerkezete: PLAN.md §8.2. Az Apple-mondat szó szerint a PLAN.md §5.1-ből.
export function LegalHu() {
  return (
    <>
      <h1>Impresszum</h1>
      <p>Ki üzemelteti ezt a weboldalt, és ki biztosítja a tárhelyét.</p>

      <section aria-labelledby="legal-operator">
        <h2 id="legal-operator">Üzemeltető</h2>
        <dl>
          <dt>Üzemeltető</dt>
          <dd>
            A Warren csapat (AI Hackathon 2026)
          </dd>
          <dt>Cím</dt>
          <dd>
            {POSTAL_ADDRESS.hu}
          </dd>
          <dt>E-mail</dt>
          <dd>
            <ContactEmail />
          </dd>
        </dl>
        <p>
          A weboldal és a Warren app nem kereskedelmi célú projekt, amely az AI Hackathon 2026-ra
          készült. Az oldalon semmit nem árulunk, és hirdetés sincs rajta.
        </p>
      </section>

      <section aria-labelledby="legal-hosting">
        <h2 id="legal-hosting">Tárhelyszolgáltató</h2>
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
        <h2 id="legal-content">Tartalom és demóadatok</h2>
        <p>
          A Warren hackathonprojekt, az alkalmazásboltokban még nem érhető el. A weboldalon és a
          tesztdemóban látható összes szám – az árak, a megtakarítások és az egészségadatok is –
          kitalált példa, nem valódi felhasználók eredménye. Az oldalon semmi sem minősül
          pénzügyi, egészségügyi vagy jogi tanácsadásnak.
        </p>
        <p>
          Azt, hogy a weboldal hogyan kezeli a személyes adatokat, az{" "}
          <Link href="/hu/privacy">adatkezelési tájékoztató</Link> írja le.
        </p>
      </section>

      <section aria-labelledby="legal-trademarks">
        <h2 id="legal-trademarks">Védjegyek és adatforrások</h2>
        <p>
          Az iPhone az Apple Inc. Egyesült Államokban és más országokban lajstromozott védjegye.
        </p>
        <p lang="en">
          iPhone is a trademark of Apple Inc., registered in the U.S. and other countries.
        </p>
        <p>
          Az Árfigyelő a Gazdasági Versenyhivatal (GVH) árfigyelő szolgáltatása, az eNyugta pedig
          a Nemzeti Adó- és Vámhivatal (NAV) elektronikus nyugtarendszere. Ezeket kizárólag
          a Warren adatforrásaiként említjük.
        </p>
        <p>
          Az oldalon említett egyéb termék- és cégnevek a jogosultjaik tulajdonát képezik, és
          csak a kompatibilitás vagy az adatforrás megjelölésére szolgálnak. Említésük nem jelenti,
          hogy a jogosultjuk támogatná a Warrent, szponzorálná, vagy kapcsolatban állna vele.
        </p>
      </section>

      <section aria-labelledby="legal-copyright">
        <h2 id="legal-copyright">Szerzői jog</h2>
        <p>
          © 2026 Warren csapat. A forráskód nyilvános a GitHubon; a linket a{" "}
          <Link href="/hu/contact">Kapcsolat</Link> oldalon találja.
        </p>
      </section>
    </>
  );
}
