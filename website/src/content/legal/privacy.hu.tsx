import Link from "next/link";
import { POSTAL_ADDRESS } from "@/lib/site";
import { ContactEmail, ExternalLink, GMAIL, NAIH, VERCEL } from "./parts";

// Adatkezelési tájékoztató (HU). Szerkezete: PLAN.md §8.1 és a GDPR 13. cikke.
// Minden ténybeli állításnak egyeznie kell azzal, amit az oldal valóban csinál.
export function PrivacyHu() {
  return (
    <>
      <h1>Adatkezelési tájékoztató</h1>
      <p>
        Ez a tájékoztató elmondja, milyen személyes adatokat kezel a Warren weboldala, milyen
        célból, és milyen jogai vannak. Az általános adatvédelmi rendelet (az Európai Parlament
        és a Tanács (EU) 2016/679 rendelete, GDPR) 13. cikke, valamint az információs
        önrendelkezési jogról és az információszabadságról szóló 2011. évi CXII. törvény
        (Infotv.) alapján készült.
      </p>

      <section aria-labelledby="privacy-short">
        <h2 id="privacy-short">Röviden</h2>
        <ul>
          <li>Nincs süti, helyi tárolás, analitika, hirdetés vagy követőkód.</li>
          <li>Nincs fiók és nincs űrlap. Kapcsolatba csak e-mailben léphet velünk.</li>
          <li>A tesztdemó teljes egészében az Ön böngészőjében fut, a választásait nem kapjuk meg.</li>
          <li>
            A tárhelyszolgáltatónk, a Vercel minden kérésről rövid ideig megőrzött technikai
            naplót készít, amely az Ön IP-címét is tartalmazza.
          </li>
          <li>Ha e-mailt ír nekünk, azt csak a válaszadáshoz őrizzük meg.</li>
        </ul>
      </section>

      <section aria-labelledby="privacy-controller">
        <h2 id="privacy-controller">1. Ki felel az Ön adataiért?</h2>
        <p>A weboldallal kapcsolatos adatkezelés adatkezelője:</p>
        <dl>
          <dt>Adatkezelő</dt>
          <dd>
            A Warren csapat (AI Hackathon 2026)
          </dd>
          <dt>Postacím</dt>
          <dd>
            {POSTAL_ADDRESS.hu}
          </dd>
          <dt>E-mail</dt>
          <dd>
            <ContactEmail />
          </dd>
        </dl>
        <p>
          Adatvédelmi tisztviselőt nem jelöltünk ki, mert a GDPR 37. cikkében meghatározott
          feltételek, amelyek ezt kötelezővé tennék, ránk nem vonatkoznak.
        </p>
      </section>

      <section aria-labelledby="privacy-scope">
        <h2 id="privacy-scope">2. Mire vonatkozik ez a tájékoztató?</h2>
        <p>
          Ez a tájékoztató a weboldalra vonatkozik, beleértve az interaktív tesztdemót is. A
          Warren appra nem vonatkozik.
        </p>
        <p>
          Röviden az appról, amely még hackathonprojekt, és az alkalmazásboltokban egyelőre nem
          érhető el: úgy terveztük, hogy az Ön adatait a készülékén kezelje. Az egészségügyi
          adatok, például a lépésszám és az edzések, a személyes adatok különleges kategóriájába
          tartoznak (GDPR 9. cikk (1) bekezdés), ezért az app csak az Ön kifejezett hozzájárulásával
          használja őket (GDPR 9. cikk (2) bekezdés a) pont). Az app a megjelenése előtt saját
          adatkezelési tájékoztatót kap.
        </p>
      </section>

      <section aria-labelledby="privacy-processing">
        <h2 id="privacy-processing">3. Milyen adatokat kezelünk a weboldalon, és miért?</h2>

        <h3>3.1 Tárhely és szervernaplók</h3>
        <p>
          A weboldal tárhelyszolgáltatója a {VERCEL.name} ({VERCEL.address.join(", ")}). Mint
          minden webszerver, a Vercel is automatikusan rögzít bizonyos technikai adatokat, amikor
          az Ön böngészője lekér egy oldalt.
        </p>
        <dl>
          <dt>Kezelt adatok</dt>
          <dd>
            Az Ön IP-címe, a kérés dátuma és időpontja, a lekért oldal vagy fájl, a válasz
            állapotkódja, a böngészője és az operációs rendszere (user agent), valamint egy
            hozzávetőleges hely (ország vagy város), amelyet a Vercel az IP-címből állapít meg.
          </dd>
          <dt>Cél</dt>
          <dd>A weboldal kiszolgálása, biztonságos működtetése és a hibák felderítése.</dd>
          <dt>Jogalap</dt>
          <dd>
            Jogos érdekünk a biztonságos, működő weboldal üzemeltetéséhez (GDPR 6. cikk (1)
            bekezdés f) pont). Ez ellen tiltakozhat, lásd a 4. pontot.
          </dd>
          <dt>Ki kezeli?</dt>
          <dd>
            A Vercel, adatfeldolgozóként, a{" "}
            <ExternalLink href={VERCEL.dpa}>Data Processing Addendum</ExternalLink> (adatfeldolgozási
            megállapodás) alapján. Egyes használati adatokat a Vercel a saját céljaira, önálló
            adatkezelőként is kezel; erről a{" "}
            <ExternalLink href={VERCEL.privacyNotice}>Vercel adatvédelmi tájékoztatója</ExternalLink>{" "}
            szól (angolul).
          </dd>
          <dt>Meddig?</dt>
          <dd>
            A jelenlegi Vercel-csomagunkban (Hobby) a számunkra látható kérésnaplók egy óráig
            érhetők el. Ezeket nem másoljuk, nem exportáljuk és nem elemezzük. A Vercel egyes
            naplóadatokat a saját biztonsági és üzemeltetési céljaira tovább is megőrizhet, ahogy
            azt az adatvédelmi tájékoztatója leírja.
          </dd>
          <dt>Adattovábbítás az EU-n kívülre</dt>
          <dd>
            A Vercel az Egyesült Államokban működik, és a weboldalt világszerte elosztott
            hálózaton szolgálja ki. Az adattovábbítás alapja, hogy a Vercel részt vesz az EU–USA
            adatvédelmi keretben, amelyről az Európai Bizottság 2023. július 10-én megállapította,
            hogy megfelelő védelmi szintet biztosít (GDPR 45. cikk), továbbá a Vercel
            adatfeldolgozási megállapodásában szereplő, az Európai Bizottság által elfogadott
            általános adatvédelmi kikötések ((EU) 2021/914 végrehajtási határozat; GDPR 46. cikk
            (2) bekezdés c) pont).
          </dd>
        </dl>

        <h3>3.2 A nyelv kiválasztása</h3>
        <p>
          Amikor megnyitja az oldal főcímét, a böngészője által küldött nyelvi beállítást
          (Accept-Language fejléc) csak arra használjuk, hogy Önt a magyar vagy az angol változatra
          irányítsuk. Ezt a beállítást nem tároljuk. Magát a kérést a fenti tárhelynaplók
          rögzítik.
        </p>

        <h3>3.3 A nekünk küldött e-mailek</h3>
        <dl>
          <dt>Kezelt adatok</dt>
          <dd>
            Az Ön e-mail-címe, a neve, ha megadja, valamint minden, amit ír vagy csatol.
          </dd>
          <dt>Cél</dt>
          <dd>Az Ön üzenetének elolvasása és megválaszolása.</dd>
          <dt>Jogalap</dt>
          <dd>
            Jogos érdekünk, hogy megválaszoljuk a hozzánk önként küldött üzeneteket (GDPR 6. cikk
            (1) bekezdés f) pont).
          </dd>
          <dt>Hol tároljuk?</dt>
          <dd>
            A csapat {GMAIL.name}-postafiókjában. A szolgáltatást az EGT-ben a {GMAIL.provider}{" "}
            ({GMAIL.address.join(", ")}) nyújtja. A Google az adatokat az Egyesült Államokban is
            kezelheti; a Google LLC tanúsította, hogy megfelel az{" "}
            <ExternalLink href={GMAIL.frameworks}>EU–USA adatvédelmi keretrendszernek</ExternalLink>.
            Részletek:{" "}
            <ExternalLink href={GMAIL.privacyPolicy}>a Google adatvédelmi irányelvei</ExternalLink>.
          </dd>
          <dt>Meddig?</dt>
          <dd>
            Az Ön üzeneteit a levélváltás utolsó üzenetétől számított 12 hónapon belül, vagy a
            hackathonprojekt lezárásakor töröljük, attól függően, melyik következik be előbb.
          </dd>
        </dl>

        <h3>3.4 A tesztdemó</h3>
        <p>
          A demó teljes egészében az Ön böngészőjében fut, és kitalált példaadatokkal dolgozik. Amit
          kiválaszt, azt sem mi, sem más nem kapja meg, és a készülékén sem tárolódik semmi.
          A demó a címsorban a „#” jel után megjelenítheti a választásait, hogy meg tudja osztani
          az adott nézetet; a cím ezen részét a böngészők nem küldik el egyetlen szervernek sem.
        </p>

        <h3>3.5 Sütik és hasonló technológiák</h3>
        <p>
          A weboldal nem használ sütiket, és nem tárol, illetve nem olvas ki semmit az Ön
          készülékéről (nincs helyi tárolás, nincs ujjlenyomat-alapú azonosítás). Nincs
          analitika, hirdetés, közösségimédia-beépülő vagy más követőkód. Ezért nincs
          sütifigyelmeztetés sem: hozzájárulás csak akkor kell, ha egy oldal információt tárol a
          felhasználó készülékén vagy onnan olvas ki (a 2002/58/EK irányelv 5. cikk (3) bekezdése és az
          elektronikus hírközlésről szóló 2003. évi C. törvény (Eht.) 155. § (4) bekezdése). Ha
          valaha analitikát vezetnénk be, előbb ezt a tájékoztatót frissítjük.
        </p>

        <h3>3.6 Betűtípusok és harmadik felek</h3>
        <p>
          A betűtípusokat és a képeket a weboldal saját domainjéről töltjük be, így egy oldal
          megnyitásakor a böngészője nem kapcsolódik a Google Fontshoz vagy más külső
          szolgáltatáshoz. Az oldal nem ágyaz be más weboldalakról származó tartalmat. Ha egy
          linken át másik oldalra lép (például a GitHubra), ott annak az oldalnak az
          adatkezelési tájékoztatója érvényes.
        </p>

        <h3>3.7 Amit nem csinálunk</h3>
        <p>
          Az Ön adatait nem adjuk el, és nem adjuk át senkinek azon túl, amit ez a tájékoztató
          leír. Nem készítünk Önről profilt, és nem hozunk Önre vonatkozó automatizált döntést (GDPR 22.
          cikk).
        </p>
      </section>

      <section aria-labelledby="privacy-rights">
        <h2 id="privacy-rights">4. Az Ön jogai</h2>
        <p>A GDPR alapján Önnek joga van:</p>
        <ul>
          <li>hozzáférni az Önről kezelt személyes adatokhoz (15. cikk);</li>
          <li>kérni a pontatlan adatok helyesbítését (16. cikk);</li>
          <li>kérni adatai törlését (17. cikk);</li>
          <li>kérni az adatkezelés korlátozását (18. cikk);</li>
          <li>
            az adathordozhatósághoz (20. cikk). Ez a jog a hozzájáruláson vagy szerződésen
            alapuló adatkezelésre vonatkozik, ezért az itt leírt, jogos érdeken alapuló
            adatkezelésre nem.
          </li>
        </ul>

        <h3>Tiltakozáshoz való jog</h3>
        <p>
          <strong>
            Mivel jogos érdekünkre hivatkozunk, a saját helyzetével kapcsolatos okokból bármikor
            tiltakozhat a 3. pontban leírt adatkezelés ellen (GDPR 21. cikk).
          </strong>{" "}
          Ilyenkor az adatkezelést abbahagyjuk, kivéve, ha bizonyítjuk, hogy olyan kényszerítő
          erejű jogos okok indokolják, amelyek elsőbbséget élveznek az Ön érdekeivel szemben, vagy
          ha jogi igény előterjesztéséhez, érvényesítéséhez vagy védelméhez szükséges.
        </p>

        <h3>Hogyan élhet a jogaival?</h3>
        <p>
          Kérjük, írjon nekünk e-mailt (<ContactEmail />). Indokolatlan késedelem nélkül, legfeljebb egy
          hónapon belül válaszolunk. Összetett kérés esetén ez a határidő további két hónappal
          meghosszabbítható; erről és az okáról az első hónapon belül tájékoztatunk (GDPR 12.
          cikk (3) bekezdés). A kérés teljesítése ingyenes. Személyazonossága megerősítéséhez
          további adatokat kérhetünk. A tárhelynaplókban szereplő IP-címet általában nem tudjuk
          személyhez kötni, ezért ha kérése naplóadatokra vonatkozik, kérjük, adja meg IP-címét és
          látogatása hozzávetőleges időpontját (GDPR 11. cikk).
        </p>
      </section>

      <section aria-labelledby="privacy-remedies">
        <h2 id="privacy-remedies">5. Panasz és jogorvoslat</h2>
        <p>
          Örülnénk, ha előbb nekünk szólna, hogy orvosolhassuk a problémát, de ez nem kötelező:
          közvetlenül az adatvédelmi hatósághoz vagy bírósághoz is fordulhat.
        </p>

        <h3>Panasz a Nemzeti Adatvédelmi és Információszabadság Hatóságnál</h3>
        <p>
          Panaszt tehet a {NAIH.nameHu}nál (NAIH) (GDPR 77. cikk; Infotv. 52. §):
        </p>
        <address>
          {NAIH.nameHu}
          <br />
          Cím: {NAIH.address}
          <br />
          Postacím: {NAIH.postal}
          <br />
          Telefon: <a href={NAIH.phoneHref}>{NAIH.phone}</a>
          <br />
          E-mail: <a href={`mailto:${NAIH.email}`}>{NAIH.email}</a>
          <br />
          Honlap: <ExternalLink href={NAIH.web}>naih.hu</ExternalLink>
        </address>
        <p>
          E-mailben a NAIH-nál eljárás nem kezdeményezhető. A{" "}
          <ExternalLink href={NAIH.contactPage}>NAIH ügyfélszolgálati oldala</ExternalLink>{" "}
          leírja, hogyan nyújthatja be panaszát elektronikusan vagy személyesen. Panaszt
          annak az EU-tagállamnak a felügyeleti hatóságánál is tehet, ahol él, dolgozik, vagy
          ahol a feltételezett jogsértés történt.
        </p>

        <h3>Bírósági jogorvoslat</h3>
        <p>
          Ha úgy gondolja, hogy megsértettük az adatvédelmi jogait, bírósághoz fordulhat
          (GDPR 79. cikk; Infotv. 23. §). Az ilyen perek a törvényszék hatáskörébe tartoznak, és
          a pert választása szerint a lakóhelye vagy a tartózkodási helye szerinti törvényszék
          előtt is megindíthatja. A felügyeleti hatóság Önre nézve kötelező döntésével szemben is
          bírósági jogorvoslattal élhet (GDPR 78. cikk).
        </p>
      </section>

      <section aria-labelledby="privacy-changes">
        <h2 id="privacy-changes">6. A tájékoztató módosítása</h2>
        <p>
          Ezt a tájékoztatót frissítjük, ha a weboldal olyan módon változik, amely érinti az
          Ön adatait, például ha analitikát vezetnénk be. A verziószám és a hatálybalépés dátuma
          lent látható. Az angol nyelvű változat:{" "}
          <Link href="/en/privacy" hrefLang="en" lang="en">
            Privacy notice
          </Link>
          .
        </p>
      </section>
    </>
  );
}
