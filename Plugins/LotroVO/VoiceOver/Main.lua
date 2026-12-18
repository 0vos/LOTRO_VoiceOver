-- ============================================================================
-- LOTRO VoiceOver — Official LOTRO Lua Plugin (Bridge for IndexTTS-2.5 Voice Pack)
--
-- Hooks Turbine.Chat.Received in real time for yellow overhead NPC /say lines
-- (Say / Standard / Narration), strips LOTRO color/markup tags, and writes
-- trigger events via Turbine.PluginData.Save(Account, "VoiceOver_Bridge").
--
-- Commands:
--   /vo on | off           Toggle AI voiceover playback
--   /vo guard on | off     Toggle Official-VO auto-skip guard
--   /vo stop               Stop currently playing clip immediately
--   /vo blacklist          Stop & permanently mark last line as having official VO
--   /vo vol <0-100>        Set playback volume
--   /vo ui                 Show / hide compact HUD bar
--   /vo test               Send a test dialogue line to the companion
--   /vo status             Print current plugin status
-- ============================================================================

import "Turbine";
import "Turbine.UI";
import "Turbine.UI.Lotro";
import "Turbine.Gameplay";

local PLUGIN_NAME = "VoiceOver";
local PLUGIN_VER  = "1.0.0";
local BRIDGE_KEY  = "VoiceOver_Bridge";
local CONFIG_KEY  = "VoiceOver_Config";

-- Safe callback helper (does not overwrite other plugins' handlers)
local function AddCallback(object, event, callback)
    if object[event] == nil then
        object[event] = callback;
    elseif type(object[event]) == "table" then
        table.insert(object[event], callback);
    else
        object[event] = { object[event], callback };
    end
end

local function RemoveCallback(object, event, callback)
    if object[event] == callback then
        object[event] = nil;
    elseif type(object[event]) == "table" then
        for i = #object[event], 1, -1 do
            if object[event][i] == callback then
                table.remove(object[event], i);
            end
        end
    end
end

-- State & persisted config
local state = {
    enabled = true,
    guard = true,
    volume = 90,
    showUI = true,
    uiLeft = 40,
    uiTop = 120,
    seq = 0,
    lastSpeaker = "",
    lastText = "",
    debug = false,
};

local function LoadConfig()
    local ok, data = pcall(function()
        return Turbine.PluginData.Load(Turbine.DataScope.Account, CONFIG_KEY);
    end);
    if ok and type(data) == "table" then
        if data.enabled ~= nil then state.enabled = data.enabled; end
        if data.guard ~= nil then state.guard = data.guard; end
        if type(data.volume) == "number" then state.volume = data.volume; end
        if data.showUI ~= nil then state.showUI = data.showUI; end
        if type(data.uiLeft) == "number" then state.uiLeft = data.uiLeft; end
        if type(data.uiTop) == "number" then state.uiTop = data.uiTop; end
    end
end

local function SaveConfig()
    pcall(function()
        Turbine.PluginData.Save(Turbine.DataScope.Account, CONFIG_KEY, {
            enabled = state.enabled,
            guard   = state.guard,
            volume  = state.volume,
            showUI  = state.showUI,
            uiLeft  = state.uiLeft,
            uiTop   = state.uiTop,
        });
    end);
end

local function Log(msg)
    Turbine.Shell.WriteLine("<rgb=#FFD54F>[VoiceOver]</rgb> " .. tostring(msg));
end

-- Write bridge event to Account-scoped .plugindata for the local companion
local function EmitBridgeEvent(cmd, speaker, text, chatTypeName)
    state.seq = state.seq + 1;
    local payload = {
        seq      = state.seq,
        cmd      = cmd or "play",
        speaker  = speaker or "",
        text     = text or "",
        chatType = chatTypeName or "",
        enabled  = state.enabled,
        guard    = state.guard,
        volume   = state.volume,
        ts       = Turbine.Engine.GetGameTime(),
    };
    pcall(function()
        Turbine.PluginData.Save(Turbine.DataScope.Account, BRIDGE_KEY, payload);
    end);
end

-- Strip LOTRO rich-text tags like <rgb=#FFFF00>...</rgb> or <Examine:...>
local function StripMarkup(s)
    if type(s) ~= "string" then return ""; end
    local cleaned = string.gsub(s, "<[^>]+>", "");
    cleaned = string.gsub(cleaned, "^%s+", "");
    cleaned = string.gsub(cleaned, "%s+$", "");
    return cleaned;
end

-- Parse yellow overhead NPC /say lines:
--   Gandalf says, ''You shall not pass!''
--   Elugor shouts, 'I will see your end, creature!'
--   Pêk-dhug-Bhôd cries, "I can move. I can move."
--   NPC yellow lines have NO [Channel] prefix and contain a speech verb (says/say/shouts/etc.).
local SPEECH_VERBS = {
    "calls out", "says", "say", "shouts", "shout", "yells", "yell",
    "cries", "cry", "whispers", "whisper", "exclaims", "mutters",
    "roars", "snarls", "bellows", "hisses", "growls", "calls", "laughs"
};

local function TrimQuotes(s)
    if not s then return ""; end
    s = string.gsub(s, "^%s+", "");
    s = string.gsub(s, "%s+$", "");
    local inner = string.match(s, "^''(.+)''$");
    if inner then return inner; end
    inner = string.match(s, "^'(.+)'$");
    if inner then return inner; end
    inner = string.match(s, '^"(.+)"$');
    if inner then return inner; end
    return s;
end

local function ParseOverheadSpeech(rawMsg)
    if type(rawMsg) ~= "string" then return nil, nil; end
    -- Skip real player chat immediately (player names carry <Select:IID:...> links)
    if string.find(rawMsg, "<Select:IID:", 1, true) then
        return nil, nil;
    end

    local msg = StripMarkup(rawMsg);
    if msg == "" then return nil, nil; end

    -- Strip ONLY numeric leading timestamp like [12:34] or [12:34:56]
    msg = string.gsub(msg, "^%[%d+:%d+[:%d]*%]%s*", "");
    -- NPC yellow lines have NO [Channel] prefix; skip [World], [Fellowship], [Say], etc.
    if string.find(msg, "^%[") then
        return nil, nil;
    end

    local lowerMsg = string.lower(msg);
    -- Match case-insensitively:
    --   <NPC> says, <dialogue>  |  <NPC> say: <dialogue>  |  <NPC> says to <target>, <dialogue>
    for _, verb in ipairs(SPEECH_VERBS) do
        local patterns = {
            "^(.-)%s+" .. verb .. "%s*[,:]%s*(.+)$",
            "^(.-)%s+" .. verb .. "%s+to%s+[^,:]+[,:]%s*(.+)$",
            "^(.-)%s+" .. verb .. "%s+['\"](.+)['\"]%s*$"
        };
        for _, pat in ipairs(patterns) do
            local s1, s2 = string.match(lowerMsg, pat);
            if s1 and s2 and s1 ~= "" and s2 ~= "" then
                local spk = string.sub(msg, 1, string.len(s1));
                local dlg = string.sub(msg, string.len(msg) - string.len(s2) + 1);
                dlg = TrimQuotes(dlg);
                if dlg ~= "" then
                    return spk, dlg;
                end
            end
        end
    end

    return nil, nil;
end

-- ============================================================================
-- Compact Draggable In-Game HUD Control Bar
-- ============================================================================
local hud = nil;
local btnToggle = nil;
local btnGuard = nil;
local lblStatus = nil;

local function RefreshHUD()
    if not hud then return; end
    if state.enabled then
        btnToggle:SetText("VO: ON");
        btnToggle:SetForeColor(Turbine.UI.Color(0.4, 1.0, 0.4));
    else
        btnToggle:SetText("VO: OFF");
        btnToggle:SetForeColor(Turbine.UI.Color(1.0, 0.4, 0.4));
    end
    if state.guard then
        btnGuard:SetText("Guard: ON");
        btnGuard:SetForeColor(Turbine.UI.Color(0.5, 0.85, 1.0));
    else
        btnGuard:SetText("Guard: OFF");
        btnGuard:SetForeColor(Turbine.UI.Color(0.75, 0.75, 0.75));
    end
    if state.lastText ~= "" then
        local snippet = state.lastSpeaker .. ": " .. state.lastText;
        if string.len(snippet) > 42 then
            snippet = string.sub(snippet, 1, 39) .. "...";
        end
        lblStatus:SetText(snippet);
    else
        lblStatus:SetText("Ready (listening for yellow /say)");
    end
end

local function CreateHUD()
    hud = Turbine.UI.Window();
    hud:SetSize(276, 56);
    hud:SetPosition(state.uiLeft, state.uiTop);
    hud:SetBackColor(Turbine.UI.Color(0.78, 0.07, 0.08, 0.10));
    hud:SetVisible(state.showUI);

    -- Draggable header / background
    local dragging = false;
    local dragX, dragY = 0, 0;
    hud.MouseDown = function(sender, args)
        if args.Button == Turbine.UI.MouseButton.Left then
            dragging = true;
            dragX, dragY = args.X, args.Y;
        end
    end
    hud.MouseMove = function(sender, args)
        if dragging then
            local left = hud:GetLeft() + (args.X - dragX);
            local top  = hud:GetTop()  + (args.Y - dragY);
            hud:SetPosition(left, top);
        end
    end
    hud.MouseUp = function(sender, args)
        if dragging then
            dragging = false;
            state.uiLeft = hud:GetLeft();
            state.uiTop  = hud:GetTop();
            SaveConfig();
        end
    end

    -- Top row buttons
    btnToggle = Turbine.UI.Lotro.Button();
    btnToggle:SetParent(hud);
    btnToggle:SetSize(64, 20);
    btnToggle:SetPosition(6, 6);
    btnToggle.Click = function()
        state.enabled = not state.enabled;
        SaveConfig();
        RefreshHUD();
        EmitBridgeEvent(state.enabled and "enable" or "disable", "", "", "Control");
    end

    btnGuard = Turbine.UI.Lotro.Button();
    btnGuard:SetParent(hud);
    btnGuard:SetSize(78, 20);
    btnGuard:SetPosition(74, 6);
    btnGuard.Click = function()
        state.guard = not state.guard;
        SaveConfig();
        RefreshHUD();
        EmitBridgeEvent("config", "", "", "Control");
    end

    local btnStop = Turbine.UI.Lotro.Button();
    btnStop:SetParent(hud);
    btnStop:SetSize(48, 20);
    btnStop:SetPosition(156, 6);
    btnStop:SetText("Stop");
    btnStop.Click = function()
        EmitBridgeEvent("stop", "", "", "Control");
    end

    local btnBan = Turbine.UI.Lotro.Button();
    btnBan:SetParent(hud);
    btnBan:SetSize(62, 20);
    btnBan:SetPosition(208, 6);
    btnBan:SetText("HasVO");
    btnBan.Click = function()
        if state.lastText ~= "" then
            EmitBridgeEvent("blacklist", state.lastSpeaker, state.lastText, "Control");
            Log("Blacklisted (has official VO): " .. state.lastText);
        end
    end

    -- Bottom row status text
    lblStatus = Turbine.UI.Label();
    lblStatus:SetParent(hud);
    lblStatus:SetSize(264, 20);
    lblStatus:SetPosition(6, 31);
    lblStatus:SetFont(Turbine.UI.Lotro.Font.Verdana12);
    lblStatus:SetForeColor(Turbine.UI.Color(1.0, 0.90, 0.45));
    lblStatus:SetTextAlignment(Turbine.UI.ContentAlignment.MiddleLeft);
    lblStatus:SetMouseVisible(false);

    RefreshHUD();
end

-- ============================================================================
-- Real-time Chat Listener (Yellow Overhead NPC /say)
-- ============================================================================
-- Ignore only player/combat/loot channels so ALL NPC instance channels (Say/Standard/Narration/Quest/etc.) work
local IGNORED_TYPES = {};
if Turbine.ChatType then
    local skip = {
        "World", "Trade", "LFF", "OOC", "Regional", "Kinship", "Fellowship",
        "Raid", "Tell", "Officer", "Tribe", "PlayerCombat", "EnemyCombat",
        "Loot", "SelfLoot", "Advancement", "UserChat1", "UserChat2",
        "UserChat3", "UserChat4", "UserChat5", "UserChat6", "UserChat7", "UserChat8"
    };
    for _, k in ipairs(skip) do
        if Turbine.ChatType[k] then IGNORED_TYPES[Turbine.ChatType[k]] = true; end
    end
end

local function OnChatReceived(sender, args)
    if not state.enabled then return; end
    if not args or not args.Message then return; end
    if IGNORED_TYPES[args.ChatType] then return; end

    local speaker, dialogue = ParseOverheadSpeech(args.Message);
    if state.debug and string.find(string.lower(args.Message), "say", 1, true) then
        Log("[DBG] type=" .. tostring(args.ChatType) .. " matched=" .. tostring(dialogue ~= nil) .. " raw=" .. StripMarkup(args.Message));
    end
    if not speaker or not dialogue then return; end

    state.lastSpeaker = speaker;
    state.lastText = dialogue;
    RefreshHUD();
    EmitBridgeEvent("play", speaker, dialogue, tostring(args.ChatType));
end

-- ============================================================================
-- Slash Commands (/vo)
-- ============================================================================
local voCmd = Turbine.ShellCommand();

function voCmd:GetShortHelp()
    return "Control LOTRO VoiceOver AI voiceover (/vo on|off|guard|stop|blacklist|vol|ui|test|status)";
end

function voCmd:GetHelp()
    return "LOTRO VoiceOver Commands:\n"
        .. "  /vo on | off          Enable or disable AI voiceover\n"
        .. "  /vo guard on | off    Skip AI voiceover if official VO is detected\n"
        .. "  /vo stop              Stop current audio playback\n"
        .. "  /vo blacklist         Stop & permanently skip last line (marks as official VO)\n"
        .. "  /vo vol <0-100>       Set volume\n"
        .. "  /vo ui                Toggle compact HUD bar\n"
        .. "  /vo test              Trigger a test voice line\n"
        .. "  /vo status            Show current settings";
end

function voCmd:Execute(cmd, argsStr)
    local a = string.lower(StripMarkup(argsStr or ""));
    if a == "on" then
        state.enabled = true;
        SaveConfig(); RefreshHUD();
        EmitBridgeEvent("enable", "", "", "Control");
        Log("Voiceover ENABLED.");
    elseif a == "off" then
        state.enabled = false;
        SaveConfig(); RefreshHUD();
        EmitBridgeEvent("disable", "", "", "Control");
        Log("Voiceover DISABLED.");
    elseif a == "guard on" then
        state.guard = true;
        SaveConfig(); RefreshHUD();
        EmitBridgeEvent("config", "", "", "Control");
        Log("Official-VO Guard ENABLED.");
    elseif a == "guard off" then
        state.guard = false;
        SaveConfig(); RefreshHUD();
        EmitBridgeEvent("config", "", "", "Control");
        Log("Official-VO Guard DISABLED.");
    elseif a == "stop" then
        EmitBridgeEvent("stop", "", "", "Control");
        Log("Playback stopped.");
    elseif a == "blacklist" or a == "skip" then
        if state.lastText ~= "" then
            EmitBridgeEvent("blacklist", state.lastSpeaker, state.lastText, "Control");
            Log("Added to Official-VO blacklist: " .. state.lastText);
        else
            Log("No recent line to blacklist.");
        end
    elseif a == "ui" then
        state.showUI = not state.showUI;
        if hud then hud:SetVisible(state.showUI); end
        SaveConfig();
    elseif a == "debug" then
        state.debug = not state.debug;
        Log("Debug logging " .. (state.debug and "ON" or "OFF") .. ".");
    elseif a == "test" then
        state.lastSpeaker = "Pêk-dhug-Bhôd";
        state.lastText = "I can move. I can move.";
        RefreshHUD();
        EmitBridgeEvent("play", state.lastSpeaker, state.lastText, "Test");
        Log("Sent test line to LOTRO VoiceOver Companion.");
    elseif string.sub(a, 1, 4) == "vol " then
        local v = tonumber(string.sub(a, 5));
        if v and v >= 0 and v <= 100 then
            state.volume = math.floor(v);
            SaveConfig();
            EmitBridgeEvent("config", "", "", "Control");
            Log("Volume set to " .. tostring(state.volume) .. "%.");
        else
            Log("Usage: /vo vol <0-100>");
        end
    elseif a == "status" or a == "" then
        Log("v" .. PLUGIN_VER
            .. " | Enabled=" .. tostring(state.enabled)
            .. " | OfficialVO-Guard=" .. tostring(state.guard)
            .. " | Vol=" .. tostring(state.volume) .. "%");
    else
        Log(voCmd:GetShortHelp());
    end
end

-- ============================================================================
-- Initialize & Cleanup
-- ============================================================================
pcall(LoadConfig);
pcall(CreateHUD);
AddCallback(Turbine.Chat, "Received", OnChatReceived);
Turbine.Shell.AddCommand("vo;voiceover", voCmd);
Log("v" .. PLUGIN_VER .. " loaded! Use /vo for commands.");

if plugin then
    plugin.Unload = function()
        RemoveCallback(Turbine.Chat, "Received", OnChatReceived);
        Turbine.Shell.RemoveCommand(voCmd);
        SaveConfig();
        if hud then hud:SetVisible(false); end
    end
end
