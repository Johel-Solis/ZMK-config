"""Qué tecla física produce cada carácter según el idioma configurado en el PC."""

LETRAS = {c: c.upper() for c in "abcdefghijklmnopqrstuvwxyz"}
NUMEROS = {c: f"N{c}" for c in "0123456789"}


def _tabla(filas):
    """Cada fila: tecla ZMK, carácter normal, con Shift y con AltGr."""
    tabla = {}
    for tecla, *caracteres in filas:
        for caracter, forma in zip(caracteres, ("{}", "LS({})", "RA({})")):
            if caracter:
                tabla[caracter] = forma.format(tecla)
    return tabla


IDIOMAS = {
    "en-us": {**LETRAS, **NUMEROS, **_tabla([
        ("N1", None, "!"), ("N2", None, "@"), ("N3", None, "#"), ("N4", None, "$"),
        ("N5", None, "%"), ("N6", None, "^"), ("N7", None, "&"), ("N8", None, "*"),
        ("N9", None, "("), ("N0", None, ")"),
        ("MINUS", "-", "_"), ("EQUAL", "=", "+"), ("LBKT", "[", "{"), ("RBKT", "]", "}"),
        ("BSLH", "\\", "|"), ("SEMI", ";", ":"), ("SQT", "'", '"'), ("GRAVE", "`", "~"),
        ("COMMA", ",", "<"), ("DOT", ".", ">"), ("SLASH", "/", "?"),
    ])},
    "es-latam": {**LETRAS, **NUMEROS, **_tabla([
        ("N1", None, "!"), ("N2", None, '"'), ("N3", None, "#"), ("N4", None, "$"),
        ("N5", None, "%"), ("N6", None, "&"), ("N7", None, "/"), ("N8", None, "("),
        ("N9", None, ")"), ("N0", None, "="), ("Q", None, None, "@"),
        ("MINUS", "'", "?", "\\"), ("EQUAL", "¿", "¡"), ("LBKT", "´", "¨"),
        ("RBKT", "+", "*", "~"), ("SEMI", "ñ", "Ñ"), ("SQT", "{", "[", "^"),
        ("BSLH", "}", "]", "`"), ("GRAVE", "|", "°", "¬"), ("COMMA", ",", ";"),
        ("DOT", ".", ":"), ("SLASH", "-", "_"), ("NON_US_BSLH", "<", ">"),
    ])},
}


def con_shift(idioma, caracter):
    """Carácter que sale al pulsar la misma tecla con Shift, o None."""
    tabla = IDIOMAS[idioma]
    tecla = tabla.get(caracter)
    if tecla is None or "(" in tecla or caracter.isalpha():
        return None
    return next((c for c, t in tabla.items() if t == f"LS({tecla})"), None)
