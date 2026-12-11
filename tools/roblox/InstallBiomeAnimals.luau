--!strict
-- InstallBiomeAnimals (edit-time build tool, NOT shipped; run through Studio MCP execute_luau, datamodel "Edit")
--
-- Builds the animals of a biome pack into ServerStorage.BiomePackSource.<Biome>.<Id>: Models ready for
-- VoxelAnimalKit v1.1, laid out like the Free Ultimate pack models (Root + MeshParts + Motor6D +
-- AnimationController/Animator, Clips, Variants, attributes) plus atlas pages per part, all six clips as editable
-- KeyframeSequences (Pose tree = joint tree, ready for the Animation Editor) and clip-driven effects.
--
-- A ModuleScript: Rojo (default.project.json) syncs this file to ServerStorage.BiomePackTools.
-- InstallBiomeAnimals and biomes to ServerStorage.BiomePackTools.Bundles, so the data of an animal is
-- the ModuleScript Bundles.<Biome>.<Id> (= biomes/<Biome>/<Id>.json from tools/roblox/biome_bundle.py).
-- JSON -> Lua: a null field is absent (model / icon before the upload), [] and {} are both empty tables.
-- One-line call (tools/roblox/biome_snippet.py prints it; the clone always runs the synced Source):
--   return require(game.ServerStorage.BiomePackTools.InstallBiomeAnimals:Clone())("install", "<Biome>", "<AnimalId>")
--   ("check", biome, id)          -> JSON summary of the synced bundle (read-only): stamp (compare it with the one
--                                    biome_bundle.py printed), textures, decal keys, structure problems
--   ("images", biome, id, extra?) -> JSON { [ledgerKey] = imageId } for the uploaded decals (atlas pages, icon);
--                                    extra = { keys = { ledgerKey, ... } } or { limit = n, offset = m } (the sorted
--                                    "decalKeys" of "check") splits the LoadAssets into several short calls
--   ("install", biome, id, extra?) -> JSON report; replaces only ServerStorage.BiomePackSource.<Biome>.<Id>. The
--                                    previous model moves to BiomePackSource._Previous.<Biome>_<Id> (one generation);
--                                    a model with an AnimSaves child is kept unless extra = { force = true }.
--                                    One ChangeHistoryService recording: Ctrl+Z undoes the whole install.
-- Touches nothing outside ServerStorage.BiomePackSource.
-- Face expressions (optional bundle "face", 2026-12-02): the Face MeshPart gets string attributes Expr_<Name> (Normal)
-- and Expr_<Name>_<Variant> (Golden / Crystal / Spectral), the model FacePart / FaceDefault and KitVersion "1.2"
-- (VoxelAnimalKit 1.2 swaps the Face texture on clip markers "Face"). Bundles without "face" install as before.

local ChangeHistoryService = game:GetService("ChangeHistoryService")
local CollectionService = game:GetService("CollectionService")
local HttpService = game:GetService("HttpService")
local InsertService = game:GetService("InsertService")
local ServerStorage = game:GetService("ServerStorage")

local TAG = "VoxelBiomeAnimal" -- VoxelAnimalKit v1.1 Kit.BiomeTag (the Free pack's kit v1.0 never animates it)
local KIT_VERSION = "1.1"
local SOURCE = "BiomePackSource"
local PREVIOUS = "_Previous" -- BiomePackSource._Previous.<Biome>_<Id> = the model the last install replaced
local CLIP_ORDER = { "Idle", "Walk", "Run", "Eat", "Celebrate", "Spawn" }
local TEXTURE_KEYS = { "Base", "Golden", "Crystal", "Spectral" } -- Tint = the Rainbow overlay (Variants)
local ALL_TEXTURES = { "Base", "Golden", "Crystal", "Spectral", "Tint" }
local FACE_TEXTURES = { "Base", "Golden", "Crystal", "Spectral" } -- face expressions: Rainbow keeps the default face
local FACE_KIT_VERSION = "1.2" -- models with face expressions need VoxelAnimalKit 1.2 (Kit.setExpression, Face markers)
local SPARKLE = "rbxasset://textures/particles/sparkles_main.dds" -- built into Roblox
local SMOKE = "rbxasset://textures/particles/smoke_main.dds"
local FX_KINDS = { light = true, sparkle = true, puff = true, dirt = true, glowspores = true,
	dew = true, petals = true, bloom = true, sunburst = true, flowertrail = true, glint = true }
local GLASS_TRANSPARENCY = 0.35 -- animals.json "glass" parts (dew drops): see-through, mutations keep it

-- fwjelaa-vfx three tones: a white-hot start, the body colour, a deeper, more saturated tint of it (never grey)
local function tones(color: Color3): ColorSequence
	local h, s, v = color:ToHSV()
	local deep = Color3.fromHSV(h, math.min(1, s * 1.35 + 0.1), v * 0.72)
	return ColorSequence.new({
		ColorSequenceKeypoint.new(0, Color3.new(1, 1, 1):Lerp(color, 0.35)),
		ColorSequenceKeypoint.new(0.35, color),
		ColorSequenceKeypoint.new(1, deep),
	})
end

local function curve(points: { { number } }): NumberSequence
	local kp = {}
	for _, p in points do
		table.insert(kp, NumberSequenceKeypoint.new(p[1], p[2]))
	end
	return NumberSequence.new(kp)
end

local function enumByValue(enum: any): { [number]: any }
	local out = {}
	for _, item in enum:GetEnumItems() do
		out[item.Value] = item
	end
	return out
end
local STYLE = enumByValue(Enum.PoseEasingStyle)
local DIRECTION = enumByValue(Enum.PoseEasingDirection)
local PRIORITY = enumByValue(Enum.AnimationPriority)

local function v3(t: { number }): Vector3
	return Vector3.new(t[1], t[2], t[3])
end

local function ensure(parent: Instance, name: string): Instance
	local f = parent:FindFirstChild(name)
	if f == nil then
		f = Instance.new("Folder")
		f.Name = name
		f.Parent = parent
	end
	return f :: Instance
end

-- bundle table from the Rojo-synced ModuleScript ServerStorage.BiomePackTools.Bundles.<Biome>.<Id>
local function fetch(biome: string, id: string): any
	local tools = ServerStorage:FindFirstChild("BiomePackTools")
	local bundles = if tools then tools:FindFirstChild("Bundles") else nil
	local folder = if bundles then bundles:FindFirstChild(biome) else nil
	local source = if folder then folder:FindFirstChild(id) else nil
	if not (source and source:IsA("ModuleScript")) then
		error(
			`no bundle ServerStorage.BiomePackTools.Bundles.{biome}.{id}: is Rojo connected (default.project.json`
				.. ` maps "Bundles" to biomes) and did tools/roblox/biome_bundle.py {biome} run?`
		)
	end
	local copy = source:Clone() -- require caches per instance: a fresh clone always runs the synced Source
	local ok, data = pcall(require :: any, copy)
	copy:Destroy()
	if not ok then
		error(`bundle {biome}.{id} did not load: {tostring(data)}`)
	end
	if type(data) ~= "table" or data.id ~= id or type(data.rigData) ~= "table" or type(data.clips) ~= "table" then
		error(`bundle {biome}.{id} is not an install bundle of {id} (re-run tools/roblox/biome_bundle.py {biome})`)
	end
	return data
end

-- "tex <Variant> page <k> missing" for every page texture without an image id (Base/Golden/Crystal/Spectral/Tint)
local function textureWarnings(b: any): { string }
	local out: { string } = {}
	local tex = b.tex or {}
	for _, variant in ALL_TEXTURES do
		local list = tex[variant] or {}
		for page = 1, b.pages or 1 do
			local uri = list[page]
			if type(uri) ~= "string" or uri == "" then
				table.insert(out, `tex {variant} page {page} missing`)
			end
		end
	end
	local face = b.face
	if type(face) == "table" then
		for _, name in face.names or {} do
			if name ~= face.default then
				local list = (face.tex or {})[name] or {}
				for _, variant in FACE_TEXTURES do
					local uri = list[variant]
					if type(uri) ~= "string" or uri == "" then
						table.insert(out, `face {name} {variant} missing`)
					end
				end
			end
		end
	end
	return out
end

-- rig / clip / effect consistency: fx parts in the rig, Fx markers name an fx of animals.json (and never a pulsing
-- light), clip joints in the rig, all six clips present
local function structureProblems(b: any): { string }
	local problems: { string } = {}
	local known: { [string]: boolean } = { Root = true }
	for name in b.rigData.parts do
		known[name] = true
	end
	local fxByName: { [string]: any } = {}
	for _, fx in b.fx or {} do
		fxByName[fx.name] = fx
		if not known[fx.part] then
			table.insert(problems, `fx {fx.name}: part {fx.part} is not in the rig`)
		end
		if not FX_KINDS[fx.kind] then
			table.insert(problems, `fx {fx.name}: unknown kind {fx.kind}`)
		end
	end
	-- face expressions (only with a bundle "face"): the Face part is in the rig, Face markers name an expression
	local face = b.face
	local faceNames: { [string]: boolean }? = nil
	if type(face) == "table" then
		local names: { [string]: boolean } = {}
		for _, name in face.names or {} do
			names[name] = true
		end
		faceNames = names
		if not known[face.part or ""] or face.part == "Root" then
			table.insert(problems, `face: part {face.part} is not in the rig`)
		end
		if not names[face.default or ""] then
			table.insert(problems, `face: default {face.default} is not one of its names`)
		end
	end
	for _, clipName in CLIP_ORDER do
		local clip = b.clips[clipName]
		if clip == nil or #clip.keyframes == 0 then
			table.insert(problems, `clip {clipName} missing`)
			continue
		end
		local strangers: { [string]: boolean } = {}
		for _, key in clip.keyframes do
			for joint in key.poses or {} do
				if not known[joint] then
					strangers[joint] = true
				end
			end
			for _, m in key.markers or {} do
				if m[1] == "Fx" then
					local fx = fxByName[m[2] or ""]
					if fx == nil then
						table.insert(problems, `clip {clipName}: Fx marker "{m[2] or ""}" at {key.time} names no fx`)
					elseif fx.kind == "light" and fx.pulse then
						table.insert(problems, `clip {clipName}: Fx marker "{m[2]}" targets the pulsing light {fx.name}`)
					end
				elseif m[1] == "Face" and faceNames and not faceNames[m[2] or ""] then
					table.insert(problems, `clip {clipName}: Face marker "{m[2] or ""}" at {key.time} names no expression`)
				end
			end
		end
		for joint in strangers do
			table.insert(problems, `clip {clipName}: joint {joint} is not in the rig`)
		end
	end
	return problems
end

local function decalKeys(b: any): { string }
	local keys: { string } = {}
	for key in b.decals or {} do
		table.insert(keys, key)
	end
	table.sort(keys)
	return keys
end

-- image id behind an uploaded Decal (the LoadAsset copy is temporary and never parented)
local function decalImage(decalId: number): number?
	local ok, asset = pcall(function()
		return InsertService:LoadAsset(decalId)
	end)
	if not ok or asset == nil then
		return nil
	end
	local found: number? = nil
	for _, d in (asset :: Model):GetDescendants() do
		if d:IsA("Decal") then
			found = tonumber(string.match(d.Texture, "%d+$"))
		end
	end
	(asset :: Model):Destroy()
	return found
end

-- KeyframeSequence from bundle data: Pose tree like the joint tree, Root pose and untouched joints with Weight 0.
local function buildClip(name: string, clip: any, rig: any): KeyframeSequence
	local children: { [string]: { string } } = {}
	for _, joint in rig.order do
		local parent = rig.parts[joint].parent
		local list = children[parent] or {}
		table.insert(list, joint)
		children[parent] = list
	end
	local kfs = Instance.new("KeyframeSequence")
	kfs.Name = name
	kfs.Loop = clip.loop == true
	kfs.Priority = PRIORITY[clip.priority] or Enum.AnimationPriority.Action
	for _, key in clip.keyframes do
		local kf = Instance.new("Keyframe")
		kf.Time = key.time
		local poses = key.poses or {}
		local function pose(joint: string): Pose
			local p = Instance.new("Pose")
			p.Name = joint
			local data = poses[joint]
			if data then
				local c = data.cf
				p.CFrame = CFrame.new(c[1], c[2], c[3], c[4], c[5], c[6], c[7], c[8], c[9], c[10], c[11], c[12])
				p.EasingStyle = STYLE[data.style] or Enum.PoseEasingStyle.Linear
				p.EasingDirection = DIRECTION[data.dir] or Enum.PoseEasingDirection.In
				p.Weight = 1
			else
				p.Weight = 0
			end
			for _, child in children[joint] or {} do
				p:AddSubPose(pose(child))
			end
			return p
		end
		kf:AddPose(pose("Root"))
		for _, m in key.markers or {} do
			if type(m[1]) == "string" and m[1] ~= "" then
				local marker = Instance.new("KeyframeMarker")
				marker.Name = m[1]
				marker.Value = m[2] or ""
				kf:AddMarker(marker)
			end
		end
		kf.Parent = kfs
	end
	return kfs
end

-- Effect instances from bundle "fx" (kit v1.1 fires them from clip markers or runs them per motion).
local function addFx(model: Model, fx: any, h: number): string?
	local host = model:FindFirstChild(fx.part)
	if not (host and host:IsA("BasePart")) then
		return `fx {fx.name}: no part {fx.part}`
	end
	local color = Color3.fromHex(fx.color)
	if fx.kind == "light" then
		local light = Instance.new("PointLight")
		light.Name = fx.name
		light.Color = color
		light.Range = math.clamp(h * (fx.range or 0.8), 4, 60)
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
	e.Enabled = false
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

-- read-only summary of the synced bundle (replaces the bridge check of the old plan)
local function check(biome: string, id: string): string
	local b = fetch(biome, id)
	local keys: { [string]: number } = {}
	for _, clipName in CLIP_ORDER do
		local data = b.clips[clipName]
		keys[clipName] = if data then #data.keyframes else 0
	end
	local pages: { [string]: number } = {}
	for _, name in b.rigData.order do
		pages[name] = b.rigData.parts[name].atlas or 1
	end
	local problems = structureProblems(b)
	local report: { [string]: any } = {
		id = b.id,
		stamp = b.stamp or false,
		model = if type(b.model) == "number" then b.model else false, -- false = not uploaded yet
		pages = b.pages,
		parts = #b.rigData.order,
		partPages = pages,
		walkClipSpeed = b.walkClipSpeed,
		runClipSpeed = b.runClipSpeed,
		texturesMissing = #textureWarnings(b),
		decalsToResolve = #decalKeys(b),
		decalKeys = decalKeys(b),
		keys = keys,
		problems = problems,
		ok = #problems == 0, -- structure only; textures and model are reported above
	}
	if type(b.face) == "table" then
		report.faces = b.face.names -- face expressions (absent for animals without them)
	end
	return HttpService:JSONEncode(report)
end

local function images(biome: string, id: string, extra: any?): string
	local b = fetch(biome, id)
	local decals = b.decals or {}
	local keys = decalKeys(b)
	local opts: any = extra
	if type(opts) == "table" and type(opts.keys) == "table" then
		keys = {}
		for _, key in opts.keys do
			if decals[key] == nil then
				error(`images: {key} is not a decal of the {biome}.{id} bundle (see "check" decalKeys)`)
			end
			table.insert(keys, key)
		end
	elseif type(opts) == "table" and type(opts.limit) == "number" then
		local from = if type(opts.offset) == "number" then opts.offset else 0
		local slice: { string } = {}
		for i = from + 1, math.min(#keys, from + opts.limit) do
			table.insert(slice, keys[i])
		end
		keys = slice
	end
	local out: { [string]: number } = {}
	for _, key in keys do
		local image = decalImage(decals[key])
		if image then
			out[key] = image
		end
		task.wait()
	end
	return HttpService:JSONEncode(out)
end

local function install(biome: string, id: string, extra: any?, undo: boolean): string
	local b = fetch(biome, id)
	local rig = b.rigData
	if type(b.model) ~= "number" then
		error(`{id}: the bundle has no model asset id (upload first, then run biome_bundle.py)`)
	end
	local opts: any = extra
	local force = type(opts) == "table" and opts.force == true
	local sourceRoot = ServerStorage:FindFirstChild(SOURCE)
	local biomeFolder = if sourceRoot then sourceRoot:FindFirstChild(biome) else nil
	local old = if biomeFolder then biomeFolder:FindFirstChild(id) else nil
	if old and old:FindFirstChild("AnimSaves") and not force then
		error(
			`{old:GetFullName()} has AnimSaves (Animation Editor work): not replaced. Move the saves away or pass`
				.. " extra = { force = true } (the old model then goes to "
				.. `{SOURCE}.{PREVIOUS}.{biome}_{id})`
		)
	end

	local warnings: { string } = textureWarnings(b)
	for _, problem in structureProblems(b) do
		table.insert(warnings, problem)
	end
	local clipLengths: { [string]: number } = {}
	local asset = InsertService:LoadAsset(b.model)
	local meshes: { [string]: MeshPart } = {}
	local fbxTex: { [string]: boolean } = {}
	for _, d in asset:GetDescendants() do
		if d:IsA("MeshPart") then
			meshes[d.Name] = d
			if d.TextureID ~= "" then
				fbxTex[d.TextureID] = true
			end
		end
	end
	local fbxTextures = 0
	for _ in fbxTex do
		fbxTextures += 1
	end

	local model = Instance.new("Model")
	model.Name = id
	local root = Instance.new("Part")
	root.Name = "Root"
	root.Transparency = 1
	root.Anchored = true
	root.CanCollide = false
	root.CanQuery = false
	root.CanTouch = false
	root.CastShadow = false
	root.Size = v3(rig.root.size)
	root.CFrame = CFrame.new(v3(rig.root.center))
	root.PivotOffset = root.CFrame:Inverse()
	root.Parent = model
	model.PrimaryPart = root

	local tex = b.tex or {}
	local parts: { [string]: BasePart } = { Root = root }
	local fbxFallbacks = 0
	for _, name in rig.order do
		local info = rig.parts[name]
		local mp = meshes[name]
		if mp == nil then
			table.insert(warnings, "missing mesh " .. name)
			continue
		end
		mp.Anchored = false
		mp.CanCollide = false
		mp.CanQuery = false
		mp.CanTouch = false
		mp.Massless = true
		mp.CastShadow = true
		mp.Size = v3(info.size)
		mp.CFrame = CFrame.new(v3(info.center))
		local page = info.atlas or 1
		mp:SetAttribute("AtlasPage", page)
		for _, key in TEXTURE_KEYS do
			local list = tex[key]
			local uri = if list then list[page] else nil
			if type(uri) == "string" and uri ~= "" then
				mp:SetAttribute("Tex_" .. key, uri)
			end
		end
		local base = mp:GetAttribute("Tex_Base")
		if type(base) == "string" then
			mp.TextureID = base
		elseif mp.TextureID ~= "" then
			mp:SetAttribute("Tex_Base", mp.TextureID) -- fall back to the atlas embedded in the FBX
			fbxFallbacks += 1
		else
			table.insert(warnings, `part {name}: no base texture (Tex_Base "")`)
		end
		mp.Parent = model
		parts[name] = mp
	end
	if fbxFallbacks > 0 and fbxTextures < b.pages then
		table.insert(
			warnings,
			`Tex_Base of {fbxFallbacks} part(s) falls back to the FBX, which brought {fbxTextures} texture(s) for {b.pages} page(s)`
		)
	end
	local motors = 0
	for _, name in rig.order do
		local info = rig.parts[name]
		local part = parts[name]
		local parent = parts[info.parent]
		if part and parent then
			local pivot = v3(info.pivot)
			local m = Instance.new("Motor6D")
			m.Name = name
			m.Part0 = parent
			m.Part1 = part
			m.C0 = parent.CFrame:Inverse() * CFrame.new(pivot)
			m.C1 = part.CFrame:Inverse() * CFrame.new(pivot)
			m.Parent = parent
			motors += 1
		end
	end
	asset:Destroy()
	local controller = Instance.new("AnimationController")
	controller.Parent = model
	Instance.new("Animator").Parent = controller

	-- model-level textures = page 1 (Kit.mutations reads them; per-part attributes win in Kit.setMutation)
	for _, key in TEXTURE_KEYS do
		local list = tex[key]
		local uri = if list then list[1] else nil
		if type(uri) == "string" and uri ~= "" then
			model:SetAttribute("Tex_" .. key, uri)
		end
	end
	if model:GetAttribute("Tex_Base") == nil then
		local first = parts[rig.order[1]]
		if first and first:IsA("MeshPart") and first.TextureID ~= "" then
			model:SetAttribute("Tex_Base", first.TextureID)
		end
	end

	-- face expressions (bundle "face"): one texture per expression and mutation on the Face MeshPart; its page textures
	-- (Tex_Base / Tex_Golden ...) are the default expression. A missing texture is already a "face ... missing" warning.
	local face = b.face
	local hasFace = false
	if type(face) == "table" and type(face.part) == "string" then
		local fp = parts[face.part]
		if fp and fp:IsA("MeshPart") then
			for name, list in face.tex or {} do
				for _, variant in FACE_TEXTURES do
					local uri = list[variant]
					if type(uri) == "string" and uri ~= "" then
						fp:SetAttribute(if variant == "Base" then `Expr_{name}` else `Expr_{name}_{variant}`, uri)
					end
				end
			end
			model:SetAttribute("FacePart", face.part)
			model:SetAttribute("FaceDefault", face.default)
			hasFace = true
		else
			table.insert(warnings, `face: no MeshPart {face.part}`)
		end
	end

	-- Rainbow: one Overlay SurfaceAppearance per atlas page (ColorMap can only be set at edit time); a missing page
	-- is already a "tex Tint page <k> missing" warning
	local variants = Instance.new("Folder")
	variants.Name = "Variants"
	for page, uri in tex.Tint or {} do
		if type(uri) == "string" and uri ~= "" then
			local sa = Instance.new("SurfaceAppearance")
			sa.Name = if page == 1 then "Rainbow" else "Rainbow_p" .. page
			sa.AlphaMode = Enum.AlphaMode.Overlay
			local ok = pcall(function()
				(sa :: any).ColorMap = uri
			end)
			if not ok then
				(sa :: any).ColorMapContent = Content.fromUri(uri)
			end
			sa.Parent = variants
		end
	end
	if #variants:GetChildren() > 0 then
		variants.Parent = model
	else
		variants:Destroy()
	end

	-- all six clips as editable KeyframeSequences (a missing clip is a structure warning)
	local clips = Instance.new("Folder")
	clips.Name = "Clips"
	for _, clipName in CLIP_ORDER do
		local data = b.clips[clipName]
		if data and #data.keyframes > 0 then
			buildClip(clipName, data, rig).Parent = clips
			clipLengths[clipName] = data.keyframes[#data.keyframes].time
		end
	end
	clips.Parent = model

	-- default size: the LARGEST dimension = size studs (the game's "fit" rule)
	local box = root.Size
	local scale = b.size / math.max(box.X, box.Y, box.Z)
	model:ScaleTo(scale)
	local rest = rig.root.size[2]
	local h = rest * scale

	local neon: { [string]: boolean } = {}
	for _, n in b.neon or {} do
		neon[n] = true
	end
	local glass: { [string]: boolean } = {}
	for _, n in b.glass or {} do
		glass[n] = true
	end
	local meshCount = 0
	for _, d in model:GetChildren() do
		if d:IsA("MeshPart") then
			if neon[d.Name] then
				d.Material = Enum.Material.Neon
			end
			if glass[d.Name] then
				d.Transparency = GLASS_TRANSPARENCY
			end
			d:SetAttribute("BaseMaterial", d.Material.Name)
			d:SetAttribute("BaseTransparency", d.Transparency)
			d:SetAttribute("BaseColor", d.Color)
			meshCount += 1
		end
	end
	for _, fx in b.fx or {} do
		local warning = addFx(model, fx, h)
		if warning then
			table.insert(warnings, warning)
		end
	end

	model:SetAttribute("AnimalId", id)
	model:SetAttribute("Species", id)
	model:SetAttribute("DisplayName", b.name)
	model:SetAttribute("World", b.world)
	model:SetAttribute("WorldId", b.worldId)
	model:SetAttribute("Biome", b.biome)
	model:SetAttribute("BiomeId", b.biomeId)
	model:SetAttribute("Rarity", b.rarity)
	model:SetAttribute("RigType", b.rigType)
	model:SetAttribute("PackNumber", b.packNumber)
	model:SetAttribute("PackIndex", b.packIndex)
	model:SetAttribute("RestHeight", rest)
	model:SetAttribute("RestHover", 0)
	model:SetAttribute("Tris", rig.tris)
	model:SetAttribute("Trait", b.trait)
	model:SetAttribute("Story", b.story)
	model:SetAttribute("KitVersion", if hasFace then FACE_KIT_VERSION else KIT_VERSION)
	model:SetAttribute("WalkClipSpeed", b.walkClipSpeed)
	model:SetAttribute("RunClipSpeed", b.runClipSpeed)
	model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	CollectionService:AddTag(model, TAG)

	-- swap: the old build of this animal moves to our _Previous folder (one generation), nothing else is touched
	local source = ensure(ServerStorage, SOURCE)
	local folder = ensure(source, biome)
	local previous: string | boolean = false
	local current = folder:FindFirstChild(id)
	if current then
		local parked = ensure(source, PREVIOUS)
		local name = `{biome}_{id}`
		local older = parked:FindFirstChild(name)
		if older then
			older:Destroy() -- the generation before, inside our own _Previous folder
		end
		current.Name = name
		current.Parent = parked
		previous = current:GetFullName()
	end
	model.Parent = folder

	local report: { [string]: any } = {
		id = id,
		stamp = b.stamp or false,
		parts = meshCount,
		motors = motors,
		pages = b.pages,
		fbxTextures = fbxTextures,
		clips = clipLengths,
		height = math.floor(h * 100) / 100,
		walkClipSpeed = b.walkClipSpeed,
		runClipSpeed = b.runClipSpeed,
		previous = previous,
		undo = undo,
		warnings = warnings,
		ok = #warnings == 0 and motors == #rig.order and meshCount == #rig.order,
	}
	return HttpService:JSONEncode(report)
end

return function(mode: string, biome: string, id: string, extra: any?): string
	if mode == "check" then
		return check(biome, id)
	elseif mode == "images" then
		return images(biome, id, extra)
	elseif mode == "install" then
		local began, recording = pcall(function()
			return ChangeHistoryService:TryBeginRecording(`InstallBiomeAnimals {biome}.{id}`)
		end)
		local rec: string? = if began then recording else nil
		local ok, result = pcall(install, biome, id, extra, rec ~= nil)
		if rec then
			ChangeHistoryService:FinishRecording(
				rec,
				if ok then Enum.FinishRecordingOperation.Commit else Enum.FinishRecordingOperation.Cancel
			)
		end
		if not ok then
			error(result, 0)
		end
		return result
	end
	error("mode must be check, images or install, got " .. tostring(mode))
end
