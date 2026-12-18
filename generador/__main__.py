"""Uso: python -m generador nuevo | generar [fichas] | matriz"""
import argparse
import json
from pathlib import Path
import sys

from . import zmk
from .ficha import AQUI, PANTALLAS, cargar, disponibles
from .teclas import ErrorFicha

RAIZ = AQUI.parent
FICHAS, SALIDA = RAIZ / "teclados", RAIZ / "salida"


def _leer(rutas):
    rutas = ([Path(r) if str(r).endswith(".yaml") else FICHAS / f"{r}.yaml" for r in rutas]
             or sorted(FICHAS.glob("*.yaml")))
    if not rutas:
        raise ErrorFicha("no hay fichas en teclados/; crea una con «nuevo»")
    teclados, errores = [], []
    for ruta in rutas:
        try:
            teclados.append(cargar(ruta))
        except FileNotFoundError:
            errores.append(f"no encuentro {ruta}")
        except ErrorFicha as e:
            errores.append(f"{ruta.name}: {e}")
    if errores:
        raise ErrorFicha("\n".join(errores))
    return teclados


def generar(rutas, guia=True):
    for t in _leer(rutas):
        config = SALIDA / t.id / "config"
        config.mkdir(parents=True, exist_ok=True)  # sin borrarla: OneDrive puede tenerla bloqueada
        for nombre, texto in zmk.archivos(t).items():
            (config / nombre).write_text(texto, encoding="utf-8", newline="\n")
        if guia:
            from .guia import crear
            crear(t, config.parent / f"guia-{t.id}.pdf")
        print(f"Listo: salida/{t.id}")
        for aviso in t.avisos:
            print(f"  Aviso: {aviso}")


def nuevo(a):
    def pedir(valor, pregunta, defecto, opciones=None):
        while valor is None or (opciones and valor not in opciones):
            if valor is not None:
                print(f"  «{valor}» no es válido.")
            extra = f" ({' / '.join(opciones)})" if opciones else ""
            valor = input(f"{pregunta}{extra} [{defecto}]: ").strip() or defecto
        return valor

    archivo = pedir(a.archivo, "Nombre del archivo, sin espacios", "corne-nuevo")
    ruta = FICHAS / f"{archivo}.yaml"
    if ruta.exists():
        raise ErrorFicha(f"ya existe {ruta.name}; elige otro nombre")
    nombre = pedir(a.nombre, "Nombre Bluetooth", "Corne")
    idioma = pedir(a.idioma, "Idioma", "es-latam", disponibles("bases"))
    pantalla = pedir(a.pantalla, "Pantalla", "oled", PANTALLAS)
    # La nice!view ocupa el pin de los LEDs.
    leds = "0" if pantalla.startswith("nice_view") else pedir(a.leds, "LEDs por mitad (0 si no tiene)", "27")
    vscode = pedir(a.vscode, "¿Capa de atajos de VS Code?", "no", ("si", "no"))
    texto = (f"nombre: {json.dumps(nombre, ensure_ascii=False)}\nidioma: {idioma}\nbase: {idioma}\n"
             f"placa: nice_nano_v2\npantalla: {pantalla}\nleds: {leds}\n")
    if vscode == "si":
        texto += "\natajos: [vscode]\ncambios:\n  qwerty:\n    tab: tab/vscode   # mantener Tab abre la capa VSCODE\n"
    FICHAS.mkdir(exist_ok=True)
    ruta.write_text(texto, encoding="utf-8", newline="\n")
    try:
        cargar(ruta)
    except ErrorFicha:
        ruta.unlink()  # acabamos de crearla y no sirve
        raise
    print(f"Ficha creada: teclados/{ruta.name}")
    generar([ruta])


def main(argv=None):
    for flujo in (sys.stdout, sys.stderr):
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="generador", description="Configuraciones ZMK para Corne")
    sub = p.add_subparsers(dest="orden", required=True)
    n = sub.add_parser("nuevo", help="crear una ficha respondiendo preguntas")
    n.add_argument("archivo", nargs="?")
    for opcion in ("nombre", "idioma", "pantalla", "leds", "vscode"):
        n.add_argument(f"--{opcion}")
    g = sub.add_parser("generar", help="generar configuración y guía (todas las fichas si no indicas ninguna)")
    g.add_argument("fichas", nargs="*")
    g.add_argument("--sin-guia", action="store_true")
    sub.add_parser("matriz", help="lista de compilaciones para GitHub Actions")
    a = p.parse_args(argv)
    try:
        if a.orden == "nuevo":
            nuevo(a)
        elif a.orden == "generar":
            generar(a.fichas, not a.sin_guia)
        else:
            print(json.dumps({"include": zmk.matriz(_leer([]))}))
    except ErrorFicha as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
