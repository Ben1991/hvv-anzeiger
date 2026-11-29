// Copyright (c) 2026 Ben1991
// Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
// Private/DIY use is free. Commercial sale of this software or pre-flashed
// hardware devices by third parties is strictly prohibited.
// All commercial rights reserved by the original author (Ben1991).
// See LICENSE and README.md for full details.

#pragma once

#include "esphome/core/component.h"
#include "esphome/components/time/real_time_clock.h"
#include <ArduinoJson.h>
#include <esp_http_server.h>
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>
#include <mutex>
#include <string>

namespace esphome::hvv_cyd {

class Cyd : public Component {
 public:
  void set_clock(time::RealTimeClock *clock) { clock_ = clock; }
  void set_version(const std::string &version) { version_ = version; }
  void set_defaults(const std::string &defaults) { defaults_ = defaults; }
  void set_web_password(const std::string &password) { password_ = password; }
  void start(const std::string &user, const std::string &password);
  void loop() override;
  const char *backend_state() const { return available_ ? "ok" : "unavailable"; }

 private:
  struct Result {
    int status = 0;
    uint32_t retry = 0;
    bool has_retry = false;
    std::string body;
  };

  static esp_err_t handle(httpd_req_t *request);
  static esp_err_t check_peer(httpd_handle_t server, int fd);
  esp_err_t serve(httpd_req_t *request);
  esp_err_t save(httpd_req_t *request, JsonDocument &input);
  esp_err_t lookup(httpd_req_t *request, const JsonDocument &input, bool lines);
  void start_server();
  void poll();
  Result geofox(const char *url, const std::string &body, bool wait);
  void load();

  time::RealTimeClock *clock_{};
  std::string defaults_, version_, password_, authorization_, geofox_user_, geofox_password_;
  std::string stations_, snapshot_;
  std::mutex state_mutex_;
  SemaphoreHandle_t transport_{};
  TaskHandle_t poll_task_{};
  httpd_handle_t server_{};
  uint32_t next_request_ = 0, retry_until_ = 0;
  bool request_sent_ = false, cooling_down_ = false;
  uint32_t revision_ = 0;
  bool pending_ = false, poll_ok_ = false, available_ = false;
};

}  // namespace esphome::hvv_cyd
