#!/usr/bin/env python3
"""Set the electrical pin types of the easyeda2kicad symbols in hw/libs/lcsc/lcsc.kicad_sym.

easyeda2kicad writes almost every pin as 'unspecified', which makes KiCad's ERC pin matrix
useless (every connection is a warning and no 'power input not driven' check works).
This script only changes the electrical TYPE token of pins (plus hiding redundant pin names on a few
small symbols, see HIDE_PIN_NAMES); pin numbers, names and positions
(verified against the datasheets in Phase 2) are untouched. Idempotent.

Types follow the pin descriptions in the datasheets (parts/bom_master.csv datasheet_url):
  power_in  = supply/ground inputs; power_out = regulator outputs / internal-regulator pins
  that only take a decoupling cap; open_collector = open-drain outputs.
  Where a part has two pins on the same output net (TPS2121 OUT 1/8) only one is power_out,
  the other is passive (KiCad flags two power outputs on one net as an error).
  TPS2121 ST (open-drain status) is passive: the spec ties it to GND (unused), and an open-collector
  pin on the GND net (driven by PWR_FLAG) is an ERC error.
Rev B parts (datasheets read for the pin directions, Phase 3 v2):
  CH334F [WCH CH334/CH335 DS V2.91 table 1-3]: DMU/DPU/DMx/DPx USB = bidirectional; XI = I (input),
  XO = O (output); RESET#/CDP, OVCUR# = 5I (input); PWREN# = O (output); PSELF = I with internal pull-up
  (input); LED1-4 (LED3/SCL, LED4/SDA) = I/O (bidirectional); V5, VDD33 = P. VDD33 is "LDO output and
  3.3 V input": here it is fed from the external 3V3_HUB LDO (U17), so power_in. NC pins (2, 17) passive.
  TPS2552DBVR [TI SLVS841, same pinout as TPS2553]: IN/GND power_in, EN input (active low), FAULT open
  drain, ILIM passive (resistor), OUT power_out.
  SN74LVC1G17DCKR [TI SCES351 DCK pinout]: 1 NC (passive), 2 A input, 3 GND, 4 Y output (push-pull), 5 VCC.
  74LVC125APW [Nexperia 74LVC125A DS table 2]: nOE (1, 4, 10, 13) and nA (2, 5, 9, 12) inputs;
  nY (3, 6, 8, 11) 3-state data outputs (tri_state); GND 7, VCC 14 power_in.
  XL-B1615OGW LED and 2MD3T2B1M6RES toggle: passive.
"""
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
LIB = ROOT / "hw/libs/lcsc/lcsc.kicad_sym"

P, PO, I, O, B, OC, PS = "power_in", "power_out", "input", "output", "bidirectional", "open_collector", "passive"
TS = "tri_state"

TYPES = {
    # PCM2706C [DS pin functions]: VCCP/VCCL/VCCR/VDD are internal-regulator outputs (decoupling only);
    # FUNC0-2 are I2S outputs in FSEL=0 mode (typed bidirectional), FUNC3 is an input there (tied low)
    "PCM2706CPJTR": {"1": P, "2": PO, "3": I, "4": I, "5": B, "6": I, "7": I, "8": I, "9": I, "10": I,
                     "11": O, "12": I, "13": O, "14": O, "15": B, "16": I, "17": O, "18": B, "19": B,
                     "20": P, "21": PO, "22": B, "23": B, "24": P, "25": P, "26": P, "27": PO, "28": O,
                     "29": O, "30": PO, "31": P, "32": PS},
    # PCM5102A: VNEG and LDOO are charge-pump / LDO outputs (cap only)
    "PCM5102APWR": {"1": P, "2": PS, "3": P, "4": PS, "5": PO, "6": O, "7": O, "8": P, "9": P, "10": I,
                    "11": I, "12": I, "13": I, "14": I, "15": I, "16": I, "17": I, "18": PO, "19": P, "20": P},
    "OPA1622IDRCR": {"1": I, "2": P, "3": P, "4": P, "5": I, "6": I, "7": O, "8": I, "9": O, "10": I, "11": PS},
    "OPA1612AIDR": {"1": O, "2": I, "3": I, "4": P, "5": I, "6": I, "7": O, "8": P},
    "TPS2553DBVR": {"1": P, "2": P, "3": I, "4": OC, "5": PS, "6": PO},
    "TPS2121RUXR": {"1": PO, "2": P, "3": I, "4": I, "5": I, "6": I, "7": P, "8": PS, "9": PS, "10": PS,
                    "11": PS, "12": P},
    "LM27761DSGR": {"1": P, "2": P, "3": PO, "4": PO, "5": I, "6": I, "7": PS, "8": PS, "9": P},
    "TPS7A2042PDBVR": {"1": P, "2": P, "3": I, "4": PS, "5": PO},
    "TPS7A2033PDBVR": {"1": P, "2": P, "3": I, "4": PS, "5": PO},
    "TPS3808G01DRVR": {"1": P, "2": I, "3": PS, "4": I, "5": P, "6": OC, "7": P},
    "USBLC6-2SC6": {"1": PS, "2": P, "3": PS, "4": PS, "5": PS, "6": PS},
    "AO3400A": {"1": I, "2": PS, "3": PS},
    "CH334F": {"1": I, "2": PS, "3": O, "4": I, "5": B, "6": B, "7": B, "8": B, "9": B, "10": B, "11": B, "12": B,
               "13": B, "14": B, "15": B, "16": I, "17": PS, "18": I, "19": P, "20": P, "21": B, "22": B, "23": B,
               "24": O, "25": P},
    "TPS2552DBVR": {"1": P, "2": P, "3": I, "4": OC, "5": PS, "6": PO},
    "SN74LVC1G17DCKR": {"1": PS, "2": I, "3": P, "4": O, "5": P},
    "74LVC125APW,118": {"1": I, "2": I, "3": TS, "4": I, "5": I, "6": TS, "7": P, "8": TS, "9": I, "10": I,
                        "11": TS, "12": I, "13": I, "14": P},
}
# Cosmetic: hide pin NAMES (numbers stay visible) where the names only repeat the numbers or overlap
# inside a small body (pot, ferrite, USBLC6, crystal).
HIDE_PIN_NAMES = ["RK0971221Z0X", "BLM21PG221SN1D", "USBLC6-2SC6", "X322512MSB4SI", "XL-B1615OGW", "2MD3T2B1M6RES"]
ALL_PASSIVE = ["SMAJ6.0A_C19077525", "BLM21PG221SN1D", "X322512MSB4SI", "RK0971221Z0X", "XL-B1615OGW",
               "2MD3T2B1M6RES"]


def main():
    text = LIB.read_text()
    blocks = re.split(r'(\n  \(symbol ")', text)
    out = [blocks[0]]
    changed = 0
    for sep, body in zip(blocks[1::2], blocks[2::2]):
        name = body.split('"')[0]
        table = TYPES.get(name)

        def fix(m):
            nonlocal changed
            num = re.search(r'\(number "([^"]*)"', m.group(0))[1]
            if table is not None:
                new = table[num]
            elif name in ALL_PASSIVE:
                new = PS
            else:
                return m.group(0)
            if m.group(1) != new:
                changed += 1
            return m.group(0).replace(f"(pin {m.group(1)} ", f"(pin {new} ", 1)

        body = re.sub(r'\(pin (\w+) \w+.*?\(number "[^"]*"', fix, body, flags=re.S)
        if name in HIDE_PIN_NAMES and "(pin_names" not in body.split("(property")[0]:
            body = body.replace("\n    (in_bom yes)", "\n    (pin_names hide)\n    (in_bom yes)", 1)
            changed += 1
        out.append(sep + body)
    LIB.write_text("".join(out))
    print(f"lcsc_pin_types: {changed} pin types changed")


if __name__ == "__main__":
    main()
