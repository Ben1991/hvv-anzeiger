// Copyright (c) 2026 Ben1991
// Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
// Private/DIY use is free. Commercial sale of this software or pre-flashed
// hardware devices by third parties is strictly prohibited.
// All commercial rights reserved by the original author (Ben1991).
// See LICENSE and README.md for full details.

#pragma once

#include <ArduinoJson.h>
#include <string>

namespace esphome::hvv_cyd {

constexpr size_t MAX_CONFIG = 6144;
constexpr size_t MAX_STATIONS = 4;
constexpr size_t MAX_ROUTES = 8;
inline constexpr char DEFAULT_WEB_PASSWORD[] = "hvv-anzeiger";

// Labels use the characters available in the local display font.
inline bool valid_label(const std::string &text) {
  size_t count = 0;
  for (size_t i = 0; i < text.size(); ++i) {
    const auto ch = static_cast<unsigned char>(text[i]);
    if (ch == 0xc3 && i + 1 < text.size()) {
      const auto next = static_cast<unsigned char>(text[++i]);
      if (next != 0x84 && next != 0x96 && next != 0x9c && next != 0x9f &&
          next != 0xa4 && next != 0xb6 && next != 0xbc) return false;
    } else if (!((ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') ||
                 (ch >= '0' && ch <= '9'))) {
      return false;
    }
    if (++count > 3) return false;
  }
  return true;
}

inline bool valid_text(JsonVariantConst value, size_t limit, bool empty = false) {
  if (!value.is<const char *>()) return false;
  const auto text = value.as<JsonString>();
  if (text.size() > limit || (!empty && !text.size())) return false;
  bool nonspace = false;
  for (size_t i = 0; i < text.size(); ++i) {
    const auto ch = static_cast<unsigned char>(text.c_str()[i]);
    if (ch < 32 || ch == 127) return false;
    if (ch != ' ') nonspace = true;
  }
  return empty || nonspace;
}

inline bool valid_station(JsonObjectConst station) {
  return valid_text(station["name"], 120) && valid_text(station["city"], 80, true) &&
         valid_text(station["id"], 160);
}

// Validate and copy known fields only. The stored format is independent of the
// ESPHome YAML fallback and versioned by its NVS key.
inline bool validate_config(JsonArrayConst stations, JsonDocument &clean,
                            std::string &field) {
  if (stations.isNull() || !stations.size() || stations.size() > MAX_STATIONS) {
    field = "stations";
    return false;
  }
  JsonArray output = clean.to<JsonArray>();
  size_t index = 0;
  for (JsonObjectConst station : stations) {
    const std::string path = std::to_string(index++);
    field = path + ".station";
    if (!valid_station(station)) return false;
    for (JsonObjectConst previous : output)
      if (previous["id"] == station["id"]) return false;
    field = path + ".label";
    if (!valid_text(station["label"], 6, true) ||
        !valid_label(station["label"].as<std::string>())) return false;
    field = path + ".routes";
    JsonArrayConst routes = station["routes"].as<JsonArrayConst>();
    if (!routes.size() || routes.size() > MAX_ROUTES) return false;
    JsonObject entry = output.add<JsonObject>();
    for (const auto *key : {"id", "name", "city", "label"}) entry[key] = station[key];
    JsonArray selected = entry["routes"].to<JsonArray>();
    size_t route_index = 0;
    for (JsonObjectConst route : routes) {
      const auto route_path = path + "." + std::to_string(route_index++);
      field = route_path + ".line";
      if (!valid_text(route["line"], 40) || !valid_text(route["line_id"], 160))
        return false;
      for (JsonObjectConst previous : selected)
        if (previous["line"] == route["line"] || previous["line_id"] == route["line_id"])
          return false;
      field = route_path + ".filter";
      const bool direction = route["kind"] == "direction";
      if ((!direction && route["kind"] != "target") ||
          !valid_text(route["value"], 120)) return false;
      JsonArrayConst ids = route["stop_ids"].as<JsonArrayConst>();
      if (!ids.size() || ids.size() > (direction ? 8u : 1u)) return false;
      for (JsonVariantConst id : ids)
        if (!valid_text(id, 160) || id == station["id"]) return false;
      JsonObject saved = selected.add<JsonObject>();
      for (const auto *key : {"line", "line_id", "kind", "value", "stop_ids"})
        saved[key] = route[key];
    }
  }
  field = "stations";
  return !clean.overflowed() && measureJson(clean) <= MAX_CONFIG;
}

inline void add_filters(JsonDocument &request, JsonObjectConst station) {
  JsonArray filters = request["filter"].to<JsonArray>();
  for (JsonObjectConst route : station["routes"].as<JsonArrayConst>()) {
    JsonObject filter = filters.add<JsonObject>();
    filter["serviceID"] = route["line_id"];
    filter["stationIDs"] = route["stop_ids"];
  }
}

}  // namespace esphome::hvv_cyd
