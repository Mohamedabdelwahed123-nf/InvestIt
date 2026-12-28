/**
 * Interface text in French (default) and English.
 *
 * Fixed text only: it never contains numbers about the saver's money. Those always come from
 * the calculator. Wording rule (same as the backend): no verdict, no promise.
 */

import type { NodeKey } from "./route";
import type { Category, ChatErrorCode, Language, OutcomeLabel, Profile } from "./types";

export interface RouteStep {
  readonly title: string;
  readonly body: string;
}

export interface RouteText {
  readonly title: string;
  readonly intro: string;
  readonly diagram: string;
  readonly step: string;
  readonly nodes: Readonly<Record<NodeKey, string>>;
  readonly steps: readonly RouteStep[];
}

export interface Messages {
  readonly tagline: string;
  readonly navLabel: string;
  readonly navInvest: string;
  readonly navPrices: string;
  readonly navBourse: string;
  readonly languageSwitch: string;
  readonly newConversation: string;
  readonly banner: string;
  readonly chatTitle: string;
  readonly placeholder: string;
  readonly send: string;
  readonly sending: string;
  readonly you: string;
  readonly assistant: string;
  readonly suggestions: readonly string[];
  readonly intro: string;
  readonly toPlans: string;
  readonly howTitle: string;
  readonly howSteps: readonly string[];
  /** Third step on a site without AI. */
  readonly howCheck: string;
  readonly howMore: string;
  readonly route: RouteText;
  readonly steps: Readonly<Record<string, string>>;
  readonly errors: Readonly<Record<ChatErrorCode, string>>;
  readonly resultsTitle: string;
  readonly profiles: Readonly<Record<Profile, string>>;
  readonly profileHints: Readonly<Record<Profile, string>>;
  readonly categories: Readonly<Record<Category, string>>;
  readonly emergency: string;
  readonly equityExposure: string;
  readonly allocationCaption: string;
  readonly outcomesTitle: string;
  readonly outcomesIntro: (windows: number, months: number, from: string, to: string) => string;
  readonly outcomeLabels: Readonly<Record<OutcomeLabel, string>>;
  readonly startAmount: string;
  readonly finalValue: string;
  readonly gain: string;
  readonly returnRate: string;
  readonly noSimulation: string;
  readonly sampleBadge: string;
  readonly sampleExplain: string;
  readonly sourcesTitle: string;
  readonly page: string;
  readonly tableCaption: string;
  readonly plan: string;
}

const STEP_KEYS = [
  "intake",
  "ask",
  "give_up",
  "calculate",
  "cautious_agent",
  "growth_agent",
  "moderator_summary",
  "safety_check",
  "finalize",
  "safe_answer",
  "market",
] as const;

function steps(labels: readonly string[]): Record<string, string> {
  return Object.fromEntries(STEP_KEYS.map((key, i) => [key, labels[i]]));
}

const FR: Messages = {
  tagline: "Comprendre comment investir en Tunisie, avant de placer un dinar",
  navLabel: "Rubriques",
  navInvest: "Investir",
  navPrices: "Prix du quotidien",
  navBourse: "Bourse",
  languageSwitch: "English",
  newConversation: "Nouvelle conversation",
  banner: "Estimation éducative, pas un conseil. Invesit ne manipule jamais votre argent.",
  chatTitle: "Conversation",
  placeholder: "Par exemple : « J'ai 1 000 TND »",
  send: "Envoyer",
  sending: "Envoi…",
  you: "Vous",
  assistant: "Invesit",
  suggestions: ["J'ai 1 000 TND", "J'ai 5 000 TND à placer pour 3 ans", "Quels produits vont augmenter ?"],
  intro:
    "Bonjour. Dites-moi combien vous souhaitez placer. Je vous poserai ensuite quelques questions " +
    "(durée, épargne de précaution, tolérance au risque).",
  toPlans: "Voir vos deux plans",
  howTitle: "Comment ça marche",
  howSteps: [
    "Vous répondez à quelques questions.",
    "Un calculateur sans IA construit deux plans, Prudent et Croissance, et les teste sur l'historique.",
    "Deux agents IA discutent des plans ; un contrôle vérifie que chaque chiffre vient du calculateur.",
  ],
  howCheck: "La réponse, écrite sans IA, ne contient que des chiffres du calculateur.",
  howMore: "Voir le trajet complet",
  route: {
    title: "Du message aux deux plans",
    intro: "Ce qui se passe entre votre message et la réponse, dans l'ordre. Faites défiler.",
    diagram:
      "Schéma : vos réponses vont au calculateur, qui produit deux plans, Prudent et Croissance ; " +
      "chacun est testé sur le passé, puis deux agents débattent avant un contrôle final.",
    step: "Étape",
    nodes: {
      you: "Vous",
      calc: "Calculateur",
      cautious: "Prudent",
      growth: "Croissance",
      pastCautious: "Passé",
      pastGrowth: "Passé",
      debate: "Débat",
      check: "Contrôle",
    },
    steps: [
      {
        title: "Vos réponses",
        body: "Un montant, une durée, votre épargne de précaution et votre tolérance au risque. Rien d'autre.",
      },
      {
        title: "Deux plans, sans IA",
        body: "Un calculateur à règles fixes répartit le montant en deux plans, Prudent et Croissance, calculés au millime près.",
      },
      {
        title: "L'épreuve du passé",
        body: "Chaque plan est rejoué sur les périodes historiques : mauvais, moyen et bon scénario. Croissance s'écarte davantage.",
      },
      {
        title: "Deux agents débattent",
        body: "L'un défend la prudence, l'autre la croissance ; un modérateur résume le compromis, sans trancher pour vous.",
      },
      {
        title: "Le contrôle",
        body: "Chaque chiffre doit venir du calculateur et aucune promesse n'est permise. La réponse finit par un avertissement.",
      },
    ],
  },
  steps: steps([
    "Lecture de vos réponses",
    "Réponse reçue",
    "Arrêt des questions",
    "Calculateur : plans et simulations",
    "Point de vue prudent",
    "Point de vue croissance",
    "Synthèse du modérateur",
    "Contrôle de sécurité",
    "Réponse prête",
    "Réponse prête (modèle neutre)",
    "Prix publiés et actualités",
  ]),
  errors: {
    conflict: "La réponse précédente est encore en cours. Patientez un instant.",
    too_large: "Message trop long.",
    invalid_request: "Ce message n'a pas pu être lu. Essayez une phrase plus simple.",
    rate_limited: "Trop de messages d'un coup. Attendez une minute.",
    internal_error: "Une erreur est survenue de notre côté. Réessayez.",
    network: "Le serveur Invesit est injoignable. Vérifiez votre connexion ou qu'il est démarré.",
    bad_response: "Réponse inattendue du serveur. Réessayez.",
    aborted: "Envoi annulé.",
  },
  resultsTitle: "Vos deux plans",
  profiles: { cautious: "Prudent", growth: "Croissance" },
  profileHints: {
    cautious: "Plus de stabilité, moins d'actions",
    growth: "Plus d'actions, plus de variations",
  },
  categories: {
    bond_sicav: "SICAV obligataire",
    national_bond: "Emprunt obligataire national",
    mixed_sicav: "SICAV mixte",
    equity_sicav: "SICAV actions",
  },
  emergency: "épargne de précaution",
  equityExposure: "Exposition aux actions",
  allocationCaption: "Répartition, du plus stable au plus risqué",
  outcomesTitle: "Ce qu'aurait donné le passé",
  outcomesIntro: (w, m, from, to) =>
    `${w} périodes historiques de ${m} mois (fin entre le ${from} et le ${to}). ` +
    "Mauvais, moyen et bon scénario = 10e, 50e et 90e centiles.",
  outcomeLabels: { bad: "Mauvais", average: "Moyen", good: "Bon" },
  startAmount: "Montant de départ",
  finalValue: "Valeur finale",
  gain: "Gain",
  returnRate: "Rendement",
  noSimulation: "Pas de simulation pour cet horizon : l'historique disponible est trop court.",
  sampleBadge: "Données d'exemple",
  sampleExplain: "Ces fonds sont fictifs (SAMPLE) : les chiffres illustrent la méthode, pas le marché réel.",
  sourcesTitle: "Sources citées",
  page: "p.",
  tableCaption: "Valeurs des scénarios par plan",
  plan: "Plan",
};

const EN: Messages = {
  tagline: "Understand how to invest in Tunisia, before placing a single dinar",
  navLabel: "Sections",
  navInvest: "Invest",
  navPrices: "Everyday prices",
  navBourse: "Stock exchange",
  languageSwitch: "Français",
  newConversation: "New conversation",
  banner: "Educational estimate, not advice. Invesit never handles your money.",
  chatTitle: "Conversation",
  placeholder: "For example: “I have 1,000 TND”",
  send: "Send",
  sending: "Sending…",
  you: "You",
  assistant: "Invesit",
  suggestions: ["I have 1000 TND", "I have 5000 TND to invest for 3 years", "Which products will go up?"],
  intro:
    "Hello. Tell me how much you would like to invest. I will then ask a few questions " +
    "(horizon, emergency savings, risk tolerance).",
  toPlans: "See your two plans",
  howTitle: "How it works",
  howSteps: [
    "You answer a few questions.",
    "A calculator with no AI builds two plans, Cautious and Growth, and tests them on past data.",
    "Two AI agents discuss the plans; a check makes sure every number comes from the calculator.",
  ],
  howCheck: "The answer, written without AI, only contains the calculator's figures.",
  howMore: "See the full path",
  route: {
    title: "From your message to two plans",
    intro: "What happens between your message and the answer, in order. Scroll on.",
    diagram:
      "Diagram: your answers go to the calculator, which makes two plans, Cautious and Growth; " +
      "each is tested on past data, then two agents debate before a final check.",
    step: "Step",
    nodes: {
      you: "You",
      calc: "Calculator",
      cautious: "Cautious",
      growth: "Growth",
      pastCautious: "Past",
      pastGrowth: "Past",
      debate: "Debate",
      check: "Check",
    },
    steps: [
      {
        title: "Your answers",
        body: "An amount, a horizon, your emergency savings and your risk tolerance. Nothing else.",
      },
      {
        title: "Two plans, no AI",
        body: "A fixed-rule calculator splits the amount into two plans, Cautious and Growth, exact to the millime.",
      },
      {
        title: "The test of the past",
        body: "Each plan is replayed over historical periods: bad, average and good scenario. Growth spreads wider.",
      },
      {
        title: "Two agents debate",
        body: "One argues for caution, the other for growth; a moderator sums up the trade-off without deciding for you.",
      },
      {
        title: "The check",
        body: "Every number must come from the calculator and no promise is allowed. The answer ends with a disclaimer.",
      },
    ],
  },
  steps: steps([
    "Reading your answers",
    "Answer received",
    "Stopping the questions",
    "Calculator: plans and simulations",
    "Cautious view",
    "Growth view",
    "Moderator summary",
    "Safety check",
    "Answer ready",
    "Answer ready (neutral template)",
    "Published prices and news",
  ]),
  errors: {
    conflict: "The previous answer is still running. Please wait a moment.",
    too_large: "Message too long.",
    invalid_request: "This message could not be read. Try a simpler sentence.",
    rate_limited: "Too many messages at once. Wait a minute.",
    internal_error: "Something went wrong on our side. Please try again.",
    network: "The Invesit server cannot be reached. Check your connection or that it is running.",
    bad_response: "Unexpected server response. Please try again.",
    aborted: "Sending cancelled.",
  },
  resultsTitle: "Your two plans",
  profiles: { cautious: "Cautious", growth: "Growth" },
  profileHints: {
    cautious: "More stability, fewer shares",
    growth: "More shares, more ups and downs",
  },
  categories: {
    bond_sicav: "Bond SICAV",
    national_bond: "National bond loan",
    mixed_sicav: "Mixed SICAV",
    equity_sicav: "Equity SICAV",
  },
  emergency: "emergency savings",
  equityExposure: "Equity exposure",
  allocationCaption: "Split, from most stable to riskiest",
  outcomesTitle: "What the past would have given",
  outcomesIntro: (w, m, from, to) =>
    `${w} historical ${m}-month periods (ending between ${from} and ${to}). ` +
    "Bad, average and good = 10th, 50th and 90th percentiles.",
  outcomeLabels: { bad: "Bad", average: "Average", good: "Good" },
  startAmount: "Starting amount",
  finalValue: "Final value",
  gain: "Gain",
  returnRate: "Return",
  noSimulation: "No simulation for this horizon: the available history is too short.",
  sampleBadge: "Sample data",
  sampleExplain: "These funds are synthetic (SAMPLE): the numbers show the method, not the real market.",
  sourcesTitle: "Cited sources",
  page: "p.",
  tableCaption: "Scenario values by plan",
  plan: "Plan",
};

export const MESSAGES: Readonly<Record<Language, Messages>> = { fr: FR, en: EN };
