class UnsupportedLanguageError(Exception):
    """The texts are in a language that we have no model for, so names in them would stay visible.
    It has no message on purpose: a message could end up in a log together with the text."""
