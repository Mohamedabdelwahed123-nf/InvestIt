"""Word rules that sort price headlines. No AI: the same headline always gives the same answer.

Every pattern reads normalised text (lower case, no accents, one spelling per Arabic letter).
"""

import re
from enum import StrEnum

from backend.market.text import any_term


class Direction(StrEnum):
    UP = "up"
    DOWN = "down"
    SHORTAGE = "shortage"
    STABLE = "stable"
    INFO = "info"


def _terms(words: str) -> re.Pattern[str]:
    return any_term(w.strip() for w in words.split(",") if w.strip())


_PRICE = _terms(
    "prix, tarif, tarifs, coute, cher, chers, chere, cheres, promotion, promotions, reduction, "
    "reductions, remise, remises, price, prices, سعر, أسعار, أسعارها, سعرها, سوم, "
    "غلاء, تخفيض, تخفيضات, ترفيع, تسعيرة, تغلى"
)
_MONEY = re.compile(r"\d\s*(?:dinars?|dt|tnd|millimes?|دينارا?|دنانير|مليما?|مليمات)(?!\w)")
_SHORTAGE_WORDS = (
    "penurie, penuries, rupture de stock, ruptures de stock, manque, introuvable, introuvables, "
    "rarefaction, shortage, shortages, نقص, فقدان, مفقود, مفقودة, ندرة"
)
_SHORTAGE = _terms(_SHORTAGE_WORDS)
_SUPPLY = _terms(
    _SHORTAGE_WORDS
    + ", inflation, stock, stocks, approvisionnement, disponibilite, تزويد, مخزون, توفر"
)
_UP = _terms(
    "hausse, hausses, augmente, augmentent, augmenter, augmentation, augmentations, flambee, "
    "flambent, flambe, flamber, envolee, envolent, s'envole, s'envolent, rencherissement, grimpe, "
    "grimpent, bondit, bondissent, majoration, plus cher, plus chers, ارتفاع, ترتفع, ارتفعت, "
    "زيادة, زيادات, ترفيع, غلاء, تغلى, التهاب"
)
_DOWN = _terms(
    "baisse, baisses, baissent, baisser, recul, reculent, recule, chute, chutent, chuter, "
    "effondrement, reduction, reductions, promotion, promotions, remise, remises, moins cher, "
    "moins chers, prix reduit, prix reduits, degringole, انخفاض, تنخفض, انخفضت, تراجع, هبوط, "
    "تخفيض, تخفيضات, منخفضة, رخص"
)
_STABLE = _terms(
    "maintenu, maintenus, maintenue, inchange, inchanges, inchangee, stable, stables, dement, "
    "استقرار, دون تغيير, تنفي, ينفي"
)
_NO_RISE = re.compile(
    r"(?<!\w)(?:pas (?:de |d')|aucune? |ni |sans |موش باش |لا |عدم )(?:\S+\s){0,2}"
    r"(?:hausses?|augmentations?|ajustements?|تغلي|زياده|ترفيع)(?!\w)"
)
_NO_SHORTAGE = re.compile(
    r"(?<!\w)(?:sans|eviter|evite|prevenir|pas de|aucune|apres|fin de|contre)\s(?:\S+\s){0,2}"
    r"(?:penuries?|ruptures?|manque)|(?<!\w)(?:تفادي|تجنب|لا)\s(?:\S+\s){0,2}نقص"
)
_EXPECTED = _terms(
    "devrait, devraient, prevu, prevue, prevus, prevoit, attendu, attendue, attendus, bientot, "
    "prochain, prochaine, prochainement, a partir du, des le, previsions, en ligne de mire, "
    "s'attendre, expected, متوقع, متوقعة, مرتقب, مرتقبة, باش, ماشية, قريبا, بداية من, انطلاقا من"
)
# Someone asks for another price: the price itself has not moved.
_DEMAND = _terms(
    "reclame, reclament, reclamant, demande, demandent, exige, exigent, revendique, "
    "revendiquent, appelle, appellent, يطالب, يطالبون, تطالب, مطالب"
)
_CONSUMER = _terms(
    "produits alimentaires, produits de base, produits de premiere necessite, denrees, "
    "produits subventionnes, bir el kassaa, legumes, fruits, poisson, poissons, viandes, viande, "
    "marche de gros, grandes surfaces, les surfaces, pouvoir d'achat, panier de la menagere, "
    "fourrages, prix a la consommation, inflation, approvisionnement et prix, خضر, غلال, "
    "مواد غذائية, مواد أساسية, مواد استهلاكية, بئر القصعة, مساحات تجارية, مغازات كبرى, أسماك, لحوم"
)
_FOREIGN = _terms(
    "egypte, egyptien, egyptienne, algerie, algerien, algerienne, maroc, marocain, libye, libyen, "
    "france, francais, italie, espagne, allemagne, ukraine, russie, iran, irak, syrie, liban, "
    "turquie, chine, inde, etats-unis, usa, trump, royaume-uni, union europeenne, zone euro, "
    "gaza, israel, nigeria, senegal, مصر, الجزائر, المغرب, ليبيا, فرنسا, أمريكا, إيران, روسيا, "
    "غزة, لبنان, سوريا, تركيا"
)
_TUNISIA = re.compile(r"tunis|تونس")
# "Prix" is also a prize: awards and sport are not price news.
_AWARD = re.compile(
    r"(?<!\w)(?:premier|grand|1er|laureat\w*|remporte\w*|decroche\w*)\s(?:\S+\s){0,3}prix(?!\w)"
    r"|(?<!\w)prix (?:arabe|nobel|goncourt|des medias|de la commune|innovation)"
)


def is_price_or_supply_news(plain: str, *, names_a_product: bool) -> bool:
    """Does the headline speak of the price or supply of something people buy every day?"""
    speaks_of_it = _PRICE.search(plain) or _MONEY.search(plain) or _SUPPLY.search(plain)
    about_shopping = names_a_product or _CONSUMER.search(plain)
    return bool(speaks_of_it and about_shopping) and not _AWARD.search(plain)


def is_foreign(plain: str) -> bool:
    return bool(_FOREIGN.search(plain)) and not _TUNISIA.search(plain)


def is_expected(plain: str) -> bool:
    return bool(_EXPECTED.search(plain))


def direction(plain: str) -> Direction:
    """Up, down, shortage or stable only when the headline says so plainly, otherwise info."""
    if _STABLE.search(plain) or _NO_RISE.search(plain):
        return Direction.STABLE
    if _SHORTAGE.search(plain):
        return Direction.INFO if _NO_SHORTAGE.search(plain) else Direction.SHORTAGE
    if _DEMAND.search(plain):
        return Direction.INFO
    up, down = bool(_UP.search(plain)), bool(_DOWN.search(plain))
    if _PRICE.search(plain) and up != down:
        return Direction.UP if up else Direction.DOWN
    return Direction.INFO
