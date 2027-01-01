// Upstream node configuration: pins + detection thresholds.
// Thresholds are MODEL-SCALE starting values; set the real ones from calibration runs
// (docs/calibration.md), then freeze them before the validation runs.
#pragma once

// ---------------------------------------------------------------- pins (Maker Feather AIoT S3)
#define PIN_WL1_SIG   4    // ADC1_CH3  lower water-level strip
#define PIN_WL1_PWR   17   // sensor power, HIGH only while sampling
#define PIN_WL2_SIG   5    // ADC1_CH4  upper strip (mounted WL2_OFFSET_CM higher)
#define PIN_WL2_PWR   18
#define PIN_RAIN_SIG  6    // ADC1_CH5  raindrop module AO
#define PIN_RAIN_PWR  8
#define PIN_I2C_SDA   42   // DS3231
#define PIN_I2C_SCL   41
#define PIN_VP_EN     11   // onboard peripheral power rail enable
#define PIN_RGB       46   // onboard RGB LED
#define PIN_BUZZER    12   // onboard buzzer (has a mute switch)
#define PIN_BUTTON    3    // onboard user button (active LOW)
#define PIN_VBAT      13   // onboard supply monitor: reads VIN = USB or battery, whichever is higher
#define VBAT_DIVIDER  0.6f // V_ADC = 0.6 x VIN (Cytron datasheet, table 1)

// ---------------------------------------------------------------- sampling
#define SAMPLE_PERIOD_MS   100   // 10 Hz
#define SENSOR_SETTLE_MS   5     // after powering the strips, before reading
#define ADC_AVG_N          20    // readings averaged per sample, 1 ms apart (20 ms = one 50 Hz mains cycle)
#define MEDIAN_N           5     // try 3 vs 5 during calibration
#define WINDOW_N           10    // slope window: 10 x 100 ms = 1.0 s (try 5 / 10 / 15)

// ---------------------------------------------------------------- surge rule
#define R_EVAC_CMS         1.0f  // rise rate for EVACUATE
#define DELTA_MIN_CM       1.0f  // level must also have risen this much inside the window
#define R_CONFIRM_CMS      0.3f  // WL2 counts as "rising" above this
#define CONFIRM_WINDOW_MS  1500  // WL2 must confirm within this time of the WL1 candidate
#define OVERRIDE_FACTOR    2.0f  // rise >= 2 x R_EVAC skips WL2 confirmation
#define WL2_OFFSET_CM      3.0f  // WL2 bottom edge above WL1 bottom edge
#define WL1_FULL_CM        3.8f  // WL1 reading treated as "full"
#define WL_WET_CM          0.4f  // below this a strip counts as dry (a damp strip can read about 0.3)
#define WL1_MIN_FOR_WL2_CM 1.5f  // WL2 only adds to the level when WL1 is at least this deep
#define SURGE_COOLDOWN_MS  60000 // one surge event per minute max

// ---------------------------------------------------------------- WATCH rule (sent as local_state in telemetry)
#define RAIN_WET_PCT       40    // raindrop wetness % counted as rain
#define RAIN_MIN_MS        10000 // rain must last this long
#define R_WATCH_CMS        0.2f  // slow rise
#define R_WATCH_HOLD_MS    3000  // ... sustained this long
#define L_WATCH_CM         3.0f  // or level above this
#define WATCH_HOLD_MS      30000 // keep reporting WATCH this long after the last trigger

// ---------------------------------------------------------------- reporting
#define TELEMETRY_MS       1000  // normal telemetry period
#define TELEMETRY_FAST_MS  200   // during/after a surge
#define FAST_MODE_MS       30000
#define HEARTBEAT_MS       2000
#define OFFLINE_BUFFER_N   300   // RAM ring buffer of telemetry while offline (~5 min at 1 Hz)

// ---------------------------------------------------------------- sensor fault checks
#define ADC_RAIL_MV        3100  // a reading above this means a short / wrong wiring
#define FAULT_ORDER_MS     5000  // WL2 wet while WL1 dry for this long = wiring/mounting fault
