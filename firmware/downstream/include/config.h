// Downstream warning node configuration (ESP32 DevKit V1).
#pragma once

// ---------------------------------------------------------------- pins
#define PIN_WL3_SIG     34   // ADC1_CH6, input-only
#define PIN_WL3_PWR     25   // HIGH only while sampling
#define PIN_LED_RED     23
#define PIN_LED_YELLOW  22
#define PIN_LED_GREEN   21
#define PIN_SIREN       26   // -> 1 kOhm -> S8050 base (active buzzer on 5 V)
#define PIN_SERVO       18   // SG90 signal (own 5 V supply, common GND)
#define PIN_BTN_TEST    19   // to GND, INPUT_PULLUP
#define PIN_BTN_MANUAL  33   // to GND, INPUT_PULLUP
#define PIN_LED_ACK     2    // onboard blue LED on most DevKit V1 boards

// ---------------------------------------------------------------- WL3 arrival / local trigger
#define WL3_PERIOD_MS     50     // 20 Hz for good arrival timing
#define WL3_SETTLE_US     3000
#define WL3_WET_MV        600    // above this = water at the probe (set during calibration)
#define WL3_WET_SAMPLES   2      // consecutive wet samples required
#define WL3_REARM_DRY_MS  10000  // probe must be dry this long before it can trigger again

// ---------------------------------------------------------------- behaviour
#define LINK_FAILSAFE_MS  8000   // broker lost this long -> OFFLINE pattern (unless EVACUATE)
#define HEARTBEAT_MS      2000
#define SILENCE_MS        60000  // long-press TEST during EVACUATE mutes the siren this long (on-site only)
#define SELFTEST_MS       3000

// ---------------------------------------------------------------- servo flag
#define SERVO_DOWN_US     600    // pulse width for "flag down" (tune for your servo)
#define SERVO_UP_US       1500   // "flag up" (~90 degrees)
