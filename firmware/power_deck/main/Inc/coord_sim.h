/* SPDX-License-Identifier: CC0-1.0 */
#ifndef COORD_SIM_H
#define COORD_SIM_H
#include <stdbool.h>
/* Call once after wifi_sta_start. true: also start shared UDP discovery. */
void coord_sim_start(bool start_discovery);
#endif
