--!strict
-- Ultimate Voxel Animal Pack · Animator
--
-- Procedural Idle / Walk / Run for the voxel animal rigs (one Motor6D per part, named like the part).
-- Every frame each joint's Motor6D.Transform is written from the rig type (model attribute "RigType"),
-- the part's role (its name) and the current motion, so nothing has to be uploaded or published.
-- Keyframed clips (Eat / Celebrate / Spawn, stored as KeyframeSequences in the model's "Clips" folder)
-- are sampled by ClipPlayer and blended in here, so they also play without any animation asset IDs.
--
-- Motor6D.Transform does not replicate, so this module runs on the CLIENT (see AnimateClient).
-- Servers and clients drive it through model attributes, which VoxelAnimalKit sets:
--   Motion = "idle" | "walk" | "run", MotionSpeed = studs per second,
--   Clip = clip name, ClipId = number (bump it to restart), ClipLooped = boolean, ClipSpeed = number,
--   TossId = number (Fortune Paw coin flip), Mutation = "Rainbow" (hue cycle).
--
-- Rig types: quadruped, hopper, bird, flopper, biped, swimmer, floater, crawler, serpent, theropod,
-- flyer, statue (longneck uses the quadruped body with a Neck1.. chain).
--
-- v1.1: a model with Clips.Idle / Walk / Run plays them as its motion (looped, crossfaded, Walk / Run faster or
-- slower from MotionSpeed / (WalkClipSpeed or RunClipSpeed * scale), Walk <-> Run keep the step of the cycle);
-- without them the procedural motion above. KeyframeMarker "Fx" (value = name) emits the model's ParticleEmitter
-- <name> (attribute Burst) or flashes its Light <name> (attribute Flash, seconds); markers of the motion clips wait
-- while Eat / Celebrate / Spawn fully covers the motion. Emitters with FxMotion run only in that motion; Lights with
-- PulsePeriod pulse. Mutation = "Spectral" flickers through LocalTransparencyModifier (this client only).
-- detach puts back what the animator changed: joints, FxMotion emitters (off), pulse / flash lights, the flicker.
-- v1.2 (face expressions, models with the attribute FacePart): KeyframeMarker "Face" (value = expression) shows that
-- expression through Animator.setExpression (= Kit.setExpression, set by the kit); a starting action clip shows the
-- face of its last Face marker at or before 0 (else the default), a motion clip entered at time t (a switch, attach)
-- its face at t, and when an action clip ends the motion clip's face comes back. A Mutation change shows the
-- current Expression again; detach shows the default face. Models without FacePart: nothing of this runs.

local ClipPlayer = require(script.Parent.ClipPlayer)

local Animator = {}

export type Mode = "idle" | "walk" | "run"

type Tent = { axis: Vector3, dir: Vector3, index: number }

type Motion = { [string]: ClipPlayer.Parsed } -- idle / walk / run
type Pulse = { light: Light, base: number, period: number }
type MotionFx = { emitter: ParticleEmitter, motion: string? } -- motion = its FxMotion attribute (kept up to date)
type Ghost = { part: BasePart, base: number }

export type Rig = {
	model: Model,
	kind: string,
	motors: { [string]: Motor6D },
	seed: number,
	mode: Mode,
	speed: number,
	phase: number,
	time: number,
	tent: { [string]: Tent },
	tossAt: number?,
	clip: ClipPlayer.Playing?,
	clipId: number,
	tossId: number,
	rainbowParts: { BasePart }?,
	-- v1.1
	motion: Motion?,
	motionMode: Mode,
	motionTime: number,
	motionFresh: boolean, -- the motion clip (re)started at motionTime: a marker exactly there fires on the next step
	fromMode: Mode?, -- crossfade from this clip (it keeps playing) ...
	fromTime: number,
	fromPose: { [string]: CFrame }?, -- ... or from this frozen pose (mode changed again in the middle of a crossfade)
	blend: number, -- 1 = no crossfade
	clipFresh: boolean, -- the action clip just started: a marker at its time 0 fires on the next step
	fx: { [string]: Instance },
	motionFx: { MotionFx },
	pulse: { Pulse },
	flash: { [string]: number },
	spectralParts: { Ghost }?,
	connections: { RBXScriptConnection },
	-- v1.2 face expressions
	face: boolean, -- the model has face expressions (attribute FacePart)
	faceSync: boolean, -- show the motion clip's face at its current time on the next motion step that fires markers
	faceMutation: any, -- the Mutation attribute the face was last shown for
}

local TAU = math.pi * 2
-- sea rigs keep moving while idle (tail beat, pulse, wave): cycles per second when standing still
local IDLE_RATE: { [string]: number } = { swimmer = 0.45, floater = 0.4, serpent = 0.3, flyer = 0.85 }
local WAVE_PERIOD = 1.2 -- seconds per wave of a statue's paw
local TOSS_TIME = 1.1 -- seconds a statue's coin is in the air
local TOSS_HEIGHT = 0.55 -- of the statue's height
local TOSS_FORWARD = 0.15 -- of the statue's height, in front of the face at the top of the flip

Animator.TossTime = TOSS_TIME
-- v1.2: shows a face expression (nil = the default); the kit sets it to Kit.setExpression. nil = faces stay as they are.
Animator.setExpression = nil :: ((Model, string?) -> boolean)?
local MOTION_FADE = 0.25 -- s crossfade between the Idle / Walk / Run clips of a v1.1 model
local WALK_RATE = { 0.6, 1.8 } -- playback speed range of the Walk clip (ground speed / clip speed)
local RUN_RATE = { 0.6, 2.2 }
local LOCOMOTION: { [string]: boolean } = { walk = true, run = true } -- clips that share the step cycle
local SPECTRAL_FLICKER = 0.06 -- the Spectral mutation flickers up to 2x this more see-through than its Transparency
local SPECTRAL_MAX = 0.95 -- never more see-through than this

local rigs: { [Model]: Rig } = {}

local function rad(d: number): number
	return math.rad(d)
end

local function pose(x: number, y: number, z: number, rx: number, ry: number, rz: number): CFrame
	return CFrame.new(x, y, z) * CFrame.Angles(rad(rx), rad(ry), rad(rz))
end

-- Short pulse (0..1) a few times per minute, different per seed: ear flicks, head turns.
local function pulse(t: number, rate: number, seed: number): number
	local s = math.sin(TAU * (t * rate + seed))
	return if s > 0 then s ^ 10 else 0
end

local function sideOf(name: string): number
	local last = string.sub(name, -1)
	return if last == "L" then -1 elseif last == "R" then 1 else 0
end

local function legOffset(name: string): number
	-- four-beat walk: back-left 0, front-left 0.25, back-right 0.5, front-right 0.75
	if name == "LegBL" then
		return 0
	elseif name == "LegFL" then
		return 0.25
	elseif name == "LegBR" then
		return 0.5
	elseif name == "LegFR" then
		return 0.75
	elseif name == "LegL" or name == "FootL" then
		return 0
	elseif name == "LegR" or name == "FootR" then
		return 0.5
	end
	return 0
end

local function num(model: Model, attr: string, default: number): number
	local v = model:GetAttribute(attr)
	return if type(v) == "number" then v else default
end

-- Shown height of the rig in studs (follows Model:ScaleTo).
local function heightOf(model: Model): number
	return num(model, "RestHeight", 1.5) * model:GetScale()
end

-- Levitation in studs (sea monsters and spirits float; follows Model:ScaleTo).
local function hoverOf(model: Model): number
	return num(model, "RestHover", 0) * model:GetScale()
end

-- Idle / Walk / Run KeyframeSequences of a v1.1 model, or nil (v1.0 models: procedural motion).
local function motionClips(model: Model): Motion?
	local idle = ClipPlayer.find(model, "Idle")
	local walk = ClipPlayer.find(model, "Walk")
	local run = ClipPlayer.find(model, "Run")
	if idle and walk and run then
		return { idle = ClipPlayer.parse(idle), walk = ClipPlayer.parse(walk), run = ClipPlayer.parse(run) }
	end
	return nil
end

-- Effect instances of a model: Fx* emitters / lights by name, motion-gated emitters (their FxMotion is read once and
-- kept up to date by a signal, the connections go to `connections`), pulsing lights with their own brightness.
local function scanFx(model: Model, connections: { RBXScriptConnection }): ({ [string]: Instance }, { MotionFx }, { Pulse })
	local byName: { [string]: Instance } = {}
	local moving: { MotionFx } = {}
	local pulses: { Pulse } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("ParticleEmitter") or d:IsA("Light") then
			if string.sub(d.Name, 1, 2) == "Fx" and byName[d.Name] == nil then
				byName[d.Name] = d
			end
			local gate = d:GetAttribute("FxMotion")
			if d:IsA("ParticleEmitter") and type(gate) == "string" then
				local emitter = d :: ParticleEmitter
				local entry: MotionFx = { emitter = emitter, motion = gate }
				table.insert(moving, entry)
				table.insert(connections, emitter:GetAttributeChangedSignal("FxMotion"):Connect(function()
					local v = emitter:GetAttribute("FxMotion")
					entry.motion = if type(v) == "string" then v else nil
				end))
			end
			local period = d:GetAttribute("PulsePeriod")
			if d:IsA("Light") and type(period) == "number" and period > 0 then
				local light = d :: Light
				table.insert(pulses, { light = light, base = light.Brightness, period = period })
			end
		end
	end
	return byName, moving, pulses
end

-- One joint's offset for the current state. h = shown height (studs), m = 0..1 movement amount.
local function jointPose(r: Rig, name: string, t: number, p: number, m: number, running: boolean, h: number): CFrame
	local kind = r.kind
	local seed = r.seed
	local side = sideOf(name)
	local breathe = math.sin(TAU * (t / 3.6 + seed))
	local amp = if running then 1.35 else 1

	if kind == "statue" then
		local wave = math.sin(TAU * (t / WAVE_PERIOD + seed))
		if name == "Cushion" then
			return CFrame.identity
		elseif name == "Body" then
			return pose(0, breathe * 0.008 * h, 0, breathe * 1, 0, wave * 1.5)
		elseif name == "Head" then
			local look = math.sin(t * 0.4 + seed * 9) * 7
			return pose(0, 0, 0, math.sin(t * 0.33 + seed * 5) * 3, look, -wave * 4)
		elseif name == "WavePaw" then
			return pose(0, 0, 0, -(5 + 30 * wave), 0, 0)
		elseif name == "CoinPaw" then
			return pose(0, 0, 0, breathe * 2, 0, 0)
		elseif name == "Coin" then
			local since = if r.tossAt then t - r.tossAt else math.huge
			if since >= 0 and since < TOSS_TIME then
				local u = since / TOSS_TIME
				local arc = 4 * u * (1 - u)
				return CFrame.new(0, arc * TOSS_HEIGHT * h, -math.sqrt(arc) * TOSS_FORWARD * h) * CFrame.Angles(0, u * TAU * 2, 0)
			end
			return CFrame.identity
		end
	elseif kind == "hopper" then
		local air = if p < 0.6 then math.sin(math.pi * p / 0.6) else 0
		local push = if p < 0.6 then math.cos(math.pi * p / 0.6) else 1
		local carrier = if r.motors.LeafSeat then "LeafSeat" else "Body"
		if name == carrier then
			local idle = if carrier == "Body" then breathe else 0
			local y = air * 0.32 * h * amp * m + idle * 0.012 * h * (1 - m)
			return pose(0, y, 0, push * 9 * m + idle * 1.5 * (1 - m), 0, 0)
		elseif name == "Body" then
			return pose(0, breathe * 0.012 * h * (1 - m), 0, breathe * 1.5 * (1 - m) - push * 3 * m, 0, 0)
		elseif name == "LegFL" or name == "LegFR" or name == "ArmL" or name == "ArmR" then
			return pose(0, 0, 0, air * 30 * m, 0, 0)
		elseif name == "LegBL" or name == "LegBR" or name == "LegL" or name == "LegR" then
			return pose(0, 0, 0, -air * 38 * m + (1 - air) * 4 * m, 0, 0)
		end
	elseif kind == "biped" then
		if name == "Body" then
			local bob = (1 - math.cos(TAU * p * 2)) * 0.5
			local y = bob * 0.05 * h * m * amp + breathe * 0.012 * h * (1 - m)
			return pose(0, y, 0, breathe * 1.5 * (1 - m) - 3 * m, 0, math.sin(TAU * p) * 3 * m)
		elseif name == "LegL" or name == "LegR" then
			return pose(0, 0, 0, math.sin(TAU * (p + legOffset(name))) * 26 * m * amp, 0, 0)
		elseif name == "ArmL" or name == "ArmR" then
			local walk = math.sin(TAU * (p + (if side < 0 then 0.25 else 0.75))) * 26 * m * amp
			local lift = pulse(t, 0.06, seed + (if side < 0 then 0.5 else 0)) * 48 * (1 - m)
			local sway = (breathe * 2 + 3) * (1 - m)
			return pose(0, 0, 0, walk + lift, 0, side * sway)
		elseif name == "HandL" or name == "HandR" then
			local walk = math.sin(TAU * (p + (if side < 0 then 0.25 else 0.75))) * 26 * m * amp
			return pose(0, 0, 0, -walk * 0.55, 0, 0)
		end
	elseif kind == "swimmer" then
		local beat = 0.6 + 0.6 * m * amp
		if name == "Body" then
			local y = math.sin(TAU * (t * 0.3 + seed)) * 0.015 * h
			return pose(0, y, 0, math.sin(TAU * (t * 0.21 + seed)) * 2, math.sin(TAU * p) * 3 * beat, math.sin(TAU * p + 1.2) * 2)
		elseif name == "Head" then
			local look = math.sin(t * 0.45 + seed * 9) * 6 * (1 - m)
			return pose(0, 0, 0, math.sin(t * 0.37 + seed * 5) * 2, -math.sin(TAU * p) * 3 * beat + look, 0)
		elseif string.sub(name, 1, 4) == "Tail" then
			local link = tonumber(string.sub(name, 5, 5)) or 1
			return pose(0, 0, 0, 0, math.sin(TAU * p - link * 0.9) * (7 + 4 * link) * beat, 0)
		elseif name == "FinL" or name == "FinR" then
			local flap = math.sin(TAU * p + 0.8) * 14 * (0.5 + 0.5 * m) + 4
			return pose(0, 0, 0, math.sin(TAU * p) * 8, 0, side * flap)
		elseif name == "WingL" or name == "WingR" then
			local flap = math.sin(TAU * p) * 26 * (0.6 + 0.4 * m) + 3
			return pose(0, 0, 0, 0, 0, side * flap)
		elseif string.sub(name, 1, 7) == "Flipper" then
			local front = string.sub(name, 8, 8) == "F"
			local stroke = math.sin(TAU * p + (if front then 0 else math.pi)) * (if front then 28 else 16) * (0.5 + 0.5 * m)
			return pose(0, 0, 0, stroke, 0, side * (8 + stroke * 0.3))
		end
	elseif kind == "floater" then
		local open = 0.5 + 0.5 * math.cos(TAU * p)
		if name == "Body" then
			local y = (0.5 + 0.5 * math.sin(TAU * p)) * 0.035 * h
			return pose(0, y, 0, -6 * m + math.sin(TAU * (t * 0.2 + seed)) * 2, math.sin(TAU * (t * 0.13 + seed)) * 6, math.sin(TAU * (t * 0.17 + seed)) * 2)
		end
		local info = r.tent[name]
		if info then
			local tip = string.sub(name, -1) == "b"
			local spread = (6 + 14 * open) * (if tip then 0.6 else 1)
			local wave = math.sin(TAU * p + info.index * 0.8 + t * 0.6) * (if tip then 12 else 7)
			return CFrame.fromAxisAngle(info.axis, rad(spread)) * CFrame.fromAxisAngle(info.dir, rad(wave)) * CFrame.Angles(rad(-16 * m), 0, 0)
		elseif string.sub(name, 1, 4) == "Tail" then
			local link = tonumber(string.sub(name, 5, 5)) or 1
			return pose(0, 0, 0, math.cos(TAU * p - link * 0.8) * 7, math.sin(TAU * p - link * 0.8) * (9 + 4 * link), 0)
		end
	elseif kind == "crawler" then
		local legN = tonumber(string.sub(name, 4, 4))
		if name == "Body" then
			local bob = (1 - math.cos(TAU * p * 2)) * 0.5
			return pose(0, bob * 0.03 * h * m + breathe * 0.01 * h * (1 - m), 0, breathe * 1.2 * (1 - m), 0, math.sin(TAU * p) * 2 * m)
		elseif string.sub(name, 1, 3) == "Leg" and legN and side ~= 0 then
			local off = ((legN + (if side > 0 then 1 else 0)) % 2) * 0.5
			local swing = math.sin(TAU * (p + off)) * m * amp
			local lift = math.max(0, math.cos(TAU * (p + off))) * m
			return pose(0, 0, 0, swing * 10, side * swing * 16, side * lift * 14)
		elseif name == "LegFL" or name == "LegFR" or name == "LegBL" or name == "LegBR" then
			return pose(0, 0, 0, math.sin(TAU * (p + legOffset(name))) * 24 * m * amp, 0, 0)
		elseif name == "ClawL" or name == "ClawR" then
			local lift = pulse(t, 0.09, seed + side * 0.3) * 24 * (1 - m)
			return pose(0, 0, 0, lift + math.sin(TAU * p) * 6 * m + breathe * 2, side * (breathe * 3), 0)
		elseif name == "PincerL" or name == "PincerR" then
			return pose(0, 0, 0, -pulse(t, 0.31, seed + side * 0.2) * 22 - 3, 0, 0)
		end
	elseif kind == "serpent" then
		local beat = 0.7 + 0.5 * m * amp
		if name == "Body" then
			local y = math.sin(TAU * (t * 0.25 + seed)) * 0.02 * h
			return pose(0, y, 0, math.sin(TAU * p * 0.5) * 3, math.sin(TAU * p) * 5 * beat, 0)
		elseif string.sub(name, 1, 3) == "Seg" then
			local link = tonumber(string.sub(name, 4, 4)) or 1
			return pose(0, 0, 0, math.sin(TAU * p * 0.5 - link * 0.7) * 6, math.sin(TAU * p - link * 0.9) * 11 * beat, 0)
		elseif name == "Head" then
			local look = math.sin(t * 0.45 + seed * 9) * 10 * (1 - m)
			return pose(0, 0, 0, math.sin(t * 0.37 + seed * 5) * 3, -math.sin(TAU * p) * 5 * beat + look, 0)
		end
	elseif kind == "theropod" then
		if name == "Body" then
			local bob = (1 - math.cos(TAU * p * 2)) * 0.5
			local y = bob * 0.04 * h * m * amp + breathe * 0.01 * h * (1 - m)
			return pose(0, y, 0, breathe * 1.5 * (1 - m) - (if running then 6 else 3) * m, math.sin(TAU * p) * 3 * m, math.sin(TAU * p) * 2.5 * m)
		elseif name == "LegL" or name == "LegR" or name == "FootL" or name == "FootR" then
			return pose(0, 0, 0, math.sin(TAU * (p + legOffset(name))) * 30 * m * amp, 0, 0)
		elseif string.sub(name, 1, 4) == "Tail" then
			local link = tonumber(string.sub(name, 5, 5)) or 1
			local idle = math.sin(t * 1.5 + seed * 3 - (link - 1) * 0.6) * (4 + 2 * link) * (1 - m)
			local counter = -math.sin(TAU * p - (link - 1) * 0.5) * (4 + 3 * link) * m
			return pose(0, 0, 0, (if running then 3 else 1) * m, idle + counter, 0)
		elseif name == "ArmL" or name == "ArmR" then
			return pose(0, 0, 0, math.sin(t * 1.1 + seed * 7 + side) * 6 - math.sin(TAU * (p + (if side < 0 then 0.5 else 0))) * 10 * m, 0, side * (breathe * 2 + 2))
		end
	elseif kind == "flyer" then
		local power = 0.75 + 0.25 * m * amp
		if name == "Body" then
			local y = math.cos(TAU * p) * 0.03 * h
			return pose(0, y, 0, math.sin(TAU * (t * 0.19 + seed)) * 2 - 5 * m, math.sin(TAU * (t * 0.11 + seed)) * 3, math.sin(TAU * (t * 0.15 + seed)) * 2)
		elseif string.sub(name, 1, 7) == "WingTip" then
			return pose(0, 0, 0, 0, 0, side * math.sin(TAU * p - 1.1) * 24 * power)
		elseif string.sub(name, 1, 5) == "Wing2" then
			return pose(0, 0, 0, math.sin(TAU * p + 3.3) * 4, 0, side * (math.sin(TAU * p + 2.2) * 22 * power + 4))
		elseif name == "WingL" or name == "WingR" then
			return pose(0, 0, 0, math.sin(TAU * p + 1.2) * 5, 0, side * (math.sin(TAU * p) * 26 * power + 6))
		elseif string.sub(name, 1, 3) == "Leg" or string.sub(name, 1, 4) == "Foot" then
			return pose(0, 0, 0, math.sin(t * 1.3 + seed * 5 + side) * 5 - 10 * m, 0, 0)
		end
	elseif kind == "bird" then
		local s = math.sin(TAU * p)
		if name == "Body" then
			local y = math.abs(s) * 0.05 * h * m + breathe * 0.012 * h * (1 - m)
			return pose(0, y, 0, -4 * m * amp, 0, s * 9 * m)
		elseif name == "LegL" or name == "LegR" or name == "FootL" or name == "FootR" then
			return pose(0, 0, 0, math.sin(TAU * (p + legOffset(name))) * 32 * m * amp, 0, 0)
		elseif string.sub(name, 1, 4) == "Wing" or string.sub(name, 1, 7) == "Flipper" then
			local flap = if running then math.sin(TAU * p * 2) * 28 else math.sin(TAU * (t * 0.6 + seed)) * 4 + s * 8 * m
			return pose(0, 0, 0, 0, 0, -side * (flap + 6 * m))
		end
	elseif kind == "flopper" then
		local s = math.sin(TAU * p)
		if name == "BodyFront" or name == "Body" then
			return pose(0, math.max(0, s) * 0.14 * h * m + breathe * 0.012 * h * (1 - m), 0, s * 10 * m, 0, 0)
		elseif name == "BodyBack" then
			return pose(0, 0, 0, -math.sin(TAU * (p + 0.2)) * 14 * m, 0, 0)
		elseif string.sub(name, 1, 7) == "Flipper" then
			return pose(0, 0, 0, math.sin(TAU * p) * 30 * m + breathe * 3, 0, -side * (6 + math.cos(TAU * p) * 10 * m))
		end
	else -- quadruped (and longneck)
		if name == "Body" then
			local bob = (1 - math.cos(TAU * p * 2)) * 0.5
			local y = bob * 0.045 * h * m * amp + breathe * 0.01 * h * (1 - m)
			return pose(0, y, 0, breathe * 1.2 * (1 - m), 0, math.sin(TAU * p) * 2.5 * m)
		elseif string.sub(name, 1, 3) == "Leg" then
			return pose(0, 0, 0, math.sin(TAU * (p + legOffset(name))) * 28 * m * amp, 0, 0)
		end
	end

	-- shared roles
	if name == "Head" or name == "Neck" then
		local look = math.sin(t * 0.45 + seed * 9) * 14 * (1 - m)
		local nod = math.sin(t * 0.37 + seed * 5) * 4 * (1 - m) - math.sin(TAU * p * 2) * 3 * m
		local turn = pulse(t, 0.07, seed) * 18 * (1 - m)
		return pose(0, 0, 0, nod, look + turn, 0)
	elseif string.sub(name, 1, 4) == "Neck" then
		local link = tonumber(string.sub(name, 5, 5)) or 1
		local lag = (link - 1) * 0.5
		local sway = math.sin(t * 0.4 + seed * 9 - lag) * 7 * (1 - 0.5 * m)
		local nod = math.sin(t * 0.31 + seed * 5 - lag) * 3 - math.sin(TAU * p * 2 - lag) * 2 * m
		return pose(0, 0, 0, nod, sway, 0)
	elseif string.sub(name, 1, 3) == "Ear" then
		local flick = pulse(t, 0.23, seed + side * 0.31) * 16
		return pose(0, 0, 0, -math.sin(TAU * p * 2) * 6 * m, 0, -side * (flick + breathe * 2))
	elseif string.sub(name, 1, 4) == "Tail" then
		local link = tonumber(string.sub(name, 5, 5)) or 1
		local lag = (link - 1) * 0.6
		local wag = math.sin(t * (if m > 0.1 then 9 else 3.2) + seed * 3 - lag) * (8 + 10 * m) * (1 + (link - 1) * 0.4)
		if name == "TailFlipper" then
			return pose(0, 0, 0, math.sin(TAU * p + 1) * 14 * m + breathe * 3, wag * 0.5, 0)
		end
		return pose(0, 0, 0, 4 * m, wag, 0)
	elseif string.sub(name, 1, 5) == "Trunk" then
		local link = tonumber(string.sub(name, 6, 6)) or 1
		local lag = (link - 1) * 0.7
		return pose(0, 0, 0, math.sin(t * 1.1 + seed - lag) * 6 * link + math.sin(TAU * p - lag) * 8 * m, math.sin(t * 0.7 + seed - lag) * 7 * link, 0)
	elseif name == "Scarf" then
		return pose(0, 0, 0, -6 * m, 0, math.sin(t * 2.2 + seed) * 3 + math.sin(TAU * p) * 6 * m)
	elseif name == "ThroatSac" then
		local puff = pulse(t, 0.14, seed) * (1 - m)
		return pose(0, -0.012 * h * puff, -0.04 * h * puff, 0, 0, 0)
	elseif name == "Nightcap" or name == "LeafCrown" then
		return pose(0, 0, 0, breathe * 3 - 5 * m, 0, math.sin(t * 0.9 + seed * 4) * 4 + math.sin(TAU * p) * 6 * m)
	elseif name == "Jaw" then
		return pose(0, 0, 0, -3 - pulse(t, 0.16, seed + 0.4) * 16 - math.max(0, math.sin(TAU * p * 2)) * 4 * m, 0, 0)
	elseif name == "WingL" or name == "WingR" or name == "FinL" or name == "FinR" then
		local wing = string.sub(name, 1, 4) == "Wing"
		local flap = math.sin(TAU * (t * (0.45 + 0.8 * m) + seed)) * (if wing then 12 + 14 * m else 8) + 4
		return pose(0, 0, 0, 0, 0, side * flap)
	elseif name == "ArmL" or name == "ArmR" then
		return pose(0, 0, 0, math.sin(t * 0.8 + seed * 7 + side) * 5 + math.sin(TAU * p) * 8 * m, 0, side * (breathe * 2 + 2))
	elseif name == "Halo" then
		return CFrame.Angles(0, 0, (t * 0.35 + seed) % 1 * TAU)
	elseif name == "Spinner" then
		return CFrame.Angles(0, (t * 0.5 + seed) % 1 * TAU, 0)
	elseif name == "Lid" then
		return pose(0, 0, 0, 8 + pulse(t, 0.08, seed) * 34, 0, 0)
	elseif string.sub(name, 1, 7) == "Antenna" or name == "EyeL" or name == "EyeR" then
		return pose(0, 0, 0, math.sin(t * 1.9 + seed * 5 + side) * 6, 0, side * (math.sin(t * 1.3 + seed * 3) * 7 + 3))
	elseif string.sub(name, 1, 4) == "Lure" then
		local link = tonumber(string.sub(name, 5, 5)) or 1
		return pose(0, 0, 0, math.sin(t * 1.4 + seed * 4 - link * 0.6) * 7, 0, math.sin(t * 1.1 + seed * 2 - link * 0.6) * 5)
	end
	return CFrame.identity
end

-- Exposed for tools that bake the procedural motion (e.g. exporting to FBX / GLB).
Animator.jointPose = jointPose

local function readMode(model: Model): Mode
	local v = model:GetAttribute("Motion")
	if v == "walk" or v == "run" then
		return v
	end
	return "idle"
end

-- v1.2: the expression a clip shows at time t: the value of its last "Face" marker at or before t (nil = the default).
local function faceAt(parsed: ClipPlayer.Parsed, t: number): string?
	local found: string? = nil
	for _, m in parsed.markers do -- sorted by time
		if m.time > t + 1e-4 then
			break
		end
		if m.name == "Face" then
			found = m.value
		end
	end
	return found
end

-- v1.2: shows a face expression on a rig with a face (nil = the default).
local function showFace(r: Rig, name: string?)
	local set = Animator.setExpression
	if r.face and set then
		set(r.model, name)
	end
end

-- Starts a clip if the model's ClipId attribute changed since the last frame.
local function syncClip(r: Rig)
	local model = r.model
	local id = num(model, "ClipId", 0)
	if id ~= r.clipId then
		r.clipId = id
		local name = model:GetAttribute("Clip")
		if type(name) == "string" and name ~= "" then
			local looped = model:GetAttribute("ClipLooped") == true
			r.clip = ClipPlayer.start(model, name, looped, num(model, "ClipSpeed", 1))
			r.clipFresh = r.clip ~= nil
			local started = r.clip
			if started and r.face then
				showFace(r, faceAt(started.parsed, 0)) -- no Face marker at its start: the default face
			end
		elseif r.clip then
			ClipPlayer.stop(r.clip)
		end
	end
	local toss = num(model, "TossId", 0)
	if toss ~= r.tossId then
		r.tossId = toss
		if toss ~= 0 then
			r.tossAt = r.time
		end
	end
end

-- A clip marker "Fx": emit the named ParticleEmitter (attribute Burst) or flash the named Light (attribute Flash).
-- v1.2: a marker "Face" shows the named expression (models with a face).
local function fireFx(r: Rig, marker: ClipPlayer.Marker)
	if marker.name == "Face" then
		showFace(r, marker.value)
		return
	end
	if marker.name ~= "Fx" then
		return
	end
	local inst = r.fx[marker.value]
	if inst == nil then
		return
	end
	if inst:IsA("ParticleEmitter") then
		local burst = inst:GetAttribute("Burst")
		inst:Emit(if type(burst) == "number" then burst else 10)
	elseif inst:IsA("Light") then
		local light = inst :: Light
		local token = (r.flash[marker.value] or 0) + 1
		r.flash[marker.value] = token
		light.Enabled = true
		local hold = light:GetAttribute("Flash")
		task.delay(if type(hold) == "number" then hold else 0.4, function()
			if r.flash[marker.value] == token then
				light.Enabled = false
			end
		end)
	end
end

-- Playback speed of the current motion clip: Walk / Run follow the ground speed, Idle plays at 1x.
local function motionRate(r: Rig): number
	if r.mode == "idle" or r.speed <= 0 then
		return 1
	end
	local nominal = num(r.model, if r.mode == "run" then "RunClipSpeed" else "WalkClipSpeed", 0) * r.model:GetScale()
	if nominal <= 0 then
		return 1
	end
	local range = if r.mode == "run" then RUN_RATE else WALK_RATE
	return math.clamp(r.speed / nominal, range[1], range[2])
end

local function wrap(t: number, length: number): number
	return if length > 0 then t % length else t
end

-- The motion pose of one joint: the current clip, crossfaded from the previous clip or a frozen pose.
local function motionPose(r: Rig, motion: Motion, name: string, scale: number): CFrame
	local cf = ClipPlayer.sampleAt(motion[r.motionMode], name, r.motionTime, scale, true)
	if r.blend < 1 then
		local fromMode = r.fromMode
		local fromPose = r.fromPose
		local from: CFrame? = nil
		if fromMode then
			from = ClipPlayer.sampleAt(motion[fromMode], name, r.fromTime, scale, true)
		elseif fromPose then
			from = fromPose[name]
		end
		if from then
			cf = from:Lerp(cf, r.blend)
		end
	end
	return cf
end

-- Switches the motion clip to r.mode. Walk <-> Run keep the step of the cycle (the same normalized time); Idle and
-- a clip entered from Idle start at 0. A switch in the middle of a crossfade goes on from the pose shown now: back to
-- the clip it was fading from it swaps the two, to a third clip it fades from a frozen copy of the shown pose.
local function switchMotion(r: Rig, motion: Motion, scale: number)
	local oldMode, oldTime = r.motionMode, r.motionTime
	local newTime = 0
	local fresh = false
	if r.blend < 1 and r.fromMode == r.mode then
		newTime = wrap(r.fromTime, motion[r.mode].length)
		r.fromMode, r.fromTime = oldMode, oldTime
		r.blend = 1 - r.blend
	else
		if r.blend < 1 then
			local snap = r.fromPose or {}
			for name in r.motors do
				snap[name] = motionPose(r, motion, name, scale) -- reads only snap[name] itself, so in place is fine
			end
			r.fromPose, r.fromMode = snap, nil
		else
			r.fromMode, r.fromTime, r.fromPose = oldMode, oldTime, nil
		end
		r.blend = 0
		local oldLength = motion[oldMode].length
		if LOCOMOTION[oldMode] and LOCOMOTION[r.mode] and oldLength > 0 then
			newTime = wrap(oldTime, oldLength) / oldLength * motion[r.mode].length
		else
			fresh = true
		end
	end
	r.motionMode, r.motionTime = r.mode, newTime
	r.motionFresh = fresh
	if r.face then
		r.faceSync = true -- the new motion clip's face at newTime
	end
end

-- fire = false while an action clip fully covers the motion: its markers are skipped (time still runs).
-- v1.2: Face markers of the motion clip also wait while any action clip plays.
local function advanceMotion(r: Rig, motion: Motion, dt: number, scale: number, fire: boolean)
	if r.mode ~= r.motionMode then
		switchMotion(r, motion, scale)
	end
	local cur = motion[r.motionMode]
	local before = r.motionTime
	local after = before + dt * motionRate(r)
	if fire then
		-- v1.2: while an action clip plays (also fading in or out) it owns the face: motion Face markers wait
		local faceFree = r.clip == nil
		if r.faceSync and faceFree then
			r.faceSync = false
			showFace(r, faceAt(cur, before))
		end
		for _, mk in ClipPlayer.markersBetween(cur, before, after, r.motionFresh, true) do
			if faceFree or mk.name ~= "Face" then
				fireFx(r, mk)
			end
		end
	end
	r.motionFresh = false
	r.motionTime = wrap(after, cur.length)
	if r.blend < 1 then
		r.blend = math.min(1, r.blend + dt / MOTION_FADE)
		local fromMode = r.fromMode
		if fromMode then
			local fromLength = motion[fromMode].length
			if LOCOMOTION[fromMode] and LOCOMOTION[r.motionMode] and cur.length > 0 then
				-- in step with the clip it fades to, so the feet of both agree
				r.fromTime = r.motionTime / cur.length * fromLength
			else
				r.fromTime = wrap(r.fromTime + dt, fromLength)
			end
		end
		if r.blend >= 1 then
			r.fromMode, r.fromPose = nil, nil
		end
	end
end

local function updateFx(r: Rig)
	for _, f in r.motionFx do
		local gate = f.motion
		if gate then
			local on = gate == r.mode
			if f.emitter.Enabled ~= on then
				f.emitter.Enabled = on
			end
		end
	end
	for _, p in r.pulse do
		p.light.Brightness = p.base * (0.7 + 0.3 * math.sin(TAU * (r.time / p.period + r.seed)))
	end
end

-- Registers a rigged model (needs Motor6Ds). Returns nil for models without joints.
function Animator.attach(model: Model): Rig?
	local existing = rigs[model]
	if existing then
		return existing
	end
	local motors: { [string]: Motor6D } = {}
	for _, d in model:GetDescendants() do
		if d:IsA("Motor6D") and d.Part1 then
			motors[(d.Part1 :: BasePart).Name] = d
		end
	end
	if next(motors) == nil then
		return nil
	end
	-- tentacles (Tent1..Tent8, tips Tent1b): open outward from the body, away from where they attach
	local tent: { [string]: Tent } = {}
	for name, motor in motors do
		local n = string.match(name, "^Tent(%d+)b?$")
		if n then
			local base = if string.sub(name, -1) == "b" then motors["Tent" .. n] else motor
			local at = (base or motor).C0.Position
			local flat = Vector3.new(at.X, 0, at.Z)
			local index = tonumber(n) or 1
			local dir = if flat.Magnitude > 1e-3 then flat.Unit else Vector3.new(math.cos(index * 0.785), 0, math.sin(index * 0.785))
			tent[name] = { axis = dir:Cross(Vector3.yAxis), dir = dir, index = index }
		end
	end
	local seedAttr = model:GetAttribute("Seed")
	local seed = if type(seedAttr) == "number" then seedAttr else math.random(1, 100000)
	local rig = model:GetAttribute("RigType")
	local connections: { RBXScriptConnection } = {}
	local fx, motionFx, pulse = scanFx(model, connections)
	local motion = motionClips(model)
	local mode = readMode(model)
	-- a herd does not idle in sync: start somewhere inside the clip (wrapped, so no marker fires early)
	local offset = (seed % 53) * 0.37
	local r: Rig = {
		model = model,
		kind = if type(rig) == "string" then rig else "quadruped",
		motors = motors,
		seed = (seed % 997) / 997,
		mode = mode,
		speed = num(model, "MotionSpeed", 0),
		phase = (seed % 101) / 101,
		time = offset,
		tent = tent,
		tossAt = nil,
		clip = nil,
		clipId = num(model, "ClipId", 0),
		tossId = num(model, "TossId", 0),
		rainbowParts = nil,
		motion = motion,
		motionMode = mode,
		motionTime = if motion then wrap(offset, motion[mode].length) else offset,
		motionFresh = true,
		fromMode = nil,
		fromTime = 0,
		fromPose = nil,
		blend = 1,
		clipFresh = false,
		fx = fx,
		motionFx = motionFx,
		pulse = pulse,
		flash = {},
		spectralParts = nil,
		connections = connections,
		face = type(model:GetAttribute("FacePart")) == "string",
		faceSync = false,
		faceMutation = model:GetAttribute("Mutation"),
	}
	r.faceSync = r.face -- the motion clip's face at its start offset on the first step
	rigs[model] = r
	return r
end

-- Unregisters a rig and puts back what the animator changed: joints, FxMotion emitters (off, as authored), the
-- brightness of pulsing lights, flashing lights (off) and the Spectral flicker.
function Animator.detach(model: Model)
	local r = rigs[model]
	if r == nil then
		return
	end
	rigs[model] = nil
	for _, motor in r.motors do
		if motor.Parent then
			motor.Transform = CFrame.identity
		end
	end
	for _, c in r.connections do
		c:Disconnect()
	end
	table.clear(r.connections)
	for _, f in r.motionFx do
		if f.emitter.Enabled then
			f.emitter.Enabled = false
		end
	end
	for _, p in r.pulse do
		p.light.Brightness = p.base
	end
	for name in r.flash do
		local inst = r.fx[name]
		if inst and inst:IsA("Light") then
			local light = inst :: Light
			if light.Enabled then
				light.Enabled = false
			end
		end
	end
	table.clear(r.flash) -- a pending flash sees its token gone and leaves the light alone
	local ghosts = r.spectralParts
	if ghosts then
		for _, g in ghosts do
			g.part.LocalTransparencyModifier = 0
		end
		r.spectralParts = nil
	end
	showFace(r, nil) -- v1.2: the default face (only models with a face)
end

function Animator.get(model: Model): Rig?
	return rigs[model]
end

-- Advances one rig by dt seconds and writes its joints.
function Animator.step(r: Rig, dt: number)
	local model = r.model
	r.time += dt
	r.mode = readMode(model)
	r.speed = num(model, "MotionSpeed", 0)
	syncClip(r)

	local h = heightOf(model)
	local m = if r.mode == "idle" then 0 else 1
	local idleRate = IDLE_RATE[r.kind]
	if r.mode ~= "idle" then
		-- cadence from ground speed: one cycle per ~0.9 body heights travelled, kept in a readable range
		local stride = math.max(0.6, h * (if r.kind == "hopper" then 1.6 else 0.9))
		local lo = if r.mode == "run" then 2.2 else 1.2
		local hi = if r.mode == "run" then 5.5 else 3.2
		if idleRate then
			lo, hi = if r.mode == "run" then 1.3 else 0.8, if r.mode == "run" then 2.6 else 1.6
		end
		local speed = if r.speed > 0 then r.speed else h * (if r.mode == "run" then 3 else 1.5)
		r.phase = (r.phase + dt * math.clamp(speed / stride, lo, hi)) % 1
	elseif idleRate then
		r.phase = (r.phase + dt * idleRate) % 1
	end

	-- the action clip (Eat / Celebrate / Spawn) first: while it fully covers the motion, motion markers wait
	local clip = r.clip
	local weight = 0
	if clip then
		local before = clip.elapsed
		local moving = not (clip.stopping or clip.finished) and clip.speed > 0
		weight = ClipPlayer.advance(clip, dt)
		if moving then
			-- looped: the unwrapped time, so markersBetween sees a wrap or a whole loop
			local after = if clip.looped then before + dt * clip.speed else clip.elapsed
			for _, mk in ClipPlayer.markersBetween(clip.parsed, before, after, r.clipFresh, clip.looped) do
				fireFx(r, mk)
			end
		end
		r.clipFresh = false
		if clip.finished then
			r.clip = nil
			weight = 0
			if r.face then
				-- v1.2: the motion clip's face comes back (procedural motion: the default face)
				if r.motion then
					r.faceSync = true
				else
					showFace(r, nil)
				end
			end
		end
	end

	-- v1.1 models carry their own Idle / Walk / Run clips: they replace the procedural motion
	local motion = r.motion
	local scale = 1
	if motion then
		scale = model:GetScale()
		advanceMotion(r, motion, dt, scale, weight < 1)
	end

	local running = r.mode == "run"
	local hover = hoverOf(model)
	for name, motor in r.motors do
		local cf: CFrame
		if weight >= 1 and clip then
			cf = ClipPlayer.sample(clip, name)
		else
			if motion then
				cf = motionPose(r, motion, name, scale)
			else
				cf = jointPose(r, name, r.time, r.phase, m, running, h)
				if name == "Body" and hover > 0 then
					-- levitating animals drift slowly up and down
					cf = CFrame.new(0, math.sin(TAU * (r.time * 0.22 + r.seed)) * math.min(hover * 0.25, h * 0.04), 0) * cf
				end
			end
			if weight > 0 and clip then
				cf = cf:Lerp(ClipPlayer.sample(clip, name), weight)
			end
		end
		motor.Transform = cf
	end

	updateFx(r)

	local mutation = model:GetAttribute("Mutation")
	if r.face and mutation ~= r.faceMutation then
		-- v1.2: a new mutation (also one set by the server): the current expression in its colours
		r.faceMutation = mutation
		local current = model:GetAttribute("Expression")
		showFace(r, if type(current) == "string" then current else nil)
	end
	if mutation == "Rainbow" then
		local parts = r.rainbowParts
		if parts == nil then
			local list: { BasePart } = {}
			for _, d in model:GetDescendants() do
				if d:IsA("BasePart") and d:FindFirstChildOfClass("SurfaceAppearance") then
					table.insert(list, d)
				end
			end
			r.rainbowParts = list
			parts = list
		end
		local color = Color3.fromHSV((r.time * 0.25 + r.seed) % 1, 0.6, 1)
		for _, p in parts :: { BasePart } do
			p.Color = color
		end
	elseif r.rainbowParts then
		r.rainbowParts = nil
	end

	-- Spectral flickers through LocalTransparencyModifier: local to this client, the replicated Transparency (set by
	-- Kit.setMutation) stays. Shown transparency = 1 - (1 - Transparency) * (1 - modifier).
	if mutation == "Spectral" then
		local ghosts = r.spectralParts
		if ghosts == nil then
			local list: { Ghost } = {}
			for _, d in model:GetDescendants() do
				if d:IsA("BasePart") and d.Transparency < 1 then
					table.insert(list, { part = d, base = d.Transparency })
				end
			end
			r.spectralParts = list
			ghosts = list
		end
		local k = SPECTRAL_FLICKER * (1 + math.sin(TAU * (r.time * 0.5 + r.seed))) -- 0 .. 2x the swing
		for _, g in ghosts :: { Ghost } do
			local more = math.clamp(math.min(k, SPECTRAL_MAX - g.base), 0, 1)
			g.part.LocalTransparencyModifier = more / (1 - g.base)
		end
	elseif r.spectralParts then
		for _, g in r.spectralParts :: { Ghost } do
			g.part.LocalTransparencyModifier = 0
		end
		r.spectralParts = nil
	end
end

-- Steps every attached rig whose root is within maxDistance of the given point.
function Animator.stepAll(dt: number, from: Vector3, maxDistance: number)
	for model, r in rigs do
		if model.Parent == nil then
			continue
		end
		local root = model.PrimaryPart
		if root and (root.Position - from).Magnitude <= maxDistance + heightOf(model) then
			Animator.step(r, dt)
		end
	end
end

return Animator
