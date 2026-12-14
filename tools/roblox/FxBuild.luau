--!strict
-- FxBuild (edit-time build helper, NOT shipped): the effect instances of the installers, shared by
-- InstallBiomeAnimals.luau (animals) and InstallProp.luau (props) so both build every effect kind the same way.
--
-- Rojo (default.project.json) syncs this file to ServerStorage.BiomePackTools.FxBuild. The installers are required
-- through a clone (no Parent), so they find this module at that path and require a clone of it as well.
--
--   FxBuild.KINDS                       -- the known fx kinds (set)
--   FxBuild.tones(color)                -- fwjelaa-vfx three-tone ColorSequence
--   FxBuild.curve({ {t, v}, ... })      -- NumberSequence from keypoints
--   FxBuild.addFx(model, fx, h, mode?)  -- builds one fx entry under model:FindFirstChild(fx.part); returns a
--                                          warning string or nil. h = the shown height in studs (particle unit
--                                          u = clamp(h * 0.06, 0.25, 4) * (fx.scale or 1)).
--     mode "height" (default, animals): light Range = clamp(h * (fx.range or 0.8), 4, 60); every emitter is built
--       disabled (kit v1.1 fires Burst from clip markers and runs FxMotion emitters per motion).
--     mode "studs" (props): light Range = clamp(fx.range or 8, 0, 60) studs; an emitter with rate > 0 and no burst
--       is Enabled (always on), a burst emitter stays disabled with attribute Burst (PropFx.burst fires it).
--   Lights in both modes: pulse -> Enabled + attribute PulsePeriod, else disabled + attribute Flash (seconds).

local FxBuild = {}

export type RangeMode = "height" | "studs"

local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds" -- built into Roblox
local SMOKE = "rbxasset://textures/particles/smoke_main.dds"
FxBuild.KINDS = { light = true, sparkle = true, puff = true, dirt = true, glowspores = true,
	dew = true, petals = true, bloom = true, sunburst = true, flowertrail = true, glint = true }

-- fwjelaa-vfx three tones: a white-hot start, the body colour, a deeper, more saturated tint of it (never grey)
function FxBuild.tones(color: Color3): ColorSequence
	local h, s, v = color:ToHSV()
	local deep = Color3.fromHSV(h, math.min(1, s * 1.35 + 0.1), v * 0.72)
	return ColorSequence.new({
		ColorSequenceKeypoint.new(0, Color3.new(1, 1, 1):Lerp(color, 0.35)),
		ColorSequenceKeypoint.new(0.35, color),
		ColorSequenceKeypoint.new(1, deep),
	})
end

function FxBuild.curve(points: { { number } }): NumberSequence
	local kp = {}
	for _, p in points do
		table.insert(kp, NumberSequenceKeypoint.new(p[1], p[2]))
	end
	return NumberSequence.new(kp)
end
local tones = FxBuild.tones
local curve = FxBuild.curve

-- Effect instances from bundle "fx" (animals: kit v1.1 fires them from clip markers or runs them per motion;
-- props: PropFx pulses the lights and fires the bursts).
function FxBuild.addFx(model: Model, fx: any, h: number, mode: RangeMode?): string?
	local studs = mode == "studs"
	local host = model:FindFirstChild(fx.part)
	if not (host and host:IsA("BasePart")) then
		return `fx {fx.name}: no part {fx.part}`
	end
	local color = Color3.fromHex(fx.color)
	if fx.kind == "light" then
		local light = Instance.new("PointLight")
		light.Name = fx.name
		light.Color = color
		light.Range = if studs then math.clamp(fx.range or 8, 0, 60) else math.clamp(h * (fx.range or 0.8), 4, 60)
		light.Brightness = fx.brightness or 1
		light.Shadows = false
		if fx.pulse then
			light.Enabled = true
			light:SetAttribute("PulsePeriod", fx.pulse)
		else
			light.Enabled = false
			light:SetAttribute("Flash", fx.flash or 0.4)
		end
		light.Parent = host
		return nil
	end
	-- optional fx.scale (default 1) multiplies the unit, so sizes and the u-based speeds grow together
	-- (big or flat animals, e.g. a 36-stud manta, where the default unit reads as specks at play distance)
	local u = math.clamp(h * 0.06, 0.25, 4) * (if type(fx.scale) == "number" then fx.scale else 1)
	local e = Instance.new("ParticleEmitter")
	e.Name = fx.name
	e.Enabled = studs and (fx.rate or 0) > 0 and not fx.burst -- animals: always built disabled
	e.Rate = fx.rate or 0
	e.Color = ColorSequence.new(color, Color3.new(1, 1, 1):Lerp(color, 0.5))
	e.EmissionDirection = (Enum.NormalId :: any)[fx.dir or "Top"]
	if fx.surface then
		-- optional: emit from the host part's surface instead of its volume (particles born inside an opaque
		-- MeshPart stay hidden, e.g. a big Body box)
		e.ShapeStyle = Enum.ParticleEmitterShapeStyle.Surface
	end
	if fx.kind == "sparkle" then
		e.Texture = SPARKLE
		e.LightEmission = 1
		e.LightInfluence = 0
		e.Size = NumberSequence.new(u * 0.7, 0)
		e.Lifetime = NumberRange.new(0.5, 0.9)
		e.Speed = NumberRange.new(2, 4)
		e.SpreadAngle = Vector2.new(180, 180)
		e.RotSpeed = NumberRange.new(-120, 120)
	elseif fx.kind == "puff" then
		e.Texture = SMOKE
		e.LightEmission = 0.15
		e.Size = NumberSequence.new(u * 0.5, u * 1.4)
		e.Transparency = NumberSequence.new(0.25, 1)
		e.Lifetime = NumberRange.new(0.6, 1.1)
		e.Speed = NumberRange.new(1.5, 3)
		e.SpreadAngle = Vector2.new(40, 40)
		e.Drag = 3
		e.Acceleration = Vector3.new(0, 0.8, 0)
	elseif fx.kind == "dirt" then
		e.Texture = SMOKE
		e.Size = NumberSequence.new(u * 0.45, u * 0.2)
		e.Transparency = NumberSequence.new(0, 0.8)
		e.Lifetime = NumberRange.new(0.5, 0.9)
		e.Speed = NumberRange.new(4, 7)
		e.SpreadAngle = Vector2.new(35, 35)
		e.Acceleration = Vector3.new(0, -14, 0)
	elseif fx.kind == "glowspores" then
		e.Texture = SPARKLE
		e.LightEmission = 1
		e.LightInfluence = 0
		e.Size = NumberSequence.new(u * 0.35, 0)
		e.Transparency = NumberSequence.new(0.1, 1)
		e.Lifetime = NumberRange.new(1.5, 2.5)
		e.Speed = NumberRange.new(0.5, 1.5)
		e.SpreadAngle = Vector2.new(70, 70)
		e.Acceleration = Vector3.new(0, 1.2, 0)
	elseif fx.kind == "dew" then -- glinting drops shaken off the wings that fall and fade (a butterfly)
		e.Texture = SPARKLE
		e.Color = tones(color)
		e.LightEmission = 0.35 -- reads on a bright sky too; the deep tone gives the drops an edge
		e.LightInfluence = 0.5
		e.Size = curve({ { 0, u * 0.5 }, { 0.15, u * 1.25 }, { 1, u * 0.3 } })
		e.Transparency = curve({ { 0, 0 }, { 0.65, 0.2 }, { 1, 1 } })
		e.Lifetime = NumberRange.new(0.7, 1.1)
		e.Speed = NumberRange.new(u * 4, u * 7) -- speeds scale with the animal like the sizes
		e.SpreadAngle = Vector2.new(60, 60)
		e.Acceleration = Vector3.new(0, -9, 0)
		e.Drag = 1.5
		e.RotSpeed = NumberRange.new(-90, 90)
	elseif fx.kind == "petals" then -- petals flung up off the back that tumble and drift down (a fawn)
		e.Texture = fx.textureUri or SPARKLE
		e.Color = tones(color)
		e.LightEmission = 0.1
		e.LightInfluence = 0.45
		e.Size = curve({ { 0, u * 0.5 }, { 0.2, u * 1.1 }, { 1, u * 0.8 } })
		e.Transparency = curve({ { 0, 0 }, { 0.75, 0.1 }, { 1, 1 } })
		e.Lifetime = NumberRange.new(1.3, 1.9)
		e.Speed = NumberRange.new(u * 14, u * 20)
		e.SpreadAngle = Vector2.new(55, 55)
		e.Rotation = NumberRange.new(0, 360)
		e.RotSpeed = NumberRange.new(-180, 180)
		e.Drag = 3
		e.Acceleration = Vector3.new(0, -u * 2.5, 0)
	elseif fx.kind == "bloom" then -- a quick ring of petals popping open at a tip (a fox)
		e.Texture = fx.textureUri or SPARKLE
		e.Color = tones(color)
		e.LightEmission = 0.2
		e.LightInfluence = 0.45
		e.Size = curve({ { 0, u * 0.2 }, { 0.25, u * 1.2 }, { 1, u * 0.3 } })
		e.Transparency = curve({ { 0, 0 }, { 0.6, 0.15 }, { 1, 1 } })
		e.Lifetime = NumberRange.new(0.6, 0.95)
		e.Speed = NumberRange.new(u * 4, u * 6)
		e.SpreadAngle = Vector2.new(180, 180)
		e.Rotation = NumberRange.new(0, 360)
		e.RotSpeed = NumberRange.new(-120, 120)
		e.Drag = 4
	elseif fx.kind == "sunburst" then -- a short golden flash of glints from the horn (a unicorn)
		e.Texture = SPARKLE
		e.Color = tones(color)
		e.LightEmission = 0.45 -- additive 1 vanished against the white horn and the sky
		e.LightInfluence = 0
		e.Size = curve({ { 0, 0 }, { 0.1, u * 1.0 }, { 1, 0 } })
		e.Transparency = curve({ { 0, 0 }, { 0.35, 0.15 }, { 1, 1 } })
		e.Lifetime = NumberRange.new(0.4, 0.7)
		e.Speed = NumberRange.new(u * 10, u * 14)
		e.SpreadAngle = Vector2.new(70, 70)
		e.Drag = 5
	elseif fx.kind == "glint" then -- a few warm star glints that pop up and shrink (Kitsune wink, Owl jolt)
		e.Texture = SPARKLE
		e.Color = tones(color)
		e.LightEmission = 0.4
		e.LightInfluence = 0.3
		e.Size = curve({ { 0, u * 0.3 }, { 0.2, u * 0.9 }, { 1, 0 } })
		e.Transparency = curve({ { 0, 0 }, { 0.6, 0.1 }, { 1, 1 } })
		e.Lifetime = NumberRange.new(0.4, 0.7)
		e.Speed = NumberRange.new(u * 4, u * 6)
		e.SpreadAngle = Vector2.new(60, 60)
		e.RotSpeed = NumberRange.new(-120, 120)
		e.Drag = 3
	elseif fx.kind == "flowertrail" then -- small flowers that grow on the ground behind a running animal (FxMotion)
		e.Texture = fx.textureUri or SPARKLE
		e.Color = tones(color)
		e.LightEmission = 0.1
		e.LightInfluence = 0.7
		e.Orientation = Enum.ParticleOrientation.VelocityPerpendicular -- moving up = lying flat on the ground
		e.EmissionDirection = Enum.NormalId.Top
		e.Size = curve({ { 0, 0 }, { 0.2, u * 0.5 }, { 0.8, u * 0.5 }, { 1, 0 } })
		e.Transparency = curve({ { 0, 0 }, { 0.85, 0.1 }, { 1, 1 } })
		e.Lifetime = NumberRange.new(1.5, 2.2)
		e.Speed = NumberRange.new(0.05, 0.1)
		e.Rotation = NumberRange.new(0, 360)
		e.LockedToPart = false
	else
		return `fx {fx.name}: unknown kind {fx.kind}`
	end
	if fx.burst then
		e:SetAttribute("Burst", fx.burst)
	end
	if fx.motion then
		e:SetAttribute("FxMotion", fx.motion)
	end
	e.Parent = host
	return nil
end

return FxBuild
