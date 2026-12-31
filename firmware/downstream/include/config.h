// Downstream warning node configuration (second Maker Feather AIoT S3).
#pragma once

// ---------------------------------------------------------------- pins
#define PIN_WL3_SIG     10   // A0, ADC1_CH9 (ADC2 is unreliable while Wi-Fi is on)
#define PIN_WL3_PWR     9    // A1,  // HIGH only while sampling
#define PIN_LED_RED     15   // header label TX
#define PIN_LED_YELLOW  16   // header label RX
#define PIN_LED_GREEN   18   // header label MI
#define PIN_SIREN       21   // -> 1 kOhm -> S9013 base (active buzzer on 5 V)
#define PIN_SERVO       17   // header label SCK. SG90 signal (own 5 V supply, common GND)
#define PIN_BTN_TEST    3    // onboard user button (#3), active LOW
#define PIN_BTN_MANUAL  14   // to GND, INPUT_PULLUP
#define PIN_LED_ACK     2    // onboard status LED (powered from the VP rail)
#define PIN_VP_EN       11   // onboard peripheral rail enable, must be HIGH for the status LED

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
