import pytest

from app.redaction.detectors.language_detector import detect_language
from app.redaction.unsupported_language_error import UnsupportedLanguageError

ENGLISH = "Gary Mason from Juniper Interiors visited the house in Manchester on Monday."
POLISH = "Tomasz Kowalski z firmy Budimex spotkał się z klientem w Krakowie w poniedziałek."
DUTCH = "Jan de Vries woont in Utrecht en werkt sinds maandag voor Philips."
GERMAN = ("Der Kunde hat am Montag angerufen und gesagt, dass die Küche noch nicht fertig ist. "
          "Wir müssen in der nächsten Woche mit dem Elektriker sprechen.")


@pytest.mark.parametrize(
    "texts, language",
    [
        pytest.param([ENGLISH], "en", id="English"),
        pytest.param([POLISH], "pl", id="Polish"),
        pytest.param(["Prosze o kontakt z klientem, to jest pilne i nie moze czekac."], "pl", id="Polish without accents"),
        pytest.param(["The meeting with Agnieszka Wróblewicz is on Monday, and she will bring the plans."], "en",
                     id="English with a Polish name"),
        pytest.param([DUTCH], "nl", id="Dutch"),
        pytest.param(["Elektryk", POLISH], "pl", id="all texts count together"),
        pytest.param([POLISH, "Elektryk"], "pl", id="also when the short text comes last"),
        pytest.param(["DE KEUKEN IS NOG NIET KLAAR EN DE KLANT IS NIET BLIJ."], "nl", id="in capitals"),
        pytest.param([], "en", id="no texts"),
        pytest.param([""], "en", id="an empty text"),
    ],
)
def test_detect_language(texts, language):
    assert detect_language(texts) == language


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(GERMAN, id="German"),
        pytest.param("Le client a appelé lundi et il a dit que la cuisine n'est pas encore prête. Nous devons parler avec "
                     "l'électricien la semaine prochaine.", id="French"),
        pytest.param("El cliente llamó el lunes y dijo que la cocina todavía no está lista. Tenemos que hablar con el "
                     "electricista.", id="Spanish"),
        pytest.param("Zákazník volal v pondělí a řekl, že kuchyně ještě není hotová. Příští týden musíme mluvit s "
                     "elektrikářem, protože zásuvky jsou na špatném místě.", id="Czech, which looks like Polish"),
        # Another script: the letters are enough
        pytest.param("Клієнт зателефонував у понеділок", id="Ukrainian"),
        pytest.param("客户星期一打电话说厨房还没有准备好", id="Chinese, without spaces"),
        pytest.param("العميل اتصل يوم الاثنين", id="Arabic"),
    ],
)
def test_refuses_another_language(text):
    with pytest.raises(UnsupportedLanguageError):
        detect_language([text])


def test_refuses_another_language_that_is_spread_over_the_texts():
    with pytest.raises(UnsupportedLanguageError):
        detect_language(["Keuken", *GERMAN.split(". ")])


@pytest.mark.parametrize(
    "texts",
    [
        pytest.param(["Electrician"], id="one word"),
        pytest.param(["Elektriker"], id="one German word"),
        pytest.param(["Kunde ist nicht zufrieden"], id="a few German words"),
        pytest.param(["Jan de Vries, Piet van der Berg, Kees de Jong, Els de Wit"], id="a list of names"),
        pytest.param([ENGLISH, "Ask Андрій Шевченко"], id="a name in another script"),
        pytest.param([DUTCH, DUTCH, DUTCH, "Der Kunde hat angerufen und ist da."], id="one German sentence"),
        pytest.param(["北京"], id="two Chinese characters"),
        pytest.param(["15.10.2026, 07700 900412"], id="no words at all"),
    ],
)
def test_lets_a_text_through_when_it_is_not_sure(texts):
    assert detect_language(texts) in ["en", "pl", "nl"]
