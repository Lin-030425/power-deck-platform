/* SPDX-License-Identifier: CC0-1.0 */
#include <inttypes.h>
#include <math.h>
#include <stdio.h>
#include "Inc/coord_protocol.h"
void coord_sim_sample(coord_sample_t *out, uint32_t sequence, int64_t timestamp_ms)
{
    const double phase = (double)(timestamp_ms % 20000) * (6.283185307179586 / 20000.0);
    *out = (coord_sample_t){
        .sequence = sequence, .timestamp_ms = timestamp_ms,
        .x_m = (float)(2.0 * cos(phase)),
        .y_m = (float)(2.0 * sin(phase)),
        .z_m = (float)(1.5 + 0.3 * sin(phase)),
    };
}
int coord_encode(char *out, size_t capacity, const coord_sample_t *s,
                 uint32_t session, uint32_t drone_id)
{
    if (!out || !capacity || !s || s->timestamp_ms < 0 ||
        !isfinite(s->x_m) || !isfinite(s->y_m) || !isfinite(s->z_m)) return -1;
    int n = snprintf(out, capacity,
        "{\"type\":\"position\",\"version\":1,\"simulated\":true,"
        "\"frame\":\"LOCAL_ENU\",\"units\":\"m\",\"drone_id\":%" PRIu32
        ",\"session\":%" PRIu32 ",\"seq\":%" PRIu32 ",\"timestamp_ms\":%" PRId64
        ",\"x_m\":%.3f,\"y_m\":%.3f,\"z_m\":%.3f}",
        drone_id, session, s->sequence, s->timestamp_ms,
        (double)s->x_m, (double)s->y_m, (double)s->z_m);
    return n < 0 || (size_t)n >= capacity ? -1 : n;
}
