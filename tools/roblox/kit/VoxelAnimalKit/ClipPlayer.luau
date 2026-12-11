--!strict
-- Ultimate Voxel Animal Pack · ClipPlayer
--
-- Plays the keyframed clips (Eat / Celebrate / Spawn) straight from the KeyframeSequences stored in the
-- model's "Clips" folder: every Pose is interpolated into Motor6D.Transform by code, so the clips work in
-- any experience without publishing animations or owning animation asset IDs.
--
-- Pose CFrames are joint offsets (Motor6D.Transform), authored at the model's native scale; positions are
-- multiplied by Model:GetScale() so clips follow Model:ScaleTo like the built-in Animator does.
-- Easing: Linear, Constant, Cubic, CubicV2, Bounce, Elastic. Each Pose's easing shapes the move from that
-- keyframe to the next one. The legacy Cubic style uses Roblox's reversed In / Out (measured against the real
-- Animator in Studio); Bounce, Elastic and CubicV2 play their In / Out as named.
-- v1.1: sampleAt (any time, looped motion clips), KeyframeMarkers in parsed.markers and markersBetween.

local TweenService = game:GetService("TweenService")

local ClipPlayer = {}

type Key = { time: number, cf: CFrame, style: Enum.PoseEasingStyle, dir: Enum.PoseEasingDirection }
export type Marker = { time: number, name: string, value: string }
export type Parsed = { length: number, tracks: { [string]: { Key } }, markers: { Marker } }

export type Playing = {
	parsed: Parsed,
	looped: boolean,
	speed: number,
	elapsed: number,
	weight: number,
	finished: boolean,
	stopping: boolean,
	scale: number,
}

local FADE_IN = 0.12
local FADE_OUT = 0.15

local cache: { [KeyframeSequence]: Parsed } = setmetatable({}, { __mode = "k" }) :: any

local function collect(pose: Pose, time: number, tracks: { [string]: { Key } })
	if pose.Weight > 0 then
		local list = tracks[pose.Name]
		if list == nil then
			list = {}
			tracks[pose.Name] = list
		end
		table.insert(list :: { Key }, { time = time, cf = pose.CFrame, style = pose.EasingStyle, dir = pose.EasingDirection })
	end
	for _, child in pose:GetChildren() do
		if child:IsA("Pose") then
			collect(child, time, tracks)
		end
	end
end

-- Reads a KeyframeSequence once (cached).
function ClipPlayer.parse(kfs: KeyframeSequence): Parsed
	local hit = cache[kfs]
	if hit then
		return hit
	end
	local tracks: { [string]: { Key } } = {}
	local markers: { Marker } = {}
	local length = 0
	for _, kf in kfs:GetChildren() do
		if kf:IsA("Keyframe") then
			length = math.max(length, kf.Time)
			for _, p in kf:GetChildren() do
				if p:IsA("Pose") then
					collect(p, kf.Time, tracks)
				elseif p:IsA("KeyframeMarker") then
					table.insert(markers, { time = kf.Time, name = p.Name, value = p.Value })
				end
			end
		end
	end
	for _, list in tracks do
		table.sort(list, function(a: Key, b: Key): boolean
			return a.time < b.time
		end)
	end
	table.sort(markers, function(a: Marker, b: Marker): boolean
		return a.time < b.time
	end)
	-- frozen: markersBetween may hand this list out as it is
	local parsed: Parsed = { length = length, tracks = tracks, markers = table.freeze(markers) }
	cache[kfs] = parsed
	return parsed
end

-- Finds a clip by name ("Eat", "Celebrate", "Spawn") in model.Clips (also accepts "<AnimalId>_<Clip>").
function ClipPlayer.find(model: Model, name: string): KeyframeSequence?
	local clips = model:FindFirstChild("Clips")
	if clips == nil then
		return nil
	end
	local kfs = clips:FindFirstChild(name)
	if kfs == nil then
		local id = model:GetAttribute("AnimalId")
		if type(id) == "string" then
			kfs = clips:FindFirstChild(id .. "_" .. name)
		end
	end
	return if kfs and kfs:IsA("KeyframeSequence") then kfs else nil
end

-- Names of the clips a model carries.
function ClipPlayer.list(model: Model): { string }
	local out = {}
	local clips = model:FindFirstChild("Clips")
	if clips then
		for _, c in clips:GetChildren() do
			if c:IsA("KeyframeSequence") then
				table.insert(out, c.Name)
			end
		end
	end
	table.sort(out)
	return out
end

function ClipPlayer.length(model: Model, name: string): number
	local kfs = ClipPlayer.find(model, name)
	return if kfs then ClipPlayer.parse(kfs).length else 0
end

function ClipPlayer.start(model: Model, name: string, looped: boolean?, speed: number?): Playing?
	local kfs = ClipPlayer.find(model, name)
	if kfs == nil then
		return nil
	end
	local parsed = ClipPlayer.parse(kfs)
	return {
		parsed = parsed,
		looped = if looped == nil then kfs.Loop else looped,
		speed = speed or 1,
		elapsed = 0,
		weight = 0,
		finished = false,
		stopping = false,
		scale = model:GetScale(),
	}
end

function ClipPlayer.stop(p: Playing)
	p.stopping = true
end

-- Advances the clip; returns its blend weight (0..1). Sets p.finished when it has faded out.
function ClipPlayer.advance(p: Playing, dt: number): number
	if p.finished then
		return 0
	end
	local length = p.parsed.length
	if p.stopping then
		p.weight = math.max(0, p.weight - dt / FADE_OUT)
		if p.weight <= 0 then
			p.finished = true
		end
		return p.weight
	end
	p.elapsed += dt * p.speed
	if p.looped and length > 0 then
		while p.elapsed >= length do
			p.elapsed -= length
		end
	elseif p.elapsed >= length then
		-- hold the last pose while fading back to the procedural motion
		p.elapsed = length
		p.stopping = true
	end
	p.weight = math.min(1, p.weight + dt / FADE_IN)
	return p.weight
end

local STYLE: { [Enum.PoseEasingStyle]: Enum.EasingStyle } = {
	[Enum.PoseEasingStyle.Cubic] = Enum.EasingStyle.Cubic,
	[Enum.PoseEasingStyle.CubicV2] = Enum.EasingStyle.Cubic,
	[Enum.PoseEasingStyle.Bounce] = Enum.EasingStyle.Bounce,
	[Enum.PoseEasingStyle.Elastic] = Enum.EasingStyle.Elastic,
}

local function ease(alpha: number, style: Enum.PoseEasingStyle, dir: Enum.PoseEasingDirection): number
	if style == Enum.PoseEasingStyle.Constant then
		return 0
	elseif style == Enum.PoseEasingStyle.Linear then
		return alpha
	end
	local tweenStyle = STYLE[style] or Enum.EasingStyle.Cubic
	-- only the legacy Cubic style swaps In and Out (kept by Roblox for old animations)
	local reversed = style == Enum.PoseEasingStyle.Cubic
	local tweenDir: Enum.EasingDirection
	if dir == Enum.PoseEasingDirection.InOut then
		tweenDir = Enum.EasingDirection.InOut
	elseif dir == Enum.PoseEasingDirection.In then
		tweenDir = if reversed then Enum.EasingDirection.Out else Enum.EasingDirection.In
	else
		tweenDir = if reversed then Enum.EasingDirection.In else Enum.EasingDirection.Out
	end
	return TweenService:GetValue(alpha, tweenStyle, tweenDir)
end

local function scaled(cf: CFrame, s: number): CFrame
	if s == 1 then
		return cf
	end
	return (cf - cf.Position) + cf.Position * s
end

-- The joint offset of a parsed clip at time t (looped: t wraps into the clip); positions times `scale`.
function ClipPlayer.sampleAt(parsed: Parsed, joint: string, t: number, scale: number, looped: boolean?): CFrame
	local keys = parsed.tracks[joint]
	if keys == nil or #keys == 0 then
		return CFrame.identity
	end
	if looped and parsed.length > 0 then
		t = t % parsed.length
	end
	local first = keys[1]
	if t <= first.time then
		return scaled(first.cf, scale)
	end
	local last = keys[#keys]
	if t >= last.time then
		return scaled(last.cf, scale)
	end
	for i = 1, #keys - 1 do
		local a = keys[i]
		local b = keys[i + 1]
		if t >= a.time and t < b.time then
			local span = b.time - a.time
			local alpha = if span > 0 then (t - a.time) / span else 1
			return scaled(a.cf:Lerp(b.cf, ease(alpha, a.style, a.dir)), scale)
		end
	end
	return scaled(last.cf, scale)
end

-- The joint offset of one part at the clip's current time (identity for parts the clip does not move).
function ClipPlayer.sample(p: Playing, joint: string): CFrame
	return ClipPlayer.sampleAt(p.parsed, joint, p.elapsed, p.scale, false)
end

local NONE: { Marker } = table.freeze({}) -- returned when nothing was passed (no garbage every frame)

-- Markers passed while the clip time went from t0 to t1 (t0 < time <= t1). t1 < t0 means it wrapped (looped).
-- looped = true: t1 may also be the unwrapped time (t0 + advance, the length or more): it wraps here, so a step that
-- lands exactly on the length also fires a marker at 0 (the next loop's start), and a step over a whole loop or more
-- fires every marker once. A one-shot never wraps (its time stops at the length, nothing fires twice).
-- fromStart = the clip (re)started at t0 in this step, so a marker exactly at t0 fires too.
-- The returned list is shared and frozen: read it, don't keep or change it.
function ClipPlayer.markersBetween(parsed: Parsed, t0: number, t1: number, fromStart: boolean?, looped: boolean?): { Marker }
	local markers = parsed.markers
	if #markers == 0 then
		return NONE
	end
	local length = parsed.length
	if looped and length > 0 and t1 >= length and t1 >= t0 then
		if t1 - t0 >= length then
			return markers
		end
		t1 -= length
	end
	local out: { Marker }? = nil
	for _, m in markers do
		local hit = if t1 >= t0 then (m.time > t0 and m.time <= t1) else (m.time > t0 or m.time <= t1)
		if hit or (fromStart and m.time == t0) then
			local list = out or {}
			table.insert(list, m)
			out = list
		end
	end
	return out or NONE
end

return ClipPlayer
