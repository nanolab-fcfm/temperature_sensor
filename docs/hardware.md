# Hardware

The temperature sensor is implemented as a custom PCB designed in KiCad, located at `hw/temperature_sensor.kicad_sch` (schematic), `hw/temperature_sensor.kicad_pcb` (layout), and `hw/temperature_sensor.kicad_pro` (project file). Custom footprints for the ESP8266 module and temperature sensor breakout are defined in `hw/temperature_sensor_footprints.pretty/`.

## Interactive 3D model

Drag to rotate, scroll to zoom, right-drag to pan. This model is exported
directly from the KiCad board (`hw/temperature_sensor.kicad_pcb`) with
`kicad-cli`.

<model-viewer
  src="../assets/3d/temperature_sensor.glb"
  alt="Interactive 3D model of the Temperature Sensor PCB with components"
  camera-controls
  camera-orbit="20deg 45deg 80%"
  auto-rotate
  touch-action="pan-y"
  environment-image="neutral"
  tone-mapping="neutral"
  exposure="0.95"
  shadow-intensity="1"
  shadow-softness="0.8"
  style="width: 100%; height: 520px; border-radius: 8px; background: radial-gradient(circle at 50% 35%, #2b313a 0%, #14161a 100%);">
</model-viewer>

!!! note "About the model"
    The board is shown fully assembled, with the **Wemos D1 mini** (ESP8266) and the **Adafruit MAX31865** breakout plugged in.
    A generic **3-wire Pt100** probe is connected to the breakout: the two red leads, which are joined at the sensor, go to `F+` and `RTD+`, and the white lead goes to `RTD-`. The DS18B20 plugs into the 3-pin right-angle header `U103`; the probe itself is not drawn.
    The module models live in `hw/3d/` and are assigned to the custom
    footprints, so they also appear in KiCad's own 3D viewer. They are generated
    by `tools/module_models.py`, from the manufacturers' published layouts and KiCad's component
    library. The D1 mini is drawn as the common version with a
    shielded ESP-12F module on top and the USB-C port underneath, plugged into female sockets.

    Regenerate the viewer file after a board change with KiCad 10 (which keeps the
    component colours; `kicad-cli` is inside the KiCad application on macOS):

    ```bash
    kicad-cli pcb export glb -f --subst-models --include-tracks --include-zones \
      -D KICAD9_3DMODEL_DIR=/path/to/kicad/3dmodels \
      -o docs/assets/3d/temperature_sensor.glb hw/temperature_sensor.kicad_pcb
    ```

## Board files & components

**Fabrication files** are provided in `hw/fab/` in standard Gerber format:

- `temperature_sensor-F_Cu.gbr` – Front copper layer
- `temperature_sensor-B_Cu.gbr` – Back copper layer
- `temperature_sensor-Edge_Cuts.gbr` – Board outline
- `temperature_sensor-PTH.drl` – Plated through-hole drill file
- `temperature_sensor-NPTH.drl` – Non-plated through-hole drill file
- `temperature_sensor-PTH-drl_map.gbr` – PTH legend
- `temperature_sensor-NPTH-drl_map.gbr` – NPTH legend
- `temperature_sensor-job.gbrjob` – Gerber job file for PCB manufacturers

**Components required:**

- **ESP8266** microcontroller board (e.g., NodeMCU, Wemos D1)
- **MAX31865 RTD-to-Digital Converter** breakout module (for PT100 sensor)
- **PT100 RTD sensor** (3-wire; the breakout's jumpers must be set for 3 wires, see [Firmware](firmware.md))
- **Dallas DS18B20** temperature sensor or module
- **SPI interconnect** for MAX31865 (MISO, MOSI, SCK, CS)
- **OneWire bus** connection for DS18B20
- **4.7 kΩ pull-up resistor** on DS18B20 data line
- **USB-to-Serial converter** (e.g., FTDI, CH340G) for programming and serial communication

**Wiring:**

| ESP8266 Pin | Signal | Component |
| --- | --- | --- |
| GPIO15 (D2) | CS | MAX31865 chip select |
| GPIO13 | MOSI | MAX31865 data in |
| GPIO12 | MISO | MAX31865 data out |
| GPIO14 | SCK | MAX31865 clock |
| GPIO2 (D4) | OneWire Data | DS18B20 data line |
| 3.3V | Power | Both MAX31865 and DS18B20 modules |
| GND | Ground | Both modules |

Refer to the KiCad files and gerber drawings for PCB layout details. The design is ready for standard JLCPCB, PCBWay, or Oshpark fabrication.
