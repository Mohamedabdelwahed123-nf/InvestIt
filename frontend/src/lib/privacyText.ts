/** The privacy page. Every sentence describes what the code really does: change both together. */

import type { Language } from "./types";

export interface PrivacyText {
  readonly link: string;
  readonly title: string;
  readonly intro: string;
  readonly sections: readonly { readonly title: string; readonly body: string }[];
  readonly aiOff: string;
  readonly aiLocal: string;
  readonly aiOutside: (name: string) => string;
  readonly aiTitle: string;
  readonly ownerTitle: string;
  readonly owner: (name: string) => string;
  readonly contact: string;
}

const FR: PrivacyText = {
  link: "Confidentialité",
  title: "Confidentialité",
  intro:
    "Pas de compte, pas de publicité, pas de cookie, pas d'outil de mesure d'audience. Voici ce que le site garde, où, et combien de temps.",
  aiTitle: "Et l'IA\u00a0?",
  aiOff: "Ce site répond sans IA. Vos messages ne sont envoyés à aucune autre entreprise.",
  aiLocal:
    "Le modèle d'IA tourne sur notre propre serveur. Vos messages ne sont envoyés à aucune autre entreprise.",
  aiOutside: (name) =>
    `Pour rédiger la réponse, vos messages et les chiffres du calculateur sont envoyés à ${name}. N'écrivez ni votre nom ni un numéro de compte.`,
  sections: [
    {
      title: "La conversation",
      body: "Vos messages (montant, durée, épargne de précaution, tolérance au risque) restent dans la mémoire du serveur, sous un numéro au hasard. Ils sont effacés environ un jour après votre dernier message, ou au redémarrage du serveur. Ils ne sont pas écrits sur un disque.",
    },
    {
      title: "Sur votre appareil",
      body: "Votre langue, vos votes, un numéro au hasard pour voter, et le portefeuille fictif avec ses alertes si vous l'utilisez. Pour tout effacer, supprimez les données de ce site dans votre navigateur.",
    },
    {
      title: "Les votes et les produits proposés",
      body: "Un vote est enregistré avec le produit, le jour et une empreinte de votre numéro au hasard. Il compte pendant 30 jours. Un produit proposé est lu par l'éditeur du site\u00a0: n'y mettez rien de personnel.",
    },
    {
      title: "Votre adresse internet",
      body: "Elle sert à limiter le nombre de demandes. Elle reste en mémoire un jour au plus et n'est liée ni à vos votes ni à vos messages. Les liens vers d'autres sites suivent leurs propres règles.",
    },
  ],
  ownerTitle: "Éditeur du site",
  owner: (name) => `Ce site est publié par ${name}.`,
  contact: "Pour une question ou une demande sur vos données\u00a0:",
};

const EN: PrivacyText = {
  link: "Privacy",
  title: "Privacy",
  intro:
    "No account, no advertising, no cookie, no audience tracking. This is what the site keeps, where, and for how long.",
  aiTitle: "What about AI?",
  aiOff: "This site answers without any AI. Your messages are not sent to any other company.",
  aiLocal:
    "The AI model runs on our own server. Your messages are not sent to any other company.",
  aiOutside: (name) =>
    `To write the answer, your messages and the calculator's figures are sent to ${name}. Do not write your name or an account number.`,
  sections: [
    {
      title: "The conversation",
      body: "Your messages (amount, duration, emergency savings, risk tolerance) stay in the server's memory under a random number. They are deleted about a day after your last message, or when the server restarts. They are not written to a disk.",
    },
    {
      title: "On your device",
      body: "Your language, your votes, a random number used to vote, and the pretend portfolio with its alerts if you use it. To erase everything, clear this site's data in your browser.",
    },
    {
      title: "Votes and suggested products",
      body: "A vote is stored with the product, the day and a fingerprint of your random number. It counts for 30 days. A suggested product is read by the site's publisher: put nothing personal in it.",
    },
    {
      title: "Your internet address",
      body: "It is used to limit the number of requests. It stays in memory for a day at most and is linked neither to your votes nor to your messages. Links to other sites follow their own rules.",
    },
  ],
  ownerTitle: "Publisher",
  owner: (name) => `This site is published by ${name}.`,
  contact: "For a question or a request about your data:",
};

export const PRIVACY_TEXT: Readonly<Record<Language, PrivacyText>> = { fr: FR, en: EN };
