/** Short lessons shown under the pretend portfolio. Every figure has its source. */

import type { Language } from "./types";

export interface Lesson {
  readonly title: string;
  readonly text: string;
  readonly source?: { readonly label: string; readonly url: string };
}

const FEES_URL = "https://tunis-stockexchange.com/en/commission-tarification-investisseurs";
const STUDY_URL = "https://ideas.repec.org/a/bla/jfinan/v55y2000i2p773-806.html";

export const LESSONS: Readonly<Record<Language, readonly Lesson[]>> = {
  fr: [
    {
      title: "Une action, c'est une part d'entreprise",
      text: "Si l'entreprise va mal, la part peut perdre presque toute sa valeur. Personne ne vous rembourse.",
    },
    {
      title: "Un ordre passe par un intermédiaire",
      text: "En Tunisie, on achète par un intermédiaire en bourse agréé. Un ordre « à cours limité » fixe le prix maximum que vous acceptez de payer.",
    },
    {
      title: "Les frais comptent à chaque ordre",
      text: "La part de la Bourse est plafonnée à 0,15 % par achat et par vente ; celle de l'intermédiaire se négocie. Ici, nous supposons 1 % au total : acheter puis vendre coûte alors environ 2 %.",
      source: { label: "Tarifs de la Bourse de Tunis", url: FEES_URL },
    },
    {
      title: "Le dividende n'est jamais promis",
      text: "C'est une part du bénéfice versée aux actionnaires, si l'entreprise le décide. Ce simulateur ne le compte pas.",
    },
    {
      title: "Certaines actions se vendent mal",
      text: "Beaucoup d'actions tunisiennes s'échangent peu. Le jour où vous voulez vendre, il n'y a pas toujours un acheteur au prix affiché.",
    },
    {
      title: "Ceux qui achètent et vendent le plus gagnent souvent moins",
      text: "Aux États-Unis, entre 1991 et 1996, les ménages les plus actifs ont gagné 11,4 % par an, contre 17,9 % pour le marché.",
      source: { label: "Barber et Odean, Journal of Finance, 2000", url: STUDY_URL },
    },
  ],
  en: [
    {
      title: "A share is a piece of a company",
      text: "If the company does badly, the piece can lose almost all its value. Nobody pays you back.",
    },
    {
      title: "An order goes through a broker",
      text: "In Tunisia, you buy through a licensed broker. A “limit order” sets the highest price you accept to pay.",
    },
    {
      title: "Fees count on every order",
      text: "The exchange's part is capped at 0.15% per purchase and per sale; the broker's part is negotiable. Here we assume 1% in total: buying then selling costs about 2%.",
      source: { label: "Tunis Stock Exchange fees", url: FEES_URL },
    },
    {
      title: "A dividend is never promised",
      text: "It is a part of the profit paid to shareholders, if the company decides so. This simulator does not count it.",
    },
    {
      title: "Some shares are hard to sell",
      text: "Many Tunisian shares trade little. On the day you want to sell, there is not always a buyer at the price shown.",
    },
    {
      title: "Those who trade the most often earn less",
      text: "In the United States, from 1991 to 1996, the most active households earned 11.4% a year, against 17.9% for the market.",
      source: { label: "Barber and Odean, Journal of Finance, 2000", url: STUDY_URL },
    },
  ],
};
