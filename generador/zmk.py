"""Escribe los archivos de configuración de ZMK."""
from .ficha import EFECTOS
from .teclas import nombre_capa

VERSION_ZMK = "v0.3"
# Cada pantalla: shields extra y módulo externo (cuenta, repositorio, revisión fija).
PANTALLAS = {
    "ninguna": ([], None),
    "oled": ([], None),
    "nice_oled": (["nice_oled"], ("mctechnology17", "zmk-nice-oled", "84a98807fd97f8930859d1eb633966aaec17b72a")),
    "nice_view": (["nice_view_adapter", "nice_view"], None),
    "nice_view_gem": (["nice_view_adapter", "nice_view_gem"], ("M165437", "nice-view-gem", "v0.3.0")),
}


def shield(t, lado):
    return " ".join([f"corne_{lado}", *PANTALLAS[t.pantalla["tipo"]][0]])


def keymap(t):
    s = [f"// Generado desde teclados/{t.id}.yaml. No lo edites: cambia la ficha.",
         "#include <behaviors.dtsi>"]
    s += [f"#include <dt-bindings/zmk/{x}.h>" for x in ("keys", "bt", "rgb", "outputs")]
    s += [""] + [f"#define {nombre_capa(c)} {i}" for i, c in enumerate(t.capas)]
    ms = t.ajustes["tiempo_mantener_ms"]
    s += ["", f"&lt {{ tapping-term-ms = <{ms}>; }};", f"&mt {{ tapping-term-ms = <{ms}>; }};"]
    if t.leds["cantidad"]:
        s += [f"&led_strip {{ chain-length = <{t.leds['cantidad']}>; }};"]
    s += ["", "/ {"]
    if t.dobles:
        s += ["    behaviors {"]
        for (una, dos), nombre in t.dobles.items():
            s += [f"        {nombre}: {nombre} {{",
                  '            compatible = "zmk,behavior-tap-dance";',
                  "            #binding-cells = <0>;",
                  f"            tapping-term-ms = <{t.ajustes['tiempo_doble_toque_ms']}>;",
                  f"            bindings = <{una}>, <{dos}>;",
                  "        };"]
        s += ["    };", ""]
    if t.combinar:
        s += ["    conditional_layers {", '        compatible = "zmk,conditional-layers";']
        for i, (si, entonces) in enumerate(t.combinar):
            s += [f"        combinar_{i} {{",
                  f"            if-layers = <{' '.join(map(nombre_capa, si))}>;",
                  f"            then-layer = <{nombre_capa(entonces)}>;",
                  "        };"]
        s += ["    };", ""]
    s += ["    keymap {", '        compatible = "zmk,keymap";']
    for capa, teclas in t.capas.items():
        z = [k.zmk for k in teclas]
        ancho = max(map(len, z)) + 2
        s += ["", f"        {nombre_capa(capa).lower()} {{",
              f'            display-name = "{capa.upper()}";', "            bindings = <"]
        for a, b in ((0, 12), (12, 24), (24, 36), (36, 42)):
            s.append("                " + "".join(x.ljust(ancho) for x in z[a:b]).rstrip())
        s += ["            >;", "        };"]
    return "\n".join(s + ["    };", "};", ""])


def conf(t):
    """Opciones para las dos mitades."""
    def si_no(b):
        return "y" if b else "n"

    a, tipo = t.ajustes, t.pantalla["tipo"]
    o = {"ZMK_KEYBOARD_NAME": f'"{t.nombre}"',
         "ZMK_IDLE_TIMEOUT": a["reposo_segundos"] * 1000,
         "ZMK_SLEEP": si_no(a["suspension_minutos"])}
    if a["suspension_minutos"]:
        o["ZMK_IDLE_SLEEP_TIMEOUT"] = a["suspension_minutos"] * 60000
    if a["potencia_maxima"]:
        o["BT_CTLR_TX_PWR_PLUS_8"] = "y"
    o["ZMK_DISPLAY"] = si_no(tipo != "ninguna")
    if tipo == "oled":
        o["ZMK_WIDGET_BATTERY_STATUS_SHOW_PERCENTAGE"] = si_no(t.pantalla["porcentaje_bateria"])
    if t.leds["cantidad"]:
        o |= {"ZMK_RGB_UNDERGLOW": "y", "WS2812_STRIP": "y",
              # Si los LEDs controlaran la alimentación externa, al apagarse apagarían también la OLED.
              "ZMK_RGB_UNDERGLOW_EXT_POWER": si_no(tipo == "ninguna"),
              "ZMK_RGB_UNDERGLOW_ON_START": si_no(t.leds["encender_al_inicio"]),
              "ZMK_RGB_UNDERGLOW_AUTO_OFF_IDLE": "y",
              "ZMK_RGB_UNDERGLOW_BRT_MAX": t.leds["brillo_max"],
              "ZMK_RGB_UNDERGLOW_BRT_START": t.leds["brillo_max"],
              "ZMK_RGB_UNDERGLOW_HUE_START": t.leds["color"],
              "ZMK_RGB_UNDERGLOW_EFF_START": EFECTOS.index(t.leds["efecto"])}
    return _conf(t, o)


def conf_izquierda(t):
    """Opciones que ZMK solo admite en la mitad principal."""
    wpm = t.pantalla["tipo"] == "oled" and t.pantalla["wpm"]
    return _conf(t, {"ZMK_WIDGET_WPM_STATUS": "y"} if wpm else {})


def _conf(t, opciones):
    return "\n".join([f"# Generado desde teclados/{t.id}.yaml",
                      *(f"CONFIG_{k}={v}" for k, v in opciones.items()), ""])


def west(t):
    modulo = PANTALLAS[t.pantalla["tipo"]][1]
    remotos, proyectos = "", ""
    if modulo:
        cuenta, repo, revision = modulo
        remotos = f"    - name: pantalla\n      url-base: https://github.com/{cuenta}\n"
        proyectos = f"    - name: {repo}\n      remote: pantalla\n      revision: {revision}\n"
    return ("manifest:\n  remotes:\n    - name: zmkfirmware\n      url-base: https://github.com/zmkfirmware\n"
            f"{remotos}  projects:\n    - name: zmk\n      remote: zmkfirmware\n      revision: {VERSION_ZMK}\n"
            f"      import: app/west.yml\n{proyectos}  self:\n    path: config\n")


def archivos(t):
    return {"corne.keymap": keymap(t), "corne.conf": conf(t), "corne_left.conf": conf_izquierda(t), "west.yml": west(t)}


def matriz(teclados):
    filas = [{"teclado": t.id, "placa": t.placa, "parte": lado, "shield": shield(t, lado)}
             for t in teclados for lado in ("left", "right")]
    # Firmware que borra los emparejamientos; basta uno por tipo de placa.
    for placa, t in {t.placa: t for t in teclados}.items():
        filas.append({"teclado": t.id, "placa": placa, "parte": f"reset-{placa}", "shield": "settings_reset"})
    return filas
