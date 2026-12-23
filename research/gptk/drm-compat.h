/* Added for HD2 Launcher: libdrm has drmModeGetConnectorTypeName only since 2.4.112. The name is a display label. */
#include <stdint.h>
static inline const char *hd2_connector_name(uint32_t type)
{
    static const char *const names[] = {"Unknown", "VGA", "DVI-I", "DVI-D", "DVI-A", "Composite", "SVIDEO", "LVDS", "Component",
        "DIN", "DP", "HDMI-A", "HDMI-B", "TV", "eDP", "Virtual", "DSI", "DPI", "Writeback", "SPI", "USB"};
    return type < sizeof(names) / sizeof(*names) ? names[type] : 0;
}
#define drmModeGetConnectorTypeName hd2_connector_name
