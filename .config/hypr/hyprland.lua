local config_dir = (os.getenv("HOME") or "") .. "/.config/hypr"
package.path = table.concat({
    config_dir .. "/?.lua",
    config_dir .. "/?/init.lua",
    package.path,
}, ";")

-- Clear cached modules so they re-execute on reload (ensures binds/rules re-register)
for _, mod in ipairs({"monitors", "inputs", "generated.keybinds", "keybind", "windowrules", "animations", "generated.animations", "themes.theme", "generated.glass"}) do
    package.loaded[mod] = nil
end

require("monitors")
require("startup")
require("inputs")
-- generated.keybinds is required before keybind so that a render that does not
-- parse leaves the registry empty and the compositor's emergency binds trip; see
-- .config/hypr/keybind.lua and data/design/keybinds.json -> recovery.
require("generated.keybinds")
require("keybind")
require("windowrules")
require("animations")
require("themes.theme")
-- The session theme pack is generated from ~/.config/iarch/theme.json.
-- It is a runtime file under the user's config tree, not a tracked Lua module.
-- loadfile keeps it optional without adding a dangling require() to the load graph.
local theme_chunk, theme_load_error = loadfile(config_dir .. "/generated/theme.lua")
if theme_chunk then
    local theme_ok, theme_err = pcall(theme_chunk)
    if not theme_ok then
        print("[iarch] generated theme failed; keeping the glass fallback: " .. tostring(theme_err))
    end
elseif theme_load_error then
    print("[iarch] generated theme is not present; keeping the glass fallback")
end

-- Layer rules for every shell surface, generated from the active pack by
-- iarch/cli/gen_layer_rules_lua.py. Optional in exactly the same way the theme is:
-- a session with no generated pack keeps Hyprland's own layer behaviour rather than
-- failing to load. Unlike the theme this must run *after* the theme, because the
-- pack's layer rules are what the shell's frosted surfaces depend on.
local rules_chunk, rules_load_error = loadfile(config_dir .. "/generated/layer-rules.lua")
if rules_chunk then
    local rules_ok, rules_err = pcall(rules_chunk)
    if not rules_ok then
        print("[iarch] generated layer rules failed; surfaces keep the default frost: " .. tostring(rules_err))
    end
elseif rules_load_error then
    print("[iarch] generated layer rules are not present; surfaces keep the default frost")
end

hl.config({
    dwindle = {
        preserve_split = true,
    },
    master = {
        new_status = "master",
    },
    misc = {
        vrr = 0,
        disable_hyprland_logo = true,
        disable_splash_rendering = true,
        force_default_wallpaper = 0,
        anr_missed_pings = 5,
        allow_session_lock_restore = true,
    },
    xwayland = {
        force_zero_scaling = true,
    },
    general = {
        snap = {
            enabled = true,
        },
    },
})
