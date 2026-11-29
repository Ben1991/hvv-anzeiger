// Copyright (c) 2026 Ben1991
// Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
// Private/DIY use is free. Commercial sale of this software or pre-flashed
// hardware devices by third parties is strictly prohibited.
// All commercial rights reserved by the original author (Ben1991).
// See LICENSE and README.md for full details.

#include "hvv_cyd.h"
#include "config.h"
#include "page.h"
#include "hvv_board.h"
#include "hvv_geofox.h"

#include "esphome/core/application.h"
#include "esphome/core/log.h"
#include <esp_crt_bundle.h>
#include <esp_http_client.h>
#include <esp_log.h>
#include <esp_netif.h>
#include <esp_random.h>
#include <freertos/task.h>
#include <lwip/sockets.h>
#include <mbedtls/base64.h>
#include <nvs.h>
#include <algorithm>
#include <cstring>

namespace esphome::hvv_cyd {
namespace {

constexpr char TAG[] = "hvv.cyd";
constexpr char DEPARTURES[] = "https://gti.geofox.de/gti/public/departureList";
constexpr char SEARCH[] = "https://gti.geofox.de/gti/public/checkName";
constexpr char NVS_NAMESPACE[] = "hvv_cyd";
constexpr char NVS_KEY[] = "stations_v1";
constexpr int MAX_RESPONSE = 32768;
constexpr int REQUEST_GAP_MS = 1100;

bool before(uint32_t now, uint32_t deadline) {
  return static_cast<int32_t>(now - deadline) < 0;
}

uint32_t retry_seconds(const char *value) {
  if (!value || !*value) return 60;
  char *end;
  const auto seconds = strtoull(value, &end, 10);
  if (end != value && !*end)
    return static_cast<uint32_t>(std::min(seconds, 86400ULL));

  // HTTP-date is UTC. Convert the parsed civil timestamp without changing
  // the device's timezone, which the display uses for the Hamburg timetable.
  struct tm date {};
  const char *tail = strptime(value, "%a, %d %b %Y %H:%M:%S GMT", &date);
  if (!tail || *tail) return 60;
  const auto now = ::time(nullptr);
  auto utc = ESPTime::from_c_tm(&date, 0);
  utc.recalc_timestamp_utc(false);
  if (utc.timestamp < 0 || now < 1700000000) return 60;
  return static_cast<uint32_t>(std::clamp<int64_t>(utc.timestamp - now, 0, 86400));
}

bool private_ipv4(uint32_t ip) {
  return (ip & 0xff000000) == 0x0a000000 ||
         (ip & 0xfff00000) == 0xac100000 ||
         (ip & 0xffff0000) == 0xc0a80000;
}

bool ipv4_address(const sockaddr_storage &socket_address, in_addr &ipv4) {
  if (socket_address.ss_family == AF_INET) {
    ipv4 = reinterpret_cast<const sockaddr_in &>(socket_address).sin_addr;
    return true;
  }
#if CONFIG_LWIP_IPV6
  if (socket_address.ss_family == AF_INET6) {
    const auto &address = reinterpret_cast<const sockaddr_in6 &>(socket_address).sin6_addr;
    if (IN6_IS_ADDR_V4MAPPED(&address)) {
      memcpy(&ipv4, &address.s6_addr[12], sizeof(ipv4));
      return true;
    }
  }
#endif
  return false;
}

bool allowed_peer(int fd, in_addr &local) {
  sockaddr_storage peer_address{}, local_address{};
  in_addr peer{};
  socklen_t peer_size = sizeof(peer_address), local_size = sizeof(local_address);
  if (getpeername(fd, reinterpret_cast<sockaddr *>(&peer_address), &peer_size) ||
      getsockname(fd, reinterpret_cast<sockaddr *>(&local_address), &local_size) ||
      !ipv4_address(peer_address, peer) || !ipv4_address(local_address, local))
    return false;
  esp_netif_t *wifi = esp_netif_get_handle_from_ifkey("WIFI_STA_DEF");
  esp_netif_ip_info_t info{};
  if (!wifi || esp_netif_get_ip_info(wifi, &info) != ESP_OK) return false;
  const auto mask = info.netmask.addr;
  return mask && local.s_addr == info.ip.addr &&
         private_ipv4(ntohl(info.ip.addr)) && private_ipv4(ntohl(peer.s_addr)) &&
         (peer.s_addr & mask) == (info.ip.addr & mask);
}

bool same_secret(const char *provided, const std::string &expected) {
  const auto length = strlen(provided);
  if (length != expected.size()) return false;
  unsigned char difference = 0;
  for (size_t i = 0; i < length; ++i) difference |= provided[i] ^ expected[i];
  return difference == 0;
}

esp_err_t reply(httpd_req_t *request, const char *status, const JsonDocument &body) {
  std::string data;
  serializeJson(body, data);
  httpd_resp_set_status(request, status);
  httpd_resp_set_type(request, "application/json; charset=utf-8");
  return httpd_resp_send(request, data.data(), data.size());
}

esp_err_t error(httpd_req_t *request, const char *status, const char *message,
                const std::string &field = "", uint32_t retry = 0) {
  JsonDocument body;
  body["error"] = message;
  if (!field.empty()) body["field"] = field;
  std::string seconds;
  if (retry) {
    seconds = std::to_string(retry);
    httpd_resp_set_hdr(request, "Retry-After", seconds.c_str());
  }
  return reply(request, status, body);
}

std::string as_single_station(JsonObjectConst station) {
  JsonDocument doc;
  doc.to<JsonArray>().add(station);
  std::string result;
  serializeJson(doc, result);
  return result;
}

}  // namespace

void Cyd::start(const std::string &user, const std::string &password) {
  ESP_LOGI(TAG,
           "HVV-Anzeiger %s by Ben1991 (https://github.com/Ben1991/hvv-anzeiger) "
           "- Free for personal use only",
           version_.c_str());
  // The IDF client's debug output includes outgoing HTTP headers.
  esp_log_level_set("HTTP_CLIENT", ESP_LOG_WARN);
  geofox_user_ = user;
  geofox_password_ = password;
  revision_ = esp_random();
  if (!password_.empty()) {
    const std::string credentials = "cyd:" + password_;
    unsigned char encoded[104];
    size_t length = 0;
    if (mbedtls_base64_encode(encoded, sizeof(encoded), &length,
                              reinterpret_cast<const unsigned char *>(credentials.data()),
                              credentials.size()) == 0) {
      authorization_ = "Basic " + std::string(reinterpret_cast<char *>(encoded), length);
      load();
    }
  }
  transport_ = xSemaphoreCreateMutex();
  if (!transport_ || xTaskCreate([](void *arg) {
        auto &cyd = *static_cast<Cyd *>(arg);
        for (;;) {
          cyd.poll();
          ulTaskNotifyTake(pdTRUE, pdMS_TO_TICKS(15000));
        }
      }, "hvv_geofox", 8192, this, 2, &poll_task_) != pdPASS) {
    ESP_LOGE(TAG, "Geofox task unavailable");
  }
  if (transport_ && !authorization_.empty()) start_server();
}

void Cyd::loop() {
  std::string snapshot;
  bool ok;
  {
    std::unique_lock<std::mutex> lock(state_mutex_, std::try_to_lock);
    if (!lock.owns_lock() || !pending_) return;
    pending_ = false;
    ok = poll_ok_;
    snapshot.swap(snapshot_);
  }
  available_ = ok && json::parse_json(snapshot, [](JsonObject root) {
    return hvv_board.accept(root, millis());
  });
}

void Cyd::load() {
  nvs_handle_t handle;
  if (nvs_open(NVS_NAMESPACE, NVS_READONLY, &handle) != ESP_OK) return;
  size_t length = 0;
  std::string stored;
  if (nvs_get_blob(handle, NVS_KEY, nullptr, &length) == ESP_OK &&
      length && length <= MAX_CONFIG) {
    stored.resize(length);
    if (nvs_get_blob(handle, NVS_KEY, stored.data(), &length) != ESP_OK) stored.clear();
  }
  nvs_close(handle);
  JsonDocument input, clean;
  std::string field;
  if (!stored.empty() && !deserializeJson(input, stored) &&
      validate_config(input.as<JsonArrayConst>(), clean, field)) {
    serializeJson(clean, stations_);
  }
}

Cyd::Result Cyd::geofox(const char *url, const std::string &body, bool wait) {
  Result result;
  for (;;) {
    if (xSemaphoreTake(transport_, wait ? pdMS_TO_TICKS(14000) : 0) != pdTRUE) {
      result.status = 429;
      result.retry = 2;
      return result;
    }
    const auto now = millis();
    if (cooling_down_ && before(now, retry_until_)) {
      result.status = 429;
      result.retry = (retry_until_ - now + 999) / 1000;
      xSemaphoreGive(transport_);
      return result;
    }
    cooling_down_ = false;
    if (!request_sent_ || !before(now, next_request_)) break;
    const auto delay = next_request_ - now;
    xSemaphoreGive(transport_);
    if (!wait) {
      result.status = 429;
      result.retry = (delay + 999) / 1000;
      return result;
    }
    vTaskDelay(pdMS_TO_TICKS(delay) + 1);
  }

  esp_http_client_config_t config{};
  config.url = url;
  config.timeout_ms = 10000;
  config.disable_auto_redirect = true;
  config.crt_bundle_attach = esp_crt_bundle_attach;
  config.buffer_size = 1024;
  config.buffer_size_tx = 1024;
  config.user_data = &result;
  config.event_handler = [](esp_http_client_event_t *event) -> esp_err_t {
    auto &result = *static_cast<Result *>(event->user_data);
    if (event->event_id == HTTP_EVENT_ON_HEADER &&
        !strcasecmp(event->header_key, "Retry-After")) {
      result.has_retry = true;
      result.retry = retry_seconds(event->header_value);
    }
    if (event->event_id == HTTP_EVENT_ON_DATA) {
      if (event->data_len < 0 || result.body.size() + event->data_len > MAX_RESPONSE) {
        // Some ESP-IDF response paths ignore event callback errors.
        result.status = -1;
        return ESP_FAIL;
      }
      if (result.status != -1) {
        if (result.body.size() + event->data_len > result.body.capacity() &&
            result.body.capacity() > MAX_RESPONSE / 2)
          result.body.reserve(MAX_RESPONSE);
        result.body.append(static_cast<const char *>(event->data), event->data_len);
      }
    }
    return ESP_OK;
  };
  const auto signature = hvv::geofox_signature(body, geofox_password_);
  if (!signature.empty()) {
    if (auto client = esp_http_client_init(&config)) {
      esp_http_client_set_method(client, HTTP_METHOD_POST);
      esp_http_client_set_header(client, "Content-Type", "application/json;charset=UTF-8");
      esp_http_client_set_header(client, "Accept", "application/json");
      esp_http_client_set_header(client, "geofox-auth-type", "HmacSHA1");
      esp_http_client_set_header(client, "geofox-auth-user", geofox_user_.c_str());
      esp_http_client_set_header(client, "geofox-auth-signature", signature.c_str());
      esp_http_client_set_header(client, "X-Platform", "mobile");
      esp_http_client_set_header(client, "User-Agent", "hvv-anzeiger-esp32/1.0");
      esp_http_client_set_post_field(client, body.data(), body.size());
      if (esp_http_client_perform(client) == ESP_OK && result.status != -1)
        result.status = esp_http_client_get_status_code(client);
      esp_http_client_cleanup(client);
    }
  }
  const auto now = millis();
  next_request_ = now + REQUEST_GAP_MS;
  request_sent_ = true;
  if (result.status == 429 || (result.status >= 400 && result.has_retry)) {
    if (!result.has_retry) result.retry = 60;
    retry_until_ = now + result.retry * 1000;
    cooling_down_ = true;
  }
  xSemaphoreGive(transport_);
  return result;
}

void Cyd::poll() {
  const auto now = clock_->now();
  if (!now.is_valid()) return;
  const int64_t epoch = now.timestamp - now.timestamp % 60;
  std::string settings, snapshot;
  uint32_t revision;
  {
    std::lock_guard<std::mutex> lock(state_mutex_);
    settings = stations_;
    revision = revision_;
  }
  bool ok = false;
  if (settings.empty()) {
    const auto request = hvv::geofox_request_body(defaults_, epoch);
    if (!request.empty()) {
      const auto response = geofox(DEPARTURES, request, true);
      ok = response.status == 200 && hvv::make_display_snapshot(
          response.body, defaults_, epoch, ::time(nullptr), snapshot);
    }
  } else {
    // Geofox filters apply to the entire request. Query each station on its
    // own so a target on a shared line cannot match a different station.
    JsonDocument stations, combined;
    deserializeJson(stations, settings);
    std::vector<JsonDocument> snapshots;
    for (JsonObjectConst station : stations.as<JsonArrayConst>()) {
      const auto single = as_single_station(station);
      JsonDocument request;
      if (deserializeJson(request, hvv::geofox_request_body(single, epoch))) break;
      add_filters(request, station);
      std::string body;
      serializeJson(request, body);
      const auto response = geofox(DEPARTURES, body, true);
      std::string station_snapshot;
      if (response.status != 200 ||
          !hvv::make_display_snapshot(response.body, single, epoch, ::time(nullptr),
                                      station_snapshot)) break;
      JsonDocument parsed;
      if (deserializeJson(parsed, station_snapshot)) break;
      snapshots.push_back(std::move(parsed));
    }
    if (!snapshots.empty() && snapshots.size() == stations.size()) {
      combined.set(snapshots.front());
      JsonArray departures = combined["departures"].to<JsonArray>();
      std::vector<JsonObjectConst> rows;
      for (const auto &part : snapshots)
        for (JsonObjectConst row : part["departures"].as<JsonArrayConst>()) rows.push_back(row);
      std::stable_sort(rows.begin(), rows.end(), [](JsonObjectConst a, JsonObjectConst b) {
        return a["departure_epoch"].as<int64_t>() < b["departure_epoch"].as<int64_t>();
      });
      for (size_t i = 0; i < std::min<size_t>(5, rows.size()); ++i) departures.add(rows[i]);
      combined["generated_at"] = ::time(nullptr);
      serializeJson(combined, snapshot);
      ok = !combined.overflowed();
    }
  }
  std::lock_guard<std::mutex> lock(state_mutex_);
  if (revision_ == revision) {
    snapshot_ = std::move(snapshot);
    pending_ = true;
    poll_ok_ = ok;
  }
}

esp_err_t Cyd::check_peer(httpd_handle_t, int fd) {
  in_addr local{};
  return allowed_peer(fd, local) ? ESP_OK : ESP_FAIL;
}

void Cyd::start_server() {
  httpd_config_t config = HTTPD_DEFAULT_CONFIG();
  config.server_port = 8080;
  config.max_open_sockets = 2;
  config.max_req_hdr_len = 1536;
  config.lru_purge_enable = true;
  config.recv_wait_timeout = 2;
  config.send_wait_timeout = 2;
  config.stack_size = 8192;
  config.open_fn = check_peer;
  if (httpd_start(&server_, &config) != ESP_OK) {
    ESP_LOGE(TAG, "Configuration server unavailable");
    return;
  }
  for (const auto &[method, uri] : std::initializer_list<std::pair<httpd_method_t, const char *>>{
           {HTTP_GET, "/"}, {HTTP_GET, "/api/info"}, {HTTP_GET, "/config"}, {HTTP_POST, "/config"},
           {HTTP_POST, "/search"}, {HTTP_POST, "/lines"}}) {
    httpd_uri_t handler{};
    handler.uri = uri;
    handler.method = method;
    handler.handler = handle;
    handler.user_ctx = this;
    if (httpd_register_uri_handler(server_, &handler) != ESP_OK) {
      httpd_stop(server_);
      server_ = nullptr;
      ESP_LOGE(TAG, "Configuration routes unavailable");
      return;
    }
  }
}

esp_err_t Cyd::handle(httpd_req_t *request) {
  return static_cast<Cyd *>(request->user_ctx)->serve(request);
}

esp_err_t Cyd::serve(httpd_req_t *request) {
  in_addr local{};
  if (!allowed_peer(httpd_req_to_sockfd(request), local)) return ESP_FAIL;
  char ip[INET_ADDRSTRLEN];
  if (!inet_ntop(AF_INET, &local, ip, sizeof(ip))) return ESP_FAIL;
  char host[96];
  if (httpd_req_get_hdr_value_str(request, "Host", host, sizeof(host)) != ESP_OK)
    return ESP_FAIL;
  const auto name = std::string(App.get_name());
  if (host != std::string(ip) + ":8080" && host != name + ".local:8080")
    return ESP_FAIL;

  httpd_resp_set_hdr(request, "Cache-Control", "no-store");
  httpd_resp_set_hdr(request, "X-Content-Type-Options", "nosniff");
  httpd_resp_set_hdr(request, "Connection", "close");
  char auth[112];
  if (httpd_req_get_hdr_value_str(request, "Authorization", auth, sizeof(auth)) != ESP_OK ||
      !same_secret(auth, authorization_)) {
    httpd_resp_set_hdr(request, "WWW-Authenticate", "Basic realm=\"HVV-CYD\"");
    httpd_resp_set_status(request, "401 Unauthorized");
    httpd_resp_sendstr(request, "Anmeldung erforderlich");
    return ESP_FAIL;
  }
  const std::string uri = request->uri;
  if (request->method == HTTP_GET && uri == "/") {
    httpd_resp_set_type(request, "text/html; charset=utf-8");
    httpd_resp_set_hdr(request, "Content-Security-Policy",
                       "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
                       "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'");
    constexpr char VERSION_MARKER[] = "{{HVV_VERSION}}";
    const char *version_slot = std::strstr(PAGE, VERSION_MARKER);
    if (!version_slot) return ESP_FAIL;
    const size_t prefix_size = static_cast<size_t>(version_slot - PAGE);
    const char *suffix = version_slot + sizeof(VERSION_MARKER) - 1;
    const size_t suffix_size = sizeof(PAGE) - 1 - static_cast<size_t>(suffix - PAGE);
    if (httpd_resp_send_chunk(request, PAGE, prefix_size) != ESP_OK ||
        httpd_resp_send_chunk(request, version_.data(), version_.size()) != ESP_OK ||
        httpd_resp_send_chunk(request, suffix, suffix_size) != ESP_OK ||
        httpd_resp_send_chunk(request, nullptr, 0) != ESP_OK) {
      return ESP_FAIL;
    }
    return ESP_FAIL;
  }
  if (request->method == HTTP_GET && uri == "/api/info") {
    JsonDocument out;
    JsonObject meta = out["meta"].to<JsonObject>();
    meta["app"] = "HVV-Anzeiger";
    meta["version"] = version_;
    meta["author"] = "Ben1991";
    meta["license"] = "GPLv3 + Commons Clause (Free for personal use only)";
    meta["repository"] = "https://github.com/Ben1991/hvv-anzeiger";
    return reply(request, "200 OK", out);
  }
  // A cross-origin write or lookup would require a preflight. This server
  // grants no CORS permissions, including on GET endpoints.
  char marker[4];
  if (httpd_req_get_hdr_value_str(request, "X-HVV-Config", marker, sizeof(marker)) != ESP_OK ||
      strcmp(marker, "1")) {
    error(request, "403 Forbidden", "Bitte öffne die Konfigurationsseite erneut.");
    return ESP_FAIL;
  }
  if (request->method == HTTP_GET) {
    JsonDocument out;
    std::string settings;
    {
      std::lock_guard<std::mutex> lock(state_mutex_);
      out["revision"] = revision_;
      settings = stations_.empty() ? defaults_ : stations_;
    }
    out["password_is_default"] = password_ == DEFAULT_WEB_PASSWORD;
    JsonDocument parsed;
    if (deserializeJson(parsed, settings))
      error(request, "500 Internal Server Error", "Das Startprofil ist ungültig.");
    else {
      out["stations"] = parsed.as<JsonArrayConst>();
      reply(request, "200 OK", out);
    }
  } else if (!request->content_len ||
             request->content_len > (uri == "/config" ? MAX_CONFIG + 64 : 512)) {
    error(request, "413 Payload Too Large", "Die Eingaben sind zu groß.", "stations");
  } else {
    std::string bytes(request->content_len, '\0');
    size_t received = 0;
    const auto start = millis();
    while (received < bytes.size() && millis() - start < 5000) {
      const int count = httpd_req_recv(request, bytes.data() + received, bytes.size() - received);
      if (count <= 0) return ESP_FAIL;
      received += count;
    }
    JsonDocument input;
    if (received != bytes.size() ||
        deserializeJson(input, bytes, DeserializationOption::NestingLimit(8)) ||
        !input.is<JsonObject>()) {
      error(request, "400 Bad Request", "Die Eingaben konnten nicht gelesen werden.");
    } else if (uri == "/config") {
      save(request, input);
    } else {
      lookup(request, input, uri == "/lines");
    }
  }
  return ESP_FAIL;  // Close the connection after responding, conserving socket slots.
}

esp_err_t Cyd::save(httpd_req_t *request, JsonDocument &input) {
  JsonDocument clean;
  std::string field;
  if (!validate_config(input["stations"].as<JsonArrayConst>(), clean, field)) {
    return error(request, "422 Unprocessable Content",
                 "Prüfe die Auswahl in diesem Feld.", field);
  }
  std::string encoded;
  serializeJson(clean, encoded);
  {
    std::lock_guard<std::mutex> lock(state_mutex_);
    if (!input["revision"].is<uint32_t>() ||
        (input["revision"] != revision_ && encoded != stations_)) {
      return error(request, "409 Conflict",
                   "Die Konfiguration wurde bereits geändert. Öffne die Seite erneut.");
    }
    if (encoded != stations_) {
      nvs_handle_t handle;
      auto status = nvs_open(NVS_NAMESPACE, NVS_READWRITE, &handle);
      if (status == ESP_OK) {
        status = nvs_set_blob(handle, NVS_KEY, encoded.data(), encoded.size());
        if (status == ESP_OK) status = nvs_commit(handle);
        nvs_close(handle);
      }
      if (status != ESP_OK)
        return error(request, "500 Internal Server Error",
                     "Speichern im Gerät fehlgeschlagen. Versuche es erneut.");
      stations_.swap(encoded);
      ++revision_;
      pending_ = false;
      snapshot_.clear();
      if (poll_task_) xTaskNotifyGive(poll_task_);
    }
    clean.clear();
    clean["revision"] = revision_;
  }
  return reply(request, "200 OK", clean);
}

esp_err_t Cyd::lookup(httpd_req_t *request, const JsonDocument &input, bool lines) {
  JsonDocument payload;
  if (lines) {
    const auto station = input["station"].as<JsonObjectConst>();
    if (!valid_station(station))
      return error(request, "422 Unprocessable Content", "Wähle zuerst eine Haltestelle.");
    const auto now = clock_->now();
    if (!now.is_valid())
      return error(request, "503 Service Unavailable", "Das Gerät wartet auf die Uhrzeit.", "", 5);
    if (deserializeJson(payload, hvv::geofox_request_body(as_single_station(station), now.timestamp)))
      return error(request, "400 Bad Request", "Die Haltestelle konnte nicht gelesen werden.");
    payload["maxList"] = 1;
    payload["returnFilters"] = true;
    payload["useRealtime"] = false;
  } else {
    if (!valid_text(input["query"], 120))
      return error(request, "422 Unprocessable Content", "Gib einen Haltestellennamen ein.");
    payload["version"] = 63;
    payload["language"] = "de";
    payload["maxList"] = 10;
    payload["theName"]["type"] = "STATION";
    payload["theName"]["name"] = input["query"];
    if (valid_text(input["city"], 80)) payload["theName"]["city"] = input["city"];
  }
  std::string body;
  serializeJson(payload, body);
  const auto result = geofox(lines ? DEPARTURES : SEARCH, body, false);
  if (result.status == 429 || result.retry)
    return error(request, "429 Too Many Requests",
                 "Geofox-Anfragen sind vorübergehend pausiert.", "", result.retry);
  if (result.status != 200)
    return error(request, "502 Bad Gateway", result.status == -1
        ? "Die Geofox-Antwort war zu groß."
        : "Geofox antwortet gerade nicht. Prüfe die Verbindung und versuche es erneut.");
  JsonDocument parsed, out;
  if (deserializeJson(parsed, result.body, DeserializationOption::NestingLimit(16)))
    return error(request, "502 Bad Gateway", "Geofox hat eine ungültige Antwort geliefert.");
  if (!lines && parsed["returnCode"] == "ERROR_CN_TOO_MANY")
    return error(request, "422 Unprocessable Content", "Zu viele Treffer. Gib einen genaueren Namen ein.");
  if (parsed["returnCode"] != "OK")
    return error(request, "502 Bad Gateway", "Geofox konnte die Anfrage nicht beantworten.");
  JsonArray list = out.to<JsonArray>();
  const auto key = lines ? "filter" : "results";
  if (!parsed[key].is<JsonArrayConst>() && !parsed[key].isNull())
    return error(request, "502 Bad Gateway", "Geofox hat eine ungültige Liste geliefert.");
  for (JsonObjectConst entry : parsed[key].as<JsonArrayConst>()) {
    if (lines) {
      if (!valid_text(entry["serviceName"], 40) || !valid_text(entry["serviceID"], 160))
        continue;
      JsonObject option = list.add<JsonObject>();
      option["line"] = entry["serviceName"];
      option["line_id"] = entry["serviceID"];
      const auto ids = entry["stationIDs"].as<JsonArrayConst>();
      bool valid_ids = ids.size() && ids.size() <= 8;
      for (JsonVariantConst id : ids) valid_ids = valid_ids && valid_text(id, 160);
      if (valid_text(entry["label"], 120) && valid_ids) {
        option["value"] = entry["label"];
        option["stop_ids"] = ids;
      }
    } else {
      if (entry["type"] != "STATION" || !valid_text(entry["name"], 120) ||
          !valid_text(entry["id"], 160)) continue;
      JsonObject option = list.add<JsonObject>();
      option["name"] = entry["name"];
      option["city"] = valid_text(entry["city"], 80, true) ? entry["city"].as<const char *>() : "";
      option["id"] = entry["id"];
    }
    if (list.size() >= (lines ? 80u : 10u)) break;
  }
  if (out.overflowed())
    return error(request, "503 Service Unavailable", "Das Gerät hat gerade zu wenig Speicher.");
  return reply(request, "200 OK", out);
}

}  // namespace esphome::hvv_cyd
