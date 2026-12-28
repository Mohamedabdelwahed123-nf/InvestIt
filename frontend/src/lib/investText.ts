/**
 * Interface text of the exchange block, the sources of gains and the monthly saving simulator.
 * Every amount comes from the server. Same rule as elsewhere: no verdict, no forecast.
 */

import type { PastKey, PastReason } from "./bourse";
import type { RequestErrorCode } from "./request";
import type { Language } from "./types";

const FR = {
  loading: "Calcul sur les séances passées…",
  updating: "Mise à jour…",
  retry: "Réessayer",
  errors: {
    rate_limited: "Trop de demandes à la fois. Attendez une minute, puis réessayez.",
    network: "Le serveur d'Invesit est injoignable. Vérifiez qu'il est lancé.",
    bad_response: "La réponse du serveur est illisible.",
    refused: "Le serveur n'a pas pu faire ce calcul.",
  } as Readonly<Record<RequestErrorCode, string>>,
  reasons: {
    no_data: "Les cours de la bourse ne sont pas encore téléchargés.",
    too_short: "Pas de résultat pour cette durée\u00a0: l'historique de la bourse est trop court.",
    mixed_data:
      "Pas de résultat\u00a0: les cours réels ne sont jamais mélangés avec des données d'exemple.",
  } as Readonly<Record<PastReason, string>>,
  outcomes: { worst: "Pire période", bad: "Mauvais", average: "Moyen", good: "Bon" },

  blockTitle: "Bourse de Tunis",
  blockHint: "À part, hors des deux plans",
  blockIntro: (amount: string, months: string) =>
    `${amount} placés ${months} dans le Tunindex, l'indice de toute la bourse. Ce n'est pas un produit à acheter.`,
  losing: (lost: string, total: string) =>
    `${lost} périodes sur ${total} ont fini en dessous de la somme placée.`,
  overlap: (separate: number) =>
    separate > 1
      ? `Ces périodes se chevauchent\u00a0: seules ${separate} se suivent sans se recouvrir.`
      : "Ces périodes se chevauchent\u00a0: l'historique n'en contient qu'une seule entière. C'est peu.",
  fall: (rate: string, peak: string, low: string) =>
    `Plus forte chute\u00a0: ${rate}, du ${peak} au ${low}.`,
  recovered: (day: string) => `Le sommet n'a été retrouvé que le ${day}.`,
  notRecovered: "Le sommet n'a pas encore été retrouvé.",
  basis: (from: string, to: string) =>
    `Cours du ${from} au ${to}, dividendes compris, frais non compris. Les deux plans reposent sur leur propre période\u00a0: ne comparez pas les montants au dinar près.`,

  gainsTitle: "D'où viennent les gains, et les pertes",
  gainsIntro: (amount: string, months: string) =>
    `Avec ${amount} pendant ${months}, d'après les périodes passées.`,
  gainsExample: "C'est un exemple\u00a0: donnez votre montant dans la conversation pour voir le vôtre.",
  interest: "Les intérêts",
  interestText:
    "Une obligation est un prêt à l'État ou à une entreprise, qui paie des intérêts. Les SICAV obligataires en détiennent surtout.",
  interestNote: "période moyenne, fonds obligataires",
  interestMissing: "Historique des fonds trop court pour cette durée.",
  dividends: "Les dividendes",
  dividendsText:
    "La part du bénéfice qu'une entreprise verse à ses actionnaires, si elle le décide. Le Tunindex les compte déjà, avec la ligne suivante.",
  dividendsPlain: "La part du bénéfice qu'une entreprise verse à ses actionnaires, si elle le décide.",
  dividendsNote: "compris dans la ligne suivante",
  price: "La hausse du cours, ou sa baisse",
  priceText:
    "Une action revendue plus cher rapporte la différence. Revendue moins cher, elle fait perdre. Personne ne rembourse la perte.",
  priceAverage: "période moyenne, Tunindex",
  priceBad: "mauvaise période",
  fees: "Les frais",
  feesText: (rate: string) =>
    `Retirés dans tous les cas, gain ou perte. Nous supposons ${rate} à l'achat et autant à la vente\u00a0: demandez le vrai tarif.`,
  feesPlain:
    "Retirés dans tous les cas, gain ou perte. Demandez la liste complète avant de signer.",
  feesNote: "achat et vente, période moyenne",

  monthlyTitle: "Et un peu chaque mois\u00a0?",
  monthlyIntro:
    "Le même versement au début de chaque mois, rejoué sur toutes les périodes passées. Le dernier versement n'a qu'un mois pour travailler.",
  monthlyAmount: "Versement par mois, en dinars",
  monthlyBad: "Entrez un montant entre 1 et 100\u00a0000 dinars.",
  monthlyDuration: "Pendant",
  paid: "Total versé",
  rows: {
    funds: "Fonds obligataires",
    index_common: "Tunindex, mêmes jours",
    index: "Tunindex, tout l'historique",
  } as Readonly<Record<PastKey, string>>,
  period: (from: string, to: string) => `du ${from} au ${to}`,
  commonNote:
    "Les deux premiers résultats portent sur les mêmes jours. Cette période est courte\u00a0: le troisième repose sur tout l'historique de la bourse.",
  onlyIndex: "Les prix des fonds ne couvrent pas une durée aussi longue\u00a0: seul le Tunindex est montré.",
  monthlyNote: "Sans les frais ni les impôts. Le passé ne prédit pas la suite.",

  stepsTitle: "Pour commencer vraiment",
  stepsIntro:
    "Invesit s'arrête ici\u00a0: il ne passe aucun ordre. Voici le chemin en Tunisie, avec la source officielle de chaque étape.",
  footer:
    "Les résultats passés ne prédisent pas les résultats futurs\u00a0; vous pouvez perdre de l'argent. Invesit ne manipule jamais votre argent.",
  backdrop: (from: string, to: string) =>
    `La ligne en fond de page est le Tunindex, du ${from} au ${to}.`,
  backdropSample: "La ligne en fond de page est un exemple fictif (SAMPLE), pas le vrai Tunindex.",
};

export type InvestText = typeof FR;

const EN: InvestText = {
  loading: "Computing on past sessions…",
  updating: "Updating…",
  retry: "Try again",
  errors: {
    rate_limited: "Too many requests at once. Wait a minute, then try again.",
    network: "The Invesit server cannot be reached. Check that it is running.",
    bad_response: "The server's answer cannot be read.",
    refused: "The server could not do this calculation.",
  },
  reasons: {
    no_data: "The exchange prices are not downloaded yet.",
    too_short: "No result for this duration: the exchange history is too short.",
    mixed_data: "No result: real prices are never mixed with sample data.",
  },
  outcomes: { worst: "Worst period", bad: "Bad", average: "Average", good: "Good" },

  blockTitle: "Tunis stock exchange",
  blockHint: "Apart, outside the two plans",
  blockIntro: (amount, months) =>
    `${amount} placed for ${months} in the Tunindex, the index of the whole exchange. It is not a product to buy.`,
  losing: (lost, total) => `${lost} periods out of ${total} ended below the amount placed.`,
  overlap: (separate) =>
    separate > 1
      ? `These periods overlap: only ${separate} follow one another without sharing days.`
      : "These periods overlap: the history holds only one full period. That is little.",
  fall: (rate, peak, low) => `Deepest fall: ${rate}, from ${peak} to ${low}.`,
  recovered: (day) => `The peak was only reached again on ${day}.`,
  notRecovered: "The peak has not been reached again yet.",
  basis: (from, to) =>
    `Prices from ${from} to ${to}, dividends included, fees not included. The two plans rest on their own period: do not compare the amounts to the dinar.`,

  gainsTitle: "Where gains come from, and losses",
  gainsIntro: (amount, months) => `With ${amount} for ${months}, based on past periods.`,
  gainsExample: "This is an example: give your amount in the conversation to see yours.",
  interest: "Interest",
  interestText:
    "A bond is a loan to the State or to a company, which pays interest. Bond SICAVs mostly hold bonds.",
  interestNote: "average period, bond funds",
  interestMissing: "Fund history too short for this duration.",
  dividends: "Dividends",
  dividendsText:
    "The part of its profit a company pays to its shareholders, if it decides so. The Tunindex already counts them, with the next line.",
  dividendsPlain: "The part of its profit a company pays to its shareholders, if it decides so.",
  dividendsNote: "included in the next line",
  price: "The price going up, or down",
  priceText:
    "A share sold for more earns the difference. Sold for less, it loses money. Nobody pays the loss back.",
  priceAverage: "average period, Tunindex",
  priceBad: "bad period",
  fees: "Fees",
  feesText: (rate) =>
    `Taken in every case, gain or loss. We assume ${rate} when buying and the same when selling: ask for the real price list.`,
  feesPlain: "Taken in every case, gain or loss. Ask for the full list before you sign.",
  feesNote: "buying and selling, average period",

  monthlyTitle: "And a little every month?",
  monthlyIntro:
    "The same payment at the start of each month, replayed on every past period. The last payment has only one month to work.",
  monthlyAmount: "Payment per month, in dinars",
  monthlyBad: "Enter an amount between 1 and 100,000 dinars.",
  monthlyDuration: "For",
  paid: "Total paid in",
  rows: {
    funds: "Bond funds",
    index_common: "Tunindex, same days",
    index: "Tunindex, whole history",
  },
  period: (from, to) => `from ${from} to ${to}`,
  commonNote:
    "The first two results cover the same days. That period is short: the third rests on the whole history of the exchange.",
  onlyIndex: "Fund prices do not cover such a long duration: only the Tunindex is shown.",
  monthlyNote: "Without fees or taxes. The past does not predict what comes next.",

  stepsTitle: "To really start",
  stepsIntro:
    "Invesit stops here: it places no order. This is the path in Tunisia, with the official source of each step.",
  footer:
    "Past results do not predict future results; you can lose money. Invesit never handles your money.",
  backdrop: (from, to) => `The line behind the page is the Tunindex, from ${from} to ${to}.`,
  backdropSample: "The line behind the page is a made-up example (SAMPLE), not the real Tunindex.",
};

export const INVEST_TEXT: Readonly<Record<Language, InvestText>> = { fr: FR, en: EN };

const MONTHS_PER_YEAR = 12;

/** 12 → "1 an", 18 → "18 mois", 36 → "3 ans". */
export function formatDuration(months: number, language: Language): string {
  const years = months / MONTHS_PER_YEAR;
  const isYears = Number.isInteger(years);
  const count = isYears ? years : months;
  if (language === "fr") {
    if (!isYears) return `${count} mois`;
    return count === 1 ? "1 an" : `${count} ans`;
  }
  const unit = isYears ? "year" : "month";
  return count === 1 ? `1 ${unit}` : `${count} ${unit}s`;
}
