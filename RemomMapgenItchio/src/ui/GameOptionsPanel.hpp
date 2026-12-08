#pragma once
// Game options panel for difficulty, magic level, land size, and wizard count.

#include "renderer/Renderer.hpp"
#include "editor/EditorState.hpp"
#include "editor/UndoStack.hpp"

namespace mom {

struct Scenario;

// Game options panel rendered below the tool panel when SETTINGS tool is active.
class GameOptionsPanel {
public:
    static constexpr int WIDTH = 200;

    // Render the game options panel.
    void render(Renderer& renderer, EditorState& state, Scenario& scenario, int window_h);

    // Handle mouse click in the game options panel. Returns true if click was consumed.
    bool handle_click(int mx, int my, EditorState& state, Scenario& scenario, UndoStack& undo);
};

} // namespace mom
