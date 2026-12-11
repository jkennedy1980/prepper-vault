# Frequency quick reference (US)

Common frequencies to know when the phones are down. Your programmed channel lists are in
[`chirp/`](chirp/), with readable tables (`.md`) next to each `.csv`.

> **Who may transmit where:**
> - **Amateur (ham) bands** need an amateur license. Technician is the first level: a 35-question
>   exam, with the question pool in [`reference/`](reference/).
> - **GMRS** needs an FCC GMRS license: no exam, one fee, and it covers the whole family. **FRS** and
>   **MURS** need no license, but you must use radios certified for those services.
> - Ham radios like the Baofeng BF-F8HP Pro and 5RM and the Quansheng UV-K6 are **not** certified for FRS, GMRS, MURS or marine,
>   so listen only there.
> - **In an emergency** threatening life or property, when normal channels aren't available, FCC rules
>   allow using any means of radio communication to call for help (47 CFR 97.403 for hams).
>
> Always **listen first**. A Baofeng can receive almost everything below.

## Amateur: calling and simplex (FM)

| Frequency (MHz) | Band | Use |
|---:|---|---|
| **146.520** | 2 m | **National simplex calling frequency.** Make contact here, then move off |
| 146.400–146.580, 147.420–147.570 | 2 m | Simplex (radio to radio, no repeater) |
| **446.000** | 70 cm | National simplex calling frequency |
| 223.500 | 1.25 m | National simplex calling frequency |
| 52.525 | 6 m | National simplex calling frequency |

**Repeaters (2 m):**
- 146.61–146.97 MHz use a **−0.6 MHz** offset.
- 147.00–147.39 MHz use **+0.6 MHz**.
- 145.1–145.5 MHz use **−0.6 MHz**.

**Repeaters (70 cm):** usually **±5 MHz** (US).

Most repeaters need a CTCSS tone to open; it's listed in the channel tables. If a local repeater is
down, try its output frequency as simplex, or 146.520.

## Weather: NOAA Weather Radio (receive only)

| Channel | MHz |
|---|---:|
| WX1 | 162.550 |
| WX2 | 162.400 |
| WX3 | 162.475 |
| WX4 | 162.425 |
| WX5 | 162.450 |
| WX6 | 162.500 |
| WX7 | 162.525 |

Scan all 7; usually one or two are strong where you are. Broadcasts run 24/7 with forecasts and
emergency alerts.

## FRS / GMRS (family radios, "walkie-talkies")

| Ch | MHz | | Ch | MHz | | Ch | MHz |
|---:|---:|---|---:|---:|---|---:|---:|
| 1 | 462.5625 | | 9 | 467.5875 | | 16 | 462.5750 |
| 2 | 462.5875 | | 10 | 467.6125 | | 17 | 462.6000 |
| 3 | 462.6125 | | 11 | 467.6375 | | 18 | 462.6250 |
| 4 | 462.6375 | | 12 | 467.6625 | | 19 | 462.6500 |
| 5 | 462.6625 | | 13 | 467.6875 | | 20 | 462.6750 |
| 6 | 462.6875 | | 14 | 467.7125 | | 21 | 462.7000 |
| 7 | 462.7125 | | 15 | 462.5500 | | 22 | 462.7250 |
| 8 | 467.5625 | | | | | | |

- **Channels 8–14:** FRS only, low power (0.5 W).
- **GMRS repeaters:** they listen 5 MHz higher (467.550–467.725 MHz) and transmit on 462.550–462.725 MHz.
- **Channel 20 (462.675) with tone 141.3:** widely used as an informal emergency and traveler-assistance channel.
- **Why these matter:** cheap bubble-pack radios use them, so many families and neighbors can be
  reached here even without a ham license.

## MURS (no license; 2 W max; certified radios)

| Ch | MHz | Note |
|---:|---:|---|
| 1 | 151.820 | narrow FM |
| 2 | 151.880 | narrow FM |
| 3 | 151.940 | narrow FM |
| 4 | 154.570 | "Blue Dot" |
| 5 | 154.600 | "Green Dot" |

## Marine VHF (listen)

| Ch | MHz | Use |
|---:|---:|---|
| **16** | 156.800 | Distress, safety and calling. Monitored by the Coast Guard |
| 9 | 156.450 | Boater calling |
| 22A | 157.100 | Coast Guard liaison (after contact on 16) |

## CB (27 MHz, needs a CB radio; Baofengs can't reach it)

| Ch | MHz | Use |
|---:|---:|---|
| **9** | 27.065 | Emergency and travelers' assistance |
| 19 | 27.185 | Highway / truckers (road conditions) |

## Making a call

- **Calling for help on a repeater or 146.520:** say "**Mayday**" (life in danger) or
  "**Priority** / **Emergency traffic**" three times, then who you are, where you are, what's wrong, and
  what you need. Listen for an answer, and repeat at intervals.
- **Ordinary call:** say your call sign. On a repeater: "[call sign] listening" or "monitoring".
- **Nets:** in disasters, local ARES/RACES groups run "nets" with a controller who takes turns.
  Listen first, and check in when invited. The San Diego ARES/RACES/SKYWARN repeaters are channels 2–13
  in `chirp/lajolla_bf-f8hp-pro.md`.

Source for the frequencies: FCC rules (47 CFR Parts 95 and 97), NOAA, and the ARRL band plan
([`reference/ARRL-US-band-chart.pdf`](reference/ARRL-US-band-chart.pdf)). Repeater details change, so
check RepeaterBook (repeaterbook.com) while you have internet, and update the CHIRP lists.
