#pragma once
// Simple immediate-mode UI rendering helpers for panels, buttons, and text.

#include "renderer/Renderer.hpp"
#include <string>

namespace mom {

// Simple UI drawing helpers built on top of Renderer.
class UIRenderer {
public:
    // Draw a panel background.
    static void draw_panel(Renderer& r, int x, int y, int w, int h,
                           uint8_t bg_r = 45, uint8_t bg_g = 45, uint8_t bg_b = 50);

    // Draw a button (highlighted if hovered or selected).
    static void draw_button(Renderer& r, int x, int y, int w, int h,
                            bool selected, bool hovered);

    // Draw a label using colored rectangle (fallback for no font).
    static void draw_label_bar(Renderer& r, int x, int y, int w,
                               uint8_t cr, uint8_t cg, uint8_t cb);

    // Draw a text label at the given position.
    // Falls back to draw_label_bar if font is not available.
    static void draw_label(Renderer& r, int x, int y, const std::string& text,
                           uint8_t cr = 224, uint8_t cg = 224, uint8_t cb = 224);

    // Draw a button with a centered text label.
    static void draw_button_with_label(Renderer& r, int x, int y, int w, int h,
                                       const std::string& label,
                                       bool selected, bool hovered);

    // Draw a horizontal separator line.
    static void draw_separator(Renderer& r, int x, int y, int w);

    // Draw the status bar at the bottom of the window.
    static void draw_status_bar(Renderer& r, int window_w, int window_h,
                                int cursor_wx, int cursor_wy, int plane,
                                float zoom);

    // Draw a temporary status message overlay above the status bar.
    static void draw_status_message(Renderer& r, int window_w, int window_h,
                                    const std::string& message);
};

} // namespace mom
