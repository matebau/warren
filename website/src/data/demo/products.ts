import type { Product, StoreId } from "./types";

const p = (id: string, name: string, [lidl, tesco, spar, aldi, penny]: [number, number, number, number, number]): Product => ({
  id,
  name,
  prices: { lidl, tesco, spar, aldi, penny } satisfies Record<StoreId, number>,
});

// Illustrative 2026 HUF shelf prices. Not real offers.
export const PRODUCTS = {
  milk: p("milk", "Tej 2,8% 1 l", [389, 429, 449, 379, 419]),
  bread: p("bread", "Félbarna kenyér 1 kg", [599, 649, 679, 589, 639]),
  chicken: p("chicken", "Csirkemell filé 1 kg", [2899, 3199, 3299, 2949, 3099]),
  chickenSmall: p("chickenSmall", "Csirkemell filé 500 g", [1449, 1599, 1649, 1479, 1649]),
  eggs: p("eggs", "Tojás M 10 db", [1099, 1249, 1299, 1129, 1199]),
  tomato: p("tomato", "Paradicsom 1 kg", [1190, 1390, 1490, 1249, 1390]),
  tomatoSmall: p("tomatoSmall", "Paradicsom 500 g", [595, 695, 745, 625, 695]),
  yogurt: p("yogurt", "Natúr joghurt 500 g", [459, 499, 529, 449, 499]),
  rice: p("rice", "Barna rizs 1 kg", [899, 979, 1049, 929, 999]),
  cheese: p("cheese", "Trappista sajt, szeletelt 150 g", [849, 929, 999, 869, 949]),
  pork: p("pork", "Sertéskaraj 1 kg", [2799, 3199, 3399, 2699, 3099]),
  pasta: p("pasta", "Spagetti 500 g", [429, 499, 529, 439, 479]),
  passata: p("passata", "Paradicsomszósz 680 g", [489, 579, 619, 499, 559]),
  coffee: p("coffee", "Őrölt kávé 250 g", [1999, 2299, 2399, 1899, 2199]),
  apple: p("apple", "Alma 1 kg", [599, 699, 749, 609, 679]),
  oil: p("oil", "Napraforgóolaj 1 l", [899, 1049, 1099, 829, 999]),
  tortilla: p("tortilla", "Tortilla 8 db", [899, 999, 1049, 919, 1049]),
  lettuce: p("lettuce", "Fejes saláta", [449, 499, 529, 459, 529]),
  cola: p("cola", "Kóla 1,5 l", [549, 599, 629, 559, 599]),
} as const satisfies Record<string, Product>;
