/* SPDX-License-Identifier: CC0-1.0 */
#ifndef COORD_PROTOCOL_H
#define COORD_PROTOCOL_H
#include <stddef.h>
#include <stdint.h>
typedef struct {
    uint32_t sequence;
    int64_t timestamp_ms;
    float x_m, y_m, z_m;
} coord_sample_t;
/* Local ENU metres, 20-second circle, radius 2 m, altitude 1.5 +/- 0.3 m. */
void coord_sim_sample(coord_sample_t *out, uint32_t sequence, int64_t timestamp_ms);
/* Returns byte count without NUL; -1 for invalid sample or insufficient space. */
int coord_encode(char *out, size_t capacity, const coord_sample_t *sample,
                 uint32_t session, uint32_t drone_id);
#endif
