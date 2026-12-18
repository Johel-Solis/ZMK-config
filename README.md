# Generador de configuraciones Corne (ZMK)

Cada teclado es una ficha en `teclados/`. El generador crea a partir de ella las teclas, los ajustes,
la pantalla, los atajos y la guía PDF del cliente. GitHub Actions compila los `.uf2`.

## Crear un teclado

1. Abre `CREAR-TECLADO.cmd` y responde las preguntas. Crea `teclados/<nombre>.yaml` y genera `salida/<nombre>/`.
2. Ajusta la ficha si hace falta y vuelve a generar con `CREAR-TECLADO.cmd generar`.
3. Sube los cambios a GitHub. En **Actions** quedan los firmware (`left`, `right` y `reset`) y las guías.

`salida/` no se guarda en git: siempre se puede volver a generar.

## La ficha

```yaml
nombre: Corne Ana         # nombre Bluetooth, máximo 16 caracteres
cliente: Ana              # opcional, aparece en la guía
idioma: es-latam          # es-latam | en-us; debe coincidir con el idioma del PC
base: es-latam            # distribución de partida: es-latam | en-us
placa: nice_nano_v2       # nice_nano_v2 | nice_nano
pantalla: oled            # ninguna | oled | nice_oled | nice_view | nice_view_gem
leds: 27                  # por mitad; 0 si no tiene

atajos: [vscode]          # añade la capa vscode
atajos_propios:
  captura: [win+shift+s, Recorte de pantalla]

cambios:                  # sustituye teclas sueltas de una capa
  qwerty:
    tab: tab/vscode
    del: mi.captura
```

También puedes redefinir o añadir capas completas en `capas:`, con 3 filas de 12 teclas y una de 6 pulgares.
Mira [generador/bases/es-latam.yaml](generador/bases/es-latam.yaml) como ejemplo.

### Opciones ampliadas

```yaml
pantalla: {tipo: oled, porcentaje_bateria: true, wpm: false}
leds: {cantidad: 27, brillo_max: 80, color: 160, efecto: remolino, encender_al_inicio: true}
ajustes:
  tiempo_mantener_ms: 200
  tiempo_doble_toque_ms: 200
  reposo_segundos: 60         # apaga LEDs y OLED
  suspension_minutos: 15      # 0 = nunca
  potencia_maxima: true       # más alcance Bluetooth, más consumo
```

Efectos: `fijo`, `respirar`, `espectro`, `remolino`. `porcentaje_bateria` y `wpm` solo se aplican a `oled`.

## Cómo se escriben las teclas

| Escribes | Resultado |
|---|---|
| `a` `ñ` `@` `{` | Ese carácter, según el idioma |
| `esc` `tab` `space` `enter` `bksp` `del` `f1`… | Teclas especiales |
| `ctrl+shift+s` | Combinación |
| `space/lower` | Espacio al tocar, capa LOWER al mantener |
| `home/win` | Inicio al tocar, Windows al mantener |
| `shift*caps` | Shift con un toque, Bloq Mayús con dos |
| `capa:raise` / `fijar:raise` | Capa mientras se mantiene / activar y desactivar |
| `vs.save` / `mi.captura` | Atajo de un paquete / atajo propio |
| `led.on` `led.efecto` `led.brillo+` `led.color+`… | LEDs |
| `bt.1`…`bt.5` `bt.borrar` `usb/bt` | Bluetooth |
| `___` / `xxx` | Igual que la capa anterior / sin función |

La lista completa está en [generador/teclas.py](generador/teclas.py).

## Límites

- Solo Corne de 42 teclas, inalámbrico, con nice!nano. No genera QMK.
- nice!view y los LEDs no pueden ir juntos: comparten el pin P0.06.
- Los atajos de VS Code con símbolos usan la posición del teclado inglés. Con el PC en español hay que
  comprobarlos; si alguno falla, cámbialo con `atajos_propios`.
- `nice_oled` y `nice_view_gem` son módulos de terceros, fijados a una versión concreta en `generador/zmk.py`.

Los archivos `config/` y `build.yaml` son la configuración anterior, hecha a mano. Ya no se compilan.
