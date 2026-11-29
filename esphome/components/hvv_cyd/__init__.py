"""ESPHome component for the standalone CYD's Geofox client and settings."""
import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.const import CONF_ID

from esphome.components import esp32, time

DEPENDENCIES = ["esp32", "wifi", "json"]
Cyd = cg.esphome_ns.namespace("hvv_cyd").class_("Cyd", cg.Component)


def web_password(value):
    value = cv.string_strict(value)
    if value and not (16 <= len(value) <= 64 and value.isascii() and value.isalnum()):
        raise cv.Invalid("Use 16–64 ASCII letters or digits for the CYD web password")
    return value


CONFIG_SCHEMA = cv.Schema(
    {
        cv.GenerateID(): cv.declare_id(Cyd),
        cv.Required("clock"): cv.use_id(time.RealTimeClock),
        cv.Required("defaults"): cv.string_strict,
        cv.Optional("web_password", default=""): cv.sensitive(web_password),
    }
).extend(cv.COMPONENT_SCHEMA)


async def to_code(config):
    esp32.include_builtin_idf_component("esp_http_client")
    esp32.include_builtin_idf_component("esp_http_server")
    esp32.require_certificate_bundle()
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    cg.add(var.set_clock(await cg.get_variable(config["clock"])))
    cg.add(var.set_defaults(config["defaults"]))
    cg.add(var.set_web_password(config["web_password"]))
