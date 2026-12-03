#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include "Inc/coord_protocol.h"
int main(void)
{
    char out[384], small[8];
    coord_sample_t s;
    for (unsigned i = 0; i < 10000; ++i) {
        coord_sim_sample(&s, i, (int64_t)i * 200);
        assert(fabs(hypot(s.x_m, s.y_m) - 2.0) < 1e-5);
        assert(s.z_m >= 1.1999 && s.z_m <= 1.8001);
        assert(coord_encode(out, sizeof out, &s, 42, 1) > 0);
        if (i < 101) puts(out);
    }
    coord_sim_sample(&s, UINT32_MAX, INT64_MAX);
    assert(coord_encode(out, sizeof out, &s, UINT32_MAX, UINT32_MAX) > 0);
    assert(coord_encode(small, sizeof small, &s, 1, 1) == -1);
    s.x_m = NAN;
    assert(coord_encode(out, sizeof out, &s, 1, 1) == -1);
    s.x_m = INFINITY;
    assert(coord_encode(out, sizeof out, &s, 1, 1) == -1);
    assert(coord_encode(NULL, 0, &s, 1, 1) == -1);
    assert(coord_encode(out, sizeof out, NULL, 1, 1) == -1);
    return 0;
}
