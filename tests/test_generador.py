import json

import pytest

from generador import __main__ as programa
from generador import zmk
from generador.ficha import PANTALLAS, cargar
from generador.guia import caracteres, crear
from generador.teclas import ErrorFicha


@pytest.fixture
def ficha(tmp_path):
    def crear_ficha(texto="", base="es-latam"):
        ruta = tmp_path / "prueba.yaml"
        ruta.write_text(f"base: {base}\nidioma: {base}\n{texto}", encoding="utf-8")
        return cargar(ruta)
    return crear_ficha


def tecla(t, palabra):
    """Traduce una palabra poniéndola en la primera tecla de la base."""
    return t(f"atajos: [vscode]\ncambios: {{qwerty: {{esc: {json.dumps(palabra)}}}}}").capas["qwerty"][0]


@pytest.mark.parametrize("palabra, esperado", [
    ("ñ", "&kp SEMI"), ("Ñ", "&kp LS(SEMI)"), ("@", "&kp RA(Q)"), ("¿", "&kp EQUAL"),
    ("/", "&kp LS(N7)"), ("*", "&kp LS(RBKT)"), ("+", "&kp RBKT"), ("<", "&kp NON_US_BSLH"),
    ("ctrl+shift+s", "&kp LC(LS(S))"), ("ctrl++", "&kp LC(RBKT)"),
    ("space/lower", "&lt CAPA_LOWER SPACE"), ("a/win", "&mt LGUI A"),
    ("capa:raise", "&mo CAPA_RAISE"), ("fijar:raise", "&tog CAPA_RAISE"),
    ("vs.save", "&kp LC(S)"), ("bt.1", "&bt BT_SEL 0"), ("usb/bt", "&out OUT_TOG"), ("A", "&kp A"),
])
def test_palabras(ficha, palabra, esperado):
    assert tecla(ficha, palabra).zmk == esperado


def test_doble_toque_se_reutiliza(ficha):
    t = ficha("cambios: {qwerty: {esc: shift*caps, tab: 'a/win*b'}}")
    q = t.capas["qwerty"]
    assert q[0].zmk == q[24].zmk
    assert ("&mt LGUI A", "&kp B") in t.dobles


@pytest.mark.parametrize("texto, mensaje", [
    ("pantala: oled", "quisiste decir pantalla"),
    ("pantalla: lcd", "opciones"),
    ("pantalla: nice_view\nleds: 27", "mismo pin"),
    ("leds: {brillo_max: 200}", "fuera de rango"),
    ("leds: true", "número entero"),
    ("ajustes: {reposo_segundos: 900}", "después del reposo"),
    ("ajustes: 5", "opción: valor"),
    ("nombre: Teclado demasiado largo", "16 letras"),
    ("capas: {lower: 'a b c'}", "necesita 42"),
    ("cambios: {qwerty: {esc: esx}}", "fila 1 izquierda, tecla 1.*esc"),
    ("cambios: {qwerty: {esc: space/nada}}", "no existe la capa"),
    ("cambios: {qwerty: {esc: vs.save}}", "agrega `atajos"),
    ("cambios: {qwerty: {f9: esc}}", "aparece 0 veces"),
    ("atajos_propios: {x: ctrl+nada}", "combinación no válida"),
    ("leds: 1\nleds: 2", "repetido"),
    ("combinar: [{si: [lower]}]", "combinar"),
])
def test_errores_claros(ficha, texto, mensaje):
    with pytest.raises(ErrorFicha, match=mensaje):
        ficha(texto)


def test_atajo_propio_y_capa_nueva(ficha):
    t = ficha("atajos_propios: {captura: [win+shift+s, Recorte de pantalla]}\n"
              "cambios: {qwerty: {esc: mi.captura, tab: tab/juego}}\n"
              f"capas: {{juego: '{'___ ' * 42}'}}")
    assert t.capas["qwerty"][0].zmk == "&kp LG(LS(S))"
    assert "#define CAPA_JUEGO 4" in zmk.keymap(t)
    assert t.avisos == []


def test_avisos(ficha):
    assert any("leds" in a for a in ficha("leds: 0").avisos)
    assert any("vscode" in a for a in ficha("atajos: [vscode]").avisos)


def test_oled_conserva_alimentacion_al_apagar_leds(ficha):
    assert "ZMK_RGB_UNDERGLOW_EXT_POWER=n" in zmk.conf(ficha("pantalla: oled"))
    assert "ZMK_RGB_UNDERGLOW_EXT_POWER=y" in zmk.conf(ficha("pantalla: ninguna"))


def test_sin_leds_no_hay_opciones_de_leds(ficha):
    t = ficha("leds: 0")
    assert "RGB" not in zmk.conf(t) and "led_strip" not in zmk.keymap(t)


def test_wpm_solo_en_la_mitad_principal(ficha):
    t = ficha("pantalla: {tipo: oled, wpm: true}")
    assert "WPM" in zmk.conf_izquierda(t) and "WPM" not in zmk.conf(t)


@pytest.mark.parametrize("pantalla", PANTALLAS)
@pytest.mark.parametrize("base", ["es-latam", "en-us"])
def test_todas_las_pantallas_generan(ficha, tmp_path, pantalla, base):
    t = ficha(f"pantalla: {pantalla}\nleds: 0\ncliente: 'Ana & <Cía>'", base)
    crear(t, tmp_path / "guia.pdf")
    assert (tmp_path / "guia.pdf").read_bytes().startswith(b"%PDF")
    assert len(zmk.matriz([t])) == 3


def test_guia_ubica_los_simbolos_del_espanol(ficha):
    donde = dict(caracteres(ficha()))
    assert donde["ñ".upper()] and donde["@"].startswith("RAISE")
    assert donde["?"] == "LOWER, fila 1 izquierda, tecla 6, con Shift"
    assert set("¿¡[]{}\\|~^`@<>;:_´¨") <= set(donde)


def test_asistente(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(programa, "FICHAS", tmp_path / "teclados")
    monkeypatch.setattr(programa, "SALIDA", tmp_path / "salida")
    orden = ["nuevo", "ana", "--nombre", "Ana", "--idioma", "es-latam", "--pantalla", "oled", "--leds", "27", "--vscode", "si"]
    assert programa.main(orden) == 0
    assert (tmp_path / "salida/ana/config/corne.keymap").exists()
    assert (tmp_path / "salida/ana/guia-ana.pdf").exists()
    assert programa.main(orden) == 1  # no sobrescribe
    assert programa.main(["generar", "ana"]) == 0  # se puede repetir
    orden[1], orden[9] = "mala", "muchos"
    assert programa.main(orden) == 1
    assert not (tmp_path / "teclados/mala.yaml").exists()
    capsys.readouterr()
    assert programa.main(["matriz"]) == 0
    assert len(json.loads(capsys.readouterr().out)["include"]) == 3
