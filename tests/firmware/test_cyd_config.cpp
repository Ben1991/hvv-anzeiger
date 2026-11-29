// Copyright (c) 2026 Ben1991
// Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
// Private/DIY use is free. Commercial sale of this software or pre-flashed
// hardware devices by third parties is strictly prohibited.
// All commercial rights reserved by the original author (Ben1991).
// See LICENSE and README.md for full details.

#include "../../esphome/components/hvv_cyd/config.h"

#include <cassert>

using namespace esphome::hvv_cyd;

int main() {
  assert(std::string(DEFAULT_WEB_PASSWORD) == "hvv-anzeiger");
  assert(valid_label(""));
  assert(valid_label("Ä1ß"));
  assert(!valid_label("ABCD"));
  assert(!valid_label("💡"));
  assert(!valid_label("\xc3"));

  JsonDocument input, clean;
  std::string field;
  assert(!deserializeJson(input, R"([
    {"id":"stop:1","name":"West","city":"Hamburg","label":"","routes":[
      {"line":"21","line_id":"line:21","kind":"target","value":"Mitte","stop_ids":["stop:2"]},
      {"line":"22","line_id":"line:22","kind":"direction","value":"Ost","stop_ids":["stop:3","stop:4"]}
    ],"unused":"ignored"},
    {"id":"stop:5","name":"Nord","city":"Hamburg","label":"N","routes":[
      {"line":"21","line_id":"line:21","kind":"target","value":"Süd","stop_ids":["stop:6"]}
    ]}
  ])"));
  assert(validate_config(input.as<JsonArrayConst>(), clean, field));
  assert(clean[0]["label"] == "");
  assert(clean[0]["unused"].isNull());
  assert(clean[1]["label"] == "N");

  JsonDocument first, second;
  add_filters(first, clean[0].as<JsonObjectConst>());
  add_filters(second, clean[1].as<JsonObjectConst>());
  assert(first["filter"].size() == 2);
  assert(first["filter"][0]["serviceID"] == "line:21");
  assert(first["filter"][0]["stationIDs"][0] == "stop:2");
  assert(first["filter"][1]["stationIDs"].size() == 2);
  assert(second["filter"][0]["stationIDs"][0] == "stop:6");

  input[0]["label"] = "AAAA";
  assert(!validate_config(input.as<JsonArrayConst>(), clean, field));
  assert(field == "0.label");
  input[0]["label"] = "A";

  input[1]["id"] = "stop:1";
  assert(!validate_config(input.as<JsonArrayConst>(), clean, field));
  assert(field == "1.station");
  input[1]["id"] = "stop:5";

  input[0]["routes"][1]["line"] = "21";
  assert(!validate_config(input.as<JsonArrayConst>(), clean, field));
  assert(field == "0.1.line");
  input[0]["routes"][1]["line"] = "22";

  input[0]["routes"][1]["kind"] = "target";
  assert(!validate_config(input.as<JsonArrayConst>(), clean, field));
  assert(field == "0.1.filter");
  input[0]["routes"][1]["kind"] = "direction";

  input[0]["routes"][0]["stop_ids"][0] = "stop:1";
  assert(!validate_config(input.as<JsonArrayConst>(), clean, field));
  assert(field == "0.0.filter");
}
