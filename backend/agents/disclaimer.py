"""The disclaimer in the saver's language (the calculator's own text is English)."""

from backend.calculator.schemas import DISCLAIMER

DISCLAIMER_FR = (
    "Estimation fondée sur des données passées, pas un conseil. Les résultats passés ne "
    "préjugent pas des résultats futurs ; vous pouvez perdre de l'argent. Invesit ne gère "
    "jamais votre argent."
)


def disclaimer_for(language: str | None) -> str:
    """French for 'fr', the calculator's English text otherwise."""
    return DISCLAIMER_FR if language == "fr" else DISCLAIMER
