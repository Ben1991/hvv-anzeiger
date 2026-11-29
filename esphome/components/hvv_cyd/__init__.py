# Copyright (c) 2026 Ben1991
# Licensed under GNU GPLv3 + Commons Clause v1.0 (Source Available).
# Private/DIY use is free. Commercial sale of this software or pre-flashed
# hardware devices by third parties is strictly prohibited.
# All commercial rights reserved by the original author (Ben1991).
# See LICENSE and README.md for full details.

"""ESPHome component for the standalone CYD's Geofox client and settings."""
from pathlib import Path

import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.const import CONF_ID

from esphome.components import esp32, time

DEPENDENCIES = ["esp32", "wifi", "json"]
Cyd = cg.esphome_ns.namespace("hvv_cyd").class_("Cyd", cg.Component)
DEFAULT_WEB_PASSWORD = "hvv-anzeiger"  # noqa: S105 - documented initial password
VERSION_FILE = Path(__file__).resolve().parents[3] / "hvv_display" / "VERSION"
APP_VERSION = VERSION_FILE.read_text(encoding="ascii").strip()


def web_password(value):
    value = cv.string_strict(value)
    if not value:
        return DEFAULT_WEB_PASSWORD
    if value == DEFAULT_WEB_PASSWORD:
        return value
    if value and not (
        12 <= len(value) <= 64 and value.isascii() and value.isprintable()
    ):
        raise cv.Invalid(
            "Use 12–64 printable ASCII characters for the CYD web password"
        )
    return value


CONFIG_SCHEMA = cv.Schema(
    {
        cv.GenerateID(): cv.declare_id(Cyd),
        cv.Required("clock"): cv.use_id(time.RealTimeClock),
        cv.Required("defaults"): cv.string_strict,
        cv.Optional(
            "web_password", default=DEFAULT_WEB_PASSWORD
        ): cv.sensitive(web_password),
    }
).extend(cv.COMPONENT_SCHEMA)


async def to_code(config):
    esp32.include_builtin_idf_component("esp_http_client")
    esp32.include_builtin_idf_component("esp_http_server")
    esp32.require_certificate_bundle()
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    cg.add(var.set_clock(await cg.get_variable(config["clock"])))
    cg.add(var.set_version(APP_VERSION))
    cg.add(var.set_defaults(config["defaults"]))
    cg.add(var.set_web_password(config["web_password"]))
