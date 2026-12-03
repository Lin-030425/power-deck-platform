/* SPDX-License-Identifier: CC0-1.0 */
#include "esp_log.h"
#include "Inc/init.h"
#include "Inc/wifi_sta.h"
#include "Inc/deck_config.h"
#include "Inc/stream_tasks.h"
#include "Inc/coord_sim.h"
void app_main(void)
{
#if COORD_SIM_ONLY
    ESP_LOGI("app", "Standalone SIMULATED position demo; no sensor/SPI required");
#else
    bool sensor=power_deck_init();
    if(!sensor) ESP_LOGW("app","INA226 unavailable; depth streaming remains enabled");
#endif
    if(!wifi_sta_start(POWER_WIFI_SSID,POWER_WIFI_PASSWORD)) {
        ESP_LOGE("app","WiFi initialization failed"); return;
    }
#if !COORD_SIM_ONLY
    stream_tasks_start(sensor);
#endif
    /* Original streams already own net_rx_task; never bind discovery twice. */
    coord_sim_start(COORD_SIM_ONLY != 0);
}
