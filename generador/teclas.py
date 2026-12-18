"""Traduce las palabras de la ficha (`space/lower`, `ctrl+s`, `ñ`) a ZMK."""
from dataclasses import dataclass
import difflib
import re

from .idiomas import IDIOMAS, con_shift


class ErrorFicha(Exception):
    """Error de la ficha, escrito para quien la edita."""


# nombre: (código ZMK, texto para la guía)
TECLAS = {
    "esc": ("ESC", "Esc"), "tab": ("TAB", "Tab"), "space": ("SPACE", "Espacio"),
    "enter": ("ENTER", "Enter"), "bksp": ("BACKSPACE", "Borrar"), "del": ("DEL", "Supr"),
    "ins": ("INSERT", "Insert"), "home": ("HOME", "Inicio"), "end": ("END", "Fin"),
    "pgup": ("PAGE_UP", "Re Pág"), "pgdn": ("PAGE_DOWN", "Av Pág"),
    "up": ("UP", "Arriba"), "down": ("DOWN", "Abajo"),
    "left": ("LEFT", "Izq"), "right": ("RIGHT", "Der"),
    "prtsc": ("PSCRN", "Impr Pant"), "menu": ("K_APPLICATION", "Menú"),
    "caps": ("CAPSLOCK", "Bloq Mayús"),
    "vol+": ("C_VOLUME_UP", "Vol +"), "vol-": ("C_VOLUME_DOWN", "Vol -"),
    "mute": ("C_MUTE", "Silencio"), "play": ("C_PLAY_PAUSE", "Play"),
    "next": ("C_NEXT", "Siguiente"), "prev": ("C_PREVIOUS", "Anterior"),
    **{f"f{n}": (f"F{n}", f"F{n}") for n in range(1, 25)},
}
# nombre: (código, función para combinar, texto)
MODIFICADORES = {
    "ctrl": ("LCTRL", "LC", "Ctrl"), "shift": ("LSHIFT", "LS", "Shift"),
    "alt": ("LALT", "LA", "Alt"), "win": ("LGUI", "LG", "Win"),
    "altgr": ("RALT", "RA", "AltGr"), "rctrl": ("RCTRL", "RC", "Ctrl der"),
    "rshift": ("RSHIFT", "RS", "Shift der"), "rwin": ("RGUI", "RG", "Win der"),
}
ACCIONES = {
    "___": ("&trans", ""), "xxx": ("&none", "—"),
    "led.on": ("&rgb_ug RGB_TOG", "LED on/off"), "led.efecto": ("&rgb_ug RGB_EFF", "LED efecto"),
    "led.color+": ("&rgb_ug RGB_HUI", "LED color +"), "led.color-": ("&rgb_ug RGB_HUD", "LED color -"),
    "led.sat+": ("&rgb_ug RGB_SAI", "LED satur. +"), "led.sat-": ("&rgb_ug RGB_SAD", "LED satur. -"),
    "led.brillo+": ("&rgb_ug RGB_BRI", "LED brillo +"), "led.brillo-": ("&rgb_ug RGB_BRD", "LED brillo -"),
    "led.vel+": ("&rgb_ug RGB_SPI", "LED veloc. +"), "led.vel-": ("&rgb_ug RGB_SPD", "LED veloc. -"),
    "bt.borrar": ("&bt BT_CLR", "BT borrar"),
    **{f"bt.{n}": (f"&bt BT_SEL {n - 1}", f"BT {n}") for n in range(1, 6)},
    **{f"bt.desconectar{n}": (f"&bt BT_DISC {n - 1}", f"BT descon. {n}") for n in range(1, 6)},
    "usb/bt": ("&out OUT_TOG", "USB / BT"),
    "reset": ("&sys_reset", "Reinicio"), "boot": ("&bootloader", "Cargar firmware"),
}


@dataclass
class Tecla:
    zmk: str
    texto: str
    shift: str = ""     # carácter con Shift
    mantener: str = ""  # función al mantener
    doble: str = ""     # función con doble toque


def nombre_capa(capa):
    return "CAPA_" + re.sub(r"\W", "_", capa).upper()


class Traductor:
    def __init__(self, idioma, capas, atajos):
        self.idioma, self.capas, self.atajos = idioma, list(capas), atajos
        self.caracteres = IDIOMAS[idioma]
        self.dobles = {}  # (zmk1, zmk2) -> nombre del comportamiento

    def traducir(self, palabra):
        simple = self._simple(palabra)
        if simple:
            return simple
        for separador, metodo in (("*", self._doble), ("/", self._mantener)):
            izquierda, _, derecha = palabra.partition(separador)
            if izquierda and derecha:
                return metodo(izquierda, derecha)
        raise ErrorFicha(f"no conozco la tecla «{palabra}»{self._sugerir(palabra)}")

    def _simple(self, palabra):
        p = palabra if palabra in self.caracteres else palabra.lower()
        if p in ACCIONES:
            return Tecla(*ACCIONES[p])
        if p in self.atajos:
            codigo, descripcion = self.atajos[p]
            return Tecla(f"&kp {codigo}", descripcion)
        if p.startswith(("capa:", "fijar:")):
            tipo, capa = p.split(":", 1)
            self._exigir_capa(capa)
            if tipo == "capa":
                return Tecla(f"&mo {nombre_capa(capa)}", capa.upper())
            return Tecla(f"&tog {nombre_capa(capa)}", f"Fijar {capa.upper()}")
        codigo = self._codigo(p)
        if codigo:
            return Tecla(f"&kp {codigo[0]}", codigo[1], con_shift(self.idioma, p) or "")
        return None

    def _codigo(self, p):
        """(código, texto) de una tecla o una combinación como ctrl+shift+s."""
        if p in self.caracteres:
            return self.caracteres[p], p.upper() if p.isalpha() else p
        if p in TECLAS:
            return TECLAS[p]
        if p in MODIFICADORES:
            codigo, _, texto = MODIFICADORES[p]
            return codigo, texto
        modificador, _, resto = p.partition("+")
        if modificador in MODIFICADORES and resto:
            dentro = self._codigo(resto)
            if dentro:
                _, funcion, texto = MODIFICADORES[modificador]
                return f"{funcion}({dentro[0]})", f"{texto}+{dentro[1]}"
        return None

    def _mantener(self, toque, mantener):
        tecla = self._simple(toque)
        if not tecla or not tecla.zmk.startswith("&kp "):
            raise ErrorFicha(f"«{toque}» no puede ir antes de «/»: debe ser una tecla normal"
                             + self._sugerir(toque))
        codigo = tecla.zmk.removeprefix("&kp ")
        mantener = mantener.lower()
        if mantener in MODIFICADORES:
            mod, _, tecla.mantener = MODIFICADORES[mantener]
            tecla.zmk = f"&mt {mod} {codigo}"
        else:
            self._exigir_capa(mantener)
            tecla.mantener = mantener.upper()
            tecla.zmk = f"&lt {nombre_capa(mantener)} {codigo}"
        return tecla

    def _doble(self, una, dos):
        primera, segunda = self.traducir(una), self.traducir(dos)
        clave = (primera.zmk, segunda.zmk)
        nombre = self.dobles.setdefault(clave, f"doble_{len(self.dobles) + 1}")
        return Tecla(f"&{nombre}", primera.texto, primera.shift, primera.mantener, segunda.texto)

    def _exigir_capa(self, capa):
        if capa not in self.capas:
            raise ErrorFicha(f"no existe la capa «{capa}» (hay: {', '.join(self.capas)})")

    def _sugerir(self, palabra):
        if palabra.startswith("vs.") and not any(a.startswith("vs.") for a in self.atajos):
            return "; agrega `atajos: [vscode]` a la ficha"
        conocidas = [*ACCIONES, *TECLAS, *MODIFICADORES, *self.atajos]
        parecidas = difflib.get_close_matches(palabra.lower(), conocidas, n=3)
        return f"; ¿quisiste decir {' o '.join(parecidas)}?" if parecidas else ""


def codigo_combinacion(idioma, combinacion):
    codigo = Traductor(idioma, [], {})._codigo(combinacion.lower())
    if not codigo:
        raise ErrorFicha(f"combinación no válida: «{combinacion}»")
    return codigo[0]
