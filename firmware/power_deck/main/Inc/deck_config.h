#ifndef MAIN_DECK_CONFIG_H_
#define MAIN_DECK_CONFIG_H_

/* Coordinate simulation: 1 = board-only demo, 0 = original streams + coordinates. */
#ifndef COORD_SIM_ONLY
#define COORD_SIM_ONLY             1
#endif
#define COORD_SAMPLE_PERIOD_MS     200
#define COORD_SIM_DRONE_ID         1

/* Optional local Wi-Fi settings; this file is ignored by Git. */
#if __has_include("deck_config.local.h")
#include "deck_config.local.h"
#endif

/* Defaults for a fresh checkout. See README.md before flashing. */
#ifndef POWER_WIFI_SSID
#define POWER_WIFI_SSID "YOUR_WIFI_SSID"
#endif
#ifndef POWER_WIFI_PASSWORD
#define POWER_WIFI_PASSWORD "YOUR_WIFI_PASSWORD"
#endif

/* PC sends PDHELLO1/text to this port; stream data and text ACKs return to its source port. */
#define STREAM_DISCOVERY_PORT       5006
#define STREAM_PEER_LEASE_MS        5000
#define POWER_SAMPLE_PERIOD_MS     100
#define POWER_QUEUE_LENGTH         32
#define DEPTH_FRAME_COUNT          3
/* DPT format expected from Apollodeck; match its sender payload size. */
#define DEPTH_TEST_FORMAT          3U
/* Apollodeck (STM32N6) is SPI master and controls the clock and frame rate.
 * Match Apollodeck wiring: SCK=6, MOSI=7, active-low CS=4; MISO is unused.
 * No READY wire: the master is paced and the slave prequeues frame buffers. */
#define DEPTH_GPIO_SCK             6
#define DEPTH_GPIO_MOSI            7
#define DEPTH_GPIO_CS              4
#endif
