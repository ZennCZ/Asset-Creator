--!strict
-- PropFx · effects runtime for voxel props (shipped with the kit: Rojo syncs tools/roblox/kit to
-- ReplicatedStorage.VoxelAnimalPipeline.BiomeKit, so this is ReplicatedStorage.VoxelAnimalPipeline.BiomeKit.PropFx)
--
-- InstallProp (tools/roblox/InstallProp.luau) builds a prop Model with its effects as data:
--   * ParticleEmitter with Rate > 0 and Enabled          -> always on, nothing to do here
--   * ParticleEmitter disabled + attribute Burst (count) -> fired by PropFx.burst (:Emit(Burst))
--   * Light Enabled + attribute PulsePeriod (seconds)    -> pulses around its base Brightness while started
--   * Light disabled + attribute Flash (seconds)         -> switched on for Flash seconds by PropFx.burst
-- and puts a client Script "PropFxRunner" (RunContext Client) into the model that calls PropFx.start(model) on every
-- client once the model is in the Workspace, so the lantern flicker plays in Play mode without game code.
--
--   local PropFx = require(game.ReplicatedStorage.VoxelAnimalPipeline.BiomeKit.PropFx)
--   local stop = PropFx.start(model)       -- pulse lights + listen for server bursts (the runner already does this)
--   PropFx.burst(model)                    -- every burst emitter and flash light of the prop
--   PropFx.burst(model, "FxOpen")          -- only the effects whose name starts with "FxOpen"
--
-- Opening the Tidewood chest (FxOpenSparkle + FxOpenFlash), from a server Script or a LocalScript:
--   local chest = workspace.TidewoodChest
--   PropFx.burst(chest, "FxOpen")
-- On the server, burst only bumps the model attributes FxBurst (name prefix, "" = all) and FxBurstId; each client's
-- runner fires the effects locally (particles and the flash are drawn on the clients). On a client it fires at once,
-- for this client only. Pulsing runs on the clients only (Brightness changes are not replicated, no network cost).
-- Nothing here needs the animal kit; the pulse matches Animator.luau (base * (0.7 + 0.3 * sin)).

local RunService = game:GetService("RunService")

local PropFx = {}

type Pulse = { light: Light, base: number, period: number }
type State = { pulses: { Pulse }, seed: number, connections: { RBXScriptConnection }, flash: { [Light]: number } }

local TAU = math.pi * 2
local running: { [Model]: State } = {}
local random = Random.new()

local function matches(inst: Instance, prefix: string?): boolean
	return prefix == nil or prefix == "" or string.sub(inst.Name, 1, #prefix) == prefix
end

-- Fires the burst emitters and flash lights of the model on this machine (flash timing kept per model state).
local function fire(model: Model, prefix: string?)
	local state = running[model]
	for _, d in model:GetDescendants() do
		if not matches(d, prefix) then
			continue
		end
		if d:IsA("ParticleEmitter") then
			local burst = d:GetAttribute("Burst")
			if type(burst) == "number" and burst > 0 then
				d:Emit(burst)
			end
		elseif d:IsA("Light") then
			local hold = d:GetAttribute("Flash")
			if type(hold) == "number" then
				local light = d :: Light
				local tokens = if state then state.flash else {}
				local token = (tokens[light] or 0) + 1
				tokens[light] = token
				light.Enabled = true
				task.delay(hold, function()
					if tokens[light] == token then
						light.Enabled = false
					end
				end)
			end
		end
	end
end

-- Starts the client-side effects of a prop: pulsing lights and the bursts the server fires. Returns a stop function
-- (also runs when the model is destroyed). Starting a model twice returns the same stop.
function PropFx.start(model: Model): () -> ()
	local function stop()
		local state = running[model]
		if state == nil then
			return
		end
		running[model] = nil
		for _, c in state.connections do
			c:Disconnect()
		end
		for _, p in state.pulses do
			p.light.Brightness = p.base
		end
	end
	if running[model] then
		return stop
	end
	local state: State = { pulses = {}, seed = random:NextNumber(), connections = {}, flash = {} }
	running[model] = state
	for _, d in model:GetDescendants() do
		local period = d:GetAttribute("PulsePeriod")
		if d:IsA("Light") and type(period) == "number" and period > 0 then
			local light = d :: Light
			table.insert(state.pulses, { light = light, base = light.Brightness, period = period })
		end
	end
	table.insert(state.connections, model:GetAttributeChangedSignal("FxBurstId"):Connect(function()
		local prefix = model:GetAttribute("FxBurst")
		fire(model, if type(prefix) == "string" then prefix else nil)
	end))
	table.insert(state.connections, model.Destroying:Connect(stop))
	if #state.pulses > 0 then
		local t = 0
		table.insert(state.connections, RunService.Heartbeat:Connect(function(dt: number)
			t += dt
			for _, p in state.pulses do
				p.light.Brightness = p.base * (0.7 + 0.3 * math.sin(TAU * (t / p.period + state.seed)))
			end
		end))
	end
	return stop
end

-- Fires the burst emitters (attribute Burst) and flash lights (attribute Flash) whose name starts with `name`
-- (nil or "" = all of them). Server: replicated through the attributes FxBurst / FxBurstId to every client runner.
-- Client: fires at once on this client.
function PropFx.burst(model: Model, name: string?)
	if RunService:IsServer() and not RunService:IsClient() then
		model:SetAttribute("FxBurst", name or "")
		local id = model:GetAttribute("FxBurstId")
		model:SetAttribute("FxBurstId", (if type(id) == "number" then id else 0) + 1)
		return
	end
	fire(model, name)
end

return PropFx
