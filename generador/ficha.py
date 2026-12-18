"""Lee y revisa la ficha de un teclado."""
from dataclasses import dataclass
from pathlib import Path
import difflib
import re

import yaml

from .idiomas import IDIOMAS
from .teclas import ErrorFicha, Traductor, codigo_combinacion, nombre_capa

AQUI = Path(__file__).parent
PLACAS = ("nice_nano_v2", "nice_nano")
PANTALLAS = ("ninguna", "oled", "nice_oled", "nice_view", "nice_view_gem")
EFECTOS = ("fijo", "respirar", "espectro", "remolino")  # en el orden de ZMK

PANTALLA = {"tipo": "oled", "porcentaje_bateria": True, "wpm": False}
LEDS = {"cantidad": 27, "brillo_max": 80, "color": 160, "efecto": "remolino", "encender_al_inicio": True}
AJUSTES = {"tiempo_mantener_ms": 200, "tiempo_doble_toque_ms": 200, "reposo_segundos": 60,
           "suspension_minutos": 15, "potencia_maxima": True}
CAMPOS = {"nombre", "cliente", "base", "idioma", "placa", "pantalla", "leds", "ajustes", "atajos",
          "atajos_propios", "cambios", "capas", "combinar"}


class _Cargador(yaml.SafeLoader):
    """SafeLoader que rechaza claves repetidas (YAML descartaría la primera)."""

    def construct_mapping(self, node, deep=False):
        vistas = set()
        for clave, _ in node.value:
            if clave.value in vistas:
                raise ErrorFicha(f"«{clave.value}» está repetido (línea {clave.start_mark.line + 1})")
            vistas.add(clave.value)
        return super().construct_mapping(node, deep)


@dataclass
class Teclado:
    id: str
    nombre: str
    cliente: str
    idioma: str
    placa: str
    pantalla: dict
    leds: dict
    ajustes: dict
    capas: dict      # nombre -> 42 Tecla
    combinar: list   # ([capas], capa)
    dobles: dict
    atajos: dict     # palabra -> (código, descripción, combinación)
    avisos: list


def leer_yaml(ruta):
    try:
        datos = yaml.load(Path(ruta).read_text(encoding="utf-8"), _Cargador)
    except yaml.YAMLError as e:
        raise ErrorFicha(f"el archivo no es YAML válido: {e}") from e
    if not isinstance(datos, dict):
        raise ErrorFicha("la ficha está vacía o no tiene campos")
    return datos


def _campos(donde, datos, permitidos):
    for campo in datos:
        if campo not in permitidos:
            cerca = difflib.get_close_matches(str(campo), list(permitidos), n=1)
            raise ErrorFicha(f"{donde}: no existe el campo «{campo}»"
                             + (f"; ¿quisiste decir {cerca[0]}?" if cerca else ""))


def _opciones(donde, valor, defecto, corto=None):
    """Admite `leds: 27` o `leds: {cantidad: 27, ...}`, y comprueba los tipos."""
    if valor is None:
        valor = {}
    if not isinstance(valor, dict):
        if not corto:
            raise ErrorFicha(f"{donde}: debe tener la forma «opción: valor»")
        valor = {corto: valor}
    _campos(donde, valor, defecto)
    for campo, v in valor.items():
        if type(v) is not type(defecto[campo]):
            esperado = {bool: "true o false", int: "un número entero", str: "un texto"}[type(defecto[campo])]
            raise ErrorFicha(f"{donde}.{campo}: debe ser {esperado}, no «{v}»")
    return {**defecto, **valor}


def _elegir(donde, valor, opciones):
    if valor not in opciones:
        raise ErrorFicha(f"{donde}: «{valor}» no es válido; opciones: {', '.join(opciones)}")
    return valor


def _rango(donde, valor, minimo, maximo):
    if not minimo <= valor <= maximo:
        raise ErrorFicha(f"{donde}: {valor} está fuera de rango ({minimo} a {maximo})")


def _mapa(donde, valor):
    if valor is None:
        return {}
    if not isinstance(valor, dict):
        raise ErrorFicha(f"{donde}: debe tener la forma «nombre: valor»")
    return valor


def disponibles(carpeta):
    return sorted(p.stem for p in (AQUI / carpeta).glob("*.yaml"))


def cargar(ruta):
    ruta = Path(ruta)
    f = leer_yaml(ruta)
    _campos("ficha", f, CAMPOS)
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", ruta.stem):
        raise ErrorFicha("el nombre del archivo solo puede tener minúsculas sin tilde, números, - y _")
    idioma = _elegir("idioma", f.get("idioma", "es-latam"), tuple(IDIOMAS))
    base = {}
    if f.get("base"):
        base = leer_yaml(AQUI / "bases" / f"{_elegir('base', f['base'], disponibles('bases'))}.yaml")

    capas, atajos = _leer_capas(f, base, idioma)
    traductor = Traductor(idioma, capas, {k: v[:2] for k, v in atajos.items()})
    teclas = {}
    for capa, palabras in capas.items():
        if len(palabras) != 42:
            raise ErrorFicha(f"capa {capa}: tiene {len(palabras)} teclas y el Corne necesita 42 "
                             "(3 filas de 12 y 6 pulgares)")
        teclas[capa] = []
        for i, palabra in enumerate(palabras):
            try:
                teclas[capa].append(traductor.traducir(palabra))
            except ErrorFicha as e:
                raise ErrorFicha(f"capa {capa}, {posicion(i)}: {e}") from e

    combinar = []
    for regla in f.get("combinar", base.get("combinar")) or []:
        if not isinstance(regla, dict) or set(regla) != {"si", "entonces"} or not isinstance(regla["si"], list):
            raise ErrorFicha("combinar: cada regla debe ser {si: [capa, capa], entonces: capa}")
        for capa in [*regla["si"], regla["entonces"]]:
            traductor._exigir_capa(capa)
        combinar.append((regla["si"], regla["entonces"]))

    pantalla = _opciones("pantalla", f.get("pantalla"), PANTALLA, "tipo")
    leds = _opciones("leds", f.get("leds"), LEDS, "cantidad")
    ajustes = _opciones("ajustes", f.get("ajustes"), AJUSTES)
    _revisar(pantalla, leds, ajustes)

    avisos = []
    if not leds["cantidad"] and any(t.zmk.startswith("&rgb_ug") for lista in teclas.values() for t in lista):
        avisos.append("hay teclas de LED pero `leds` es 0: esas teclas no harán nada")
    avisos += [f"a la capa «{c}» no se llega con ninguna tecla"
               for c in _inalcanzables(teclas, traductor.dobles, combinar)]

    nombre = str(f.get("nombre", "Corne"))
    if not re.fullmatch(r"[A-Za-z0-9 _-]{1,16}", nombre):
        raise ErrorFicha("nombre: máximo 16 letras sin tilde, números, espacios, - o _ (es el nombre Bluetooth)")
    return Teclado(ruta.stem, nombre, str(f.get("cliente", "")), idioma,
                   _elegir("placa", f.get("placa", "nice_nano_v2"), PLACAS), pantalla, leds, ajustes,
                   teclas, combinar, traductor.dobles, atajos, avisos)


def _leer_capas(f, base, idioma):
    """Junta las capas de la base, los paquetes de atajos y la ficha, y aplica `cambios`."""
    capas, atajos = dict(base.get("capas", {})), {}
    paquetes = f.get("atajos") or []
    if not isinstance(paquetes, list):
        raise ErrorFicha("atajos: debe ser una lista, por ejemplo [vscode]")
    for paquete in paquetes:
        p = leer_yaml(AQUI / "atajos" / f"{_elegir('atajos', paquete, disponibles('atajos'))}.yaml")
        for nombre, (combinacion, descripcion) in p["atajos"].items():
            # Los paquetes usan posiciones de teclado inglés, como los atajos por defecto de VS Code.
            atajos[f"{p['prefijo']}.{nombre}"] = (codigo_combinacion("en-us", combinacion), descripcion, combinacion)
        capas[paquete] = p["capa"]
    for nombre, valor in _mapa("atajos_propios", f.get("atajos_propios")).items():
        combinacion, descripcion = valor if isinstance(valor, list) and len(valor) == 2 else (valor, nombre)
        try:
            codigo = codigo_combinacion(idioma, str(combinacion))
        except ErrorFicha as e:
            raise ErrorFicha(f"atajos_propios.{nombre}: {e}") from e
        atajos[f"mi.{str(nombre).lower()}"] = (codigo, str(descripcion), str(combinacion))

    capas.update(_mapa("capas", f.get("capas")))
    if not capas:
        raise ErrorFicha(f"falta «base» ({', '.join(disponibles('bases'))}) o «capas»")
    if len(capas) > 32:
        raise ErrorFicha("ZMK admite 32 capas como máximo")
    for nombre in capas:
        if not re.fullmatch(r"[a-z][a-z0-9_]*", str(nombre)):
            raise ErrorFicha(f"capa «{nombre}»: usa solo minúsculas sin tilde, números y _")
    capas = {n: str(t).split() for n, t in capas.items()}

    for capa, cambios in _mapa("cambios", f.get("cambios")).items():
        if capa not in capas:
            raise ErrorFicha(f"cambios: no existe la capa «{capa}»")
        for viejo, nuevo in _mapa(f"cambios.{capa}", cambios).items():
            viejo, veces = str(viejo), capas[capa].count(str(viejo))
            if veces != 1:
                raise ErrorFicha(f"cambios.{capa}: «{viejo}» aparece {veces} veces en la capa; "
                                 "debe aparecer una sola vez")
            capas[capa][capas[capa].index(viejo)] = str(nuevo)
    return capas, atajos


def _revisar(pantalla, leds, ajustes):
    _elegir("pantalla.tipo", pantalla["tipo"], PANTALLAS)
    _elegir("leds.efecto", leds["efecto"], EFECTOS)
    _rango("leds.cantidad", leds["cantidad"], 0, 100)
    _rango("leds.brillo_max", leds["brillo_max"], 1, 100)
    _rango("leds.color", leds["color"], 0, 359)
    _rango("ajustes.tiempo_mantener_ms", ajustes["tiempo_mantener_ms"], 50, 1000)
    _rango("ajustes.tiempo_doble_toque_ms", ajustes["tiempo_doble_toque_ms"], 50, 1000)
    _rango("ajustes.reposo_segundos", ajustes["reposo_segundos"], 5, 3600)
    _rango("ajustes.suspension_minutos", ajustes["suspension_minutos"], 0, 1440)
    if 0 < ajustes["suspension_minutos"] * 60 <= ajustes["reposo_segundos"]:
        raise ErrorFicha("ajustes: la suspensión debe llegar después del reposo")
    if pantalla["tipo"].startswith("nice_view") and leds["cantidad"]:
        raise ErrorFicha("nice!view y los LEDs usan el mismo pin (P0.06) en el Corne: "
                         "pon `leds: 0` o usa otra pantalla")


def _inalcanzables(teclas, dobles, combinar):
    internos = {f"&{nombre}": " ".join(par) for par, nombre in dobles.items()}
    alcanzadas = {next(iter(teclas))}
    while True:
        texto = " ".join(internos.get(t.zmk, t.zmk) for c in alcanzadas for t in teclas[c]).split()
        nuevas = {c for c in teclas if nombre_capa(c) in texto}
        nuevas |= {destino for origen, destino in combinar if set(origen) <= alcanzadas}
        if nuevas <= alcanzadas:
            return [c for c in teclas if c not in alcanzadas]
        alcanzadas |= nuevas


def posicion(i):
    """Describe la posición 0-41 de una tecla."""
    if i >= 36:
        lado, n = ("izquierdo", i - 35) if i < 39 else ("derecho", i - 38)
        return f"pulgar {lado} {n}"
    fila, columna = divmod(i, 12)
    lado, n = ("izquierda", columna + 1) if columna < 6 else ("derecha", columna - 5)
    return f"fila {fila + 1} {lado}, tecla {n}"
