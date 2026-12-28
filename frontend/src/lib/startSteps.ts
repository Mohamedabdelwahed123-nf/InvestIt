/** How to really start in Tunisia. Every fact was read on the linked official page (2026-12-28). */

import type { Language } from "./types";

export interface StartStep {
  readonly title: string;
  readonly text: string;
  readonly sources: readonly { readonly label: string; readonly url: string }[];
}

const CMF_FAQ = "https://www.cmf.tn/?q=faq-page";
const CMF_LIST = "https://www.cmf.tn/intervenants-sur-le-marche-financier";
const CMF_FRAUD =
  "https://www.cmf.tn/?q=guide-pratique-pour-prevenir-les-fraudes-sur-internet-et-investir-avec-vigilance";
const CMF_GUARANTEE =
  "https://www.cmf.tn/sites/default/files/pdfs/reglementation/textes-reference/arr_010409_fr.pdf";
const EXCHANGE_FAQ = "https://tunis-stockexchange.com/faq";
const EXCHANGE_FEES = "https://tunis-stockexchange.com/en/commission-tarification-investisseurs";

export const START_STEPS: Readonly<Record<Language, readonly StartStep[]>> = {
  fr: [
    {
      title: "Fixez votre durée",
      text: "Court, moyen ou long terme\u00a0: la Bourse de Tunis conseille de le décider avant de choisir un placement.",
      sources: [{ label: "Bourse de Tunis, questions fréquentes", url: EXCHANGE_FAQ }],
    },
    {
      title: "Trouvez la bonne porte",
      text: "Les SICAV et les FCP s'achètent auprès de leurs distributeurs, en général des banques et des intermédiaires en bourse. Les actions passent seulement par un intermédiaire en bourse agréé.",
      sources: [
        { label: "CMF, questions fréquentes", url: CMF_FAQ },
        { label: "CMF, liste des intermédiaires", url: CMF_LIST },
      ],
    },
    {
      title: "Vérifiez l'agrément",
      text: "Un fonds doit être agréé par le Conseil du Marché Financier (CMF), et son prospectus doit vous être remis à la souscription. Méfiez-vous des offres reçues par internet.",
      sources: [
        { label: "CMF, questions fréquentes", url: CMF_FAQ },
        { label: "CMF, prévenir les fraudes", url: CMF_FRAUD },
      ],
    },
    {
      title: "Demandez tous les frais",
      text: "Exigez le barème des commissions avant de signer. La part de la Bourse est plafonnée à 0,15\u00a0% par achat et par vente d'actions\u00a0; celle de l'intermédiaire s'y ajoute.",
      sources: [
        { label: "Bourse de Tunis, questions fréquentes", url: EXCHANGE_FAQ },
        { label: "Bourse de Tunis, tarifs", url: EXCHANGE_FEES },
      ],
    },
    {
      title: "Ouvrez le compte, donnez l'ordre",
      text: "Un ordre indique le titre, la quantité et le prix. Si vous fixez un prix d'achat, c'est le maximum que vous acceptez de payer.",
      sources: [{ label: "Bourse de Tunis, questions fréquentes", url: EXCHANGE_FAQ }],
    },
    {
      title: "Gardez les preuves",
      text: "Demandez à l'intermédiaire un avis d'opéré après chaque opération. En cas de litige sur un fonds, écrivez d'abord à l'établissement, puis au CMF.",
      sources: [
        { label: "Bourse de Tunis, questions fréquentes", url: EXCHANGE_FAQ },
        { label: "CMF, questions fréquentes", url: CMF_FAQ },
      ],
    },
    {
      title: "Sachez ce qui n'est pas couvert",
      text: "Un fonds de garantie peut intervenir si votre intermédiaire ne rend pas votre argent ou vos titres, dans la limite de 30\u00a0000 dinars par client. Il ne couvre pas une baisse des cours.",
      sources: [{ label: "Arrêté du 1er avril 2009, articles 2 et 8", url: CMF_GUARANTEE }],
    },
  ],
  en: [
    {
      title: "Set your duration",
      text: "Short, medium or long term: the Tunis Stock Exchange advises deciding this before choosing an investment.",
      sources: [{ label: "Tunis Stock Exchange, FAQ (French)", url: EXCHANGE_FAQ }],
    },
    {
      title: "Find the right door",
      text: "SICAV and FCP funds are bought from their distributors, usually banks and brokers. Shares only go through a licensed broker.",
      sources: [
        { label: "CMF, FAQ (French)", url: CMF_FAQ },
        { label: "CMF, list of brokers (French)", url: CMF_LIST },
      ],
    },
    {
      title: "Check the licence",
      text: "A fund must be approved by the market authority (CMF), and you must be given its prospectus when you subscribe. Be wary of offers received online.",
      sources: [
        { label: "CMF, FAQ (French)", url: CMF_FAQ },
        { label: "CMF, preventing fraud (French)", url: CMF_FRAUD },
      ],
    },
    {
      title: "Ask for every fee",
      text: "Ask for the commission list before you sign. The exchange's part is capped at 0.15% per purchase and per sale of shares; the broker's part comes on top.",
      sources: [
        { label: "Tunis Stock Exchange, FAQ (French)", url: EXCHANGE_FAQ },
        { label: "Tunis Stock Exchange, fees", url: EXCHANGE_FEES },
      ],
    },
    {
      title: "Open the account, give the order",
      text: "An order states the security, the quantity and the price. If you set a buying price, it is the most you accept to pay.",
      sources: [{ label: "Tunis Stock Exchange, FAQ (French)", url: EXCHANGE_FAQ }],
    },
    {
      title: "Keep the proof",
      text: "Ask the broker for a trade confirmation after each operation. In a dispute about a fund, write to the institution first, then to the CMF.",
      sources: [
        { label: "Tunis Stock Exchange, FAQ (French)", url: EXCHANGE_FAQ },
        { label: "CMF, FAQ (French)", url: CMF_FAQ },
      ],
    },
    {
      title: "Know what is not covered",
      text: "A guarantee fund can step in if your broker does not return your money or securities, up to 30,000 dinars per client. It does not cover falling prices.",
      sources: [{ label: "Order of 1 April 2009, articles 2 and 8 (French)", url: CMF_GUARANTEE }],
    },
  ],
};
