// Spike (docs/fall-edge-spike.md): time Espressif's yolo11n-pose on this board, 10 runs on the example's image.
// Based on ESP-DL's examples/yolo11_pose/main/app_main.cpp (MIT, Espressif Systems); only the timing is added.
#include "coco_pose.hpp"
#include "dl_image_jpeg.hpp"
#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_timer.h"

extern const uint8_t bus_jpg_start[] asm("_binary_bus_jpg_start");
extern const uint8_t bus_jpg_end[] asm("_binary_bus_jpg_end");
static const char *TAG = "fall_spike";

extern "C" void app_main(void)
{
    dl::image::jpeg_img_t jpeg_img = {.data = (void *)bus_jpg_start, .data_len = (size_t)(bus_jpg_end - bus_jpg_start)};
    auto img = dl::image::sw_decode_jpeg(jpeg_img, dl::image::DL_IMAGE_PIX_TYPE_RGB888);
    ESP_LOGI(TAG, "image %dx%d, free PSRAM %u, free internal %u", img.width, img.height,
             (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM), (unsigned)heap_caps_get_free_size(MALLOC_CAP_INTERNAL));

    COCOPose *pose = new COCOPose();
    for (int i = 1; i <= 10; ++i) {
        int64_t t0 = esp_timer_get_time();
        auto &results = pose->run(img);
        int64_t t1 = esp_timer_get_time();
        ESP_LOGI(TAG, "SPIKE run %d: %lld ms, %d people", i, (long long)((t1 - t0) / 1000), (int)results.size());
    }
    ESP_LOGI(TAG, "SPIKE done, free PSRAM %u", (unsigned)heap_caps_get_free_size(MALLOC_CAP_SPIRAM));
    delete pose;
    heap_caps_free(img.data);
}
