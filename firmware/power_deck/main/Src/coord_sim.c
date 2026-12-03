/* SPDX-License-Identifier: CC0-1.0 */
#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <inttypes.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_log.h"
#include "esp_random.h"
#include "esp_timer.h"
#include "lwip/inet.h"
#include "lwip/sockets.h"
#include "Inc/coord_sim.h"
#include "Inc/coord_protocol.h"
#include "Inc/deck_config.h"
#include "Inc/net_rx.h"
#include "Inc/wifi_sta.h"
_Static_assert(COORD_SAMPLE_PERIOD_MS > 0, "period must be positive");
static const char *TAG = "coord_sim";
static int open_tx(void)
{
    int fd = socket(AF_INET, SOCK_DGRAM, IPPROTO_IP);
    if (fd < 0) return -1;
    if (fcntl(fd, F_SETFL, O_NONBLOCK) < 0) { close(fd); return -1; }
    return fd;
}
static void coord_task(void *arg)
{
    (void)arg;
    const uint32_t session = esp_random();
    uint32_t seq = 0, sent = 0, skipped = 0, errors = 0;
    int fd = -1;
    int64_t retry_ms = 0, log_ms = 0;
    TickType_t due = xTaskGetTickCount();
    const TickType_t period = pdMS_TO_TICKS(COORD_SAMPLE_PERIOD_MS);
    configASSERT(period > 0);
    ESP_LOGI(TAG, "SIMULATED position period=%u ms session=%" PRIu32,
             (unsigned)COORD_SAMPLE_PERIOD_MS, session);
    for (;;) {
        int64_t now = esp_timer_get_time() / 1000;
        coord_sample_t sample;
        coord_sim_sample(&sample, seq++, now);
        net_rx_status_t rx;
        net_rx_get_status(&rx);
        bool connected = wifi_sta_connected();
        if (!connected || !rx.have_peer) {
            ++skipped; /* Never replay stale positions after reconnect. */
            if (!connected && fd >= 0) { close(fd); fd = -1; }
        } else {
            if (fd < 0 && now >= retry_ms) {
                fd = open_tx();
                retry_ms = now + 1000;
                if (fd < 0) ++errors;
            }
            if (fd >= 0) {
                char payload[384];
                int n = coord_encode(payload, sizeof(payload), &sample,
                                     session, COORD_SIM_DRONE_ID);
                struct sockaddr_in dest = {
                    .sin_family = AF_INET, .sin_port = htons(rx.peer_port),
                    .sin_addr.s_addr = rx.peer_ipv4_be,
                };
                int result = n < 0 ? -1 : sendto(fd, payload, (size_t)n, 0,
                                    (struct sockaddr *)&dest, sizeof(dest));
                if (n > 0 && result == n) ++sent;
                else {
                    ++errors;
                    int saved_errno = n < 0 ? EINVAL : errno;
                    ESP_LOGW(TAG, "position send failed errno=%d", saved_errno);
                    close(fd); fd = -1; retry_ms = now + 1000;
                }
            } else ++skipped;
        }
        if (now - log_ms >= 1000) {
            log_ms = now;
            ESP_LOGI(TAG, "seq=%" PRIu32 " xyz=%.3f,%.3f,%.3f tx=%" PRIu32
                     " skip=%" PRIu32 " err=%" PRIu32 " wifi=%d peer=%d",
                     sample.sequence, (double)sample.x_m, (double)sample.y_m,
                     (double)sample.z_m, sent, skipped, errors, connected, rx.have_peer);
        }
        /* Fixed tick schedule; on overrun skip backlog instead of packet bursts. */
        if ((TickType_t)(xTaskGetTickCount() - due) >= period)
            due = xTaskGetTickCount();
        vTaskDelayUntil(&due, period);
    }
}
void coord_sim_start(bool start_discovery)
{
    if (start_discovery &&
        xTaskCreate(net_rx_task, "net_rx", 3072, NULL, 4, NULL) != pdPASS) abort();
    if (xTaskCreate(coord_task, "coord_sim", 4096, NULL, 4, NULL) != pdPASS) abort();
}
