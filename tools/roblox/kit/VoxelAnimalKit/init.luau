--!strict
-- VoxelAnimalKit v1.2 (same API as kit v1.0, which ships with an earlier free voxel animal pack, "the Free pack"
-- below: its models carry the tag VoxelAnimal and live in a CatchingAnimalsPack folder)
--
--   local Kit = require(<pack folder>.Kit.VoxelAnimalKit)
--   local stag = Kit.spawn("<AnimalId>", CFrame.new(0, 0, -20))  -- default size, idle starts by itself
--   Kit.setMutation(stag, "Spectral")                                  -- Normal / Golden / Crystal / Rainbow / Fossil / Spectral
--   Kit.play(stag, "Celebrate")                                        -- Eat / Celebrate / Spawn (any clip in Clips)
--   Kit.setMotion(stag, "run", 30)                                     -- idle / walk / run (+ ground speed)
--   Kit.setExpression(bat, "Blink")                                    -- face expressions (v1.2, models with a Face)
--
-- New in v1.2 (2026-12-02, face expressions; v1.0 / v1.1 models work unchanged):
--   * A model with the attributes FacePart (the Face MeshPart's name) and FaceDefault (e.g. "Neutral") has face
--     expressions: the Face part carries one texture per expression, Expr_<Name> (Normal) and Expr_<Name>_<Mutation>
--     (Golden / Crystal / Fossil / Spectral); its page textures (Tex_Base / Tex_<Mutation>) are the default face.
--   * Kit.setExpression(model, name) shows an expression (nil or "" = the default) in the current mutation's colours
--     and keeps it in the model attribute Expression (nil for the default); Kit.setMutation shows it again in the new
--     mutation. Rainbow always shows the default face (its SurfaceAppearance overlay cannot change at runtime).
--     Unknown names warn once and change nothing (returns false).
--   * Clips drive the face: a KeyframeMarker "Face" with value <Name> shows that expression; a clip that starts
--     (Eat / Celebrate / Spawn, or a switch between Idle / Walk / Run) shows the face of its last Face marker at or
--     before its start time, else the default; when an action clip ends, the motion clip's face comes back. So a
--     clip without a Face marker at its start resets the face. Clip markers change the face on each client (like
--     the joints); Kit.setExpression from a Script holds until the next Face marker or clip start.
--   * Kit.Version "1.2": in a place with v1.1 copies this copy animates (the newest version runs).
--
-- New in v1.1 (v1.0 models work unchanged):
--   * Clips.Idle / Walk / Run: a model that carries them plays these KeyframeSequences as its motion (looped,
--     crossfaded; Walk / Run faster or slower from the ground speed and the attributes WalkClipSpeed / RunClipSpeed =
--     studs per second at 1x and model scale 1). Edit them in the Animation Editor and the kit plays your version.
--     Models without them keep the procedural motion of v1.0.
--   * Atlas pages: a MeshPart may carry its own Tex_Base / Tex_Golden / Tex_Crystal / Tex_Spectral and AtlasPage;
--     the Rainbow overlay of page k is Variants.Rainbow_p<k> (page 1: Variants.Rainbow).
--   * Spectral (a ghost mutation): see-through ghost texture with sparkles, flickering softly (on each client through
--     LocalTransparencyModifier; the Transparency that setMutation sets stays).
--   * Effects from clip markers: KeyframeMarker "Fx" with value <name> emits the model's ParticleEmitter <name>
--     (attribute Burst) or flashes its Light <name> (attribute Flash, seconds); emitters with FxMotion = "walk" / "run"
--     run only in that motion, Lights with PulsePeriod pulse.
--   * Tag "VoxelBiomeAnimal" (Kit.BiomeTag) on v1.1 models: the v1.0 kit never animates them. This kit animates them
--     always, and "VoxelAnimal" models (Kit.Tag, the Free pack) only while the Free pack's kit v1.0 does not run on
--     this client: its AnimateClient (a Script with RunContext Client) in ReplicatedStorage / Workspace
--     .CatchingAnimalsPack.Kit, or an "AnimateClient" copied into the player's PlayerScripts. A biome pack's
--     AnimateClient carries the attribute VoxelAnimalKit (keep it on a copy in StarterPlayerScripts) and the Kit folders
--     of all copies of this kit never count. Decided per model after game.Loaded and checked again every few seconds;
--     Kit.Settings.AnimateLegacy = true / false forces it. One animator per rig.
--   * One animator per client: every biome pack ships its own copy of this kit, and the copy that animates registers
--     in shared.VoxelAnimalKitRuntime and stamps a beat every frame. A copy with a newer Kit.Version takes over; the
--     same or an older version waits and takes over only when the beat stops (that copy's pack was removed).
--     Kit.Settings of every copy count: the largest AnimateDistance, the first AnimateLegacy that is set.
--
-- Good to know:
--   * Clip markers other than "Fx" (for example "Land", where a jump lands) are data for your own code; the kit does
--     not use them. Read them with Kit.ClipPlayer.parse(<KeyframeSequence>).markers ({ time, name, value }).
--   * Kit.toss (the coin flip) and the RestHover drift belong to the procedural motion of v1.0: they do not move a
--     model that plays Clips.Idle / Walk / Run.
--   * The rigs live in the copy that animates: on any other copy Kit.Animator.get(model) returns nil. Drive animals
--     through the model attributes (Kit.play / stop / setMotion / setMutation work from every copy).
--   * Kit.spawn gives the clone its template's tag; an untagged template with the attribute KitVersion >= "1.1" gets
--     "VoxelBiomeAnimal", any other untagged one "VoxelAnimal".
--   * Kit.find / list / spawn search Kit.library(): the "Animals" folder next to the kit's folder, whatever it holds,
--     else CatchingAnimalsPack.Animals of the Free pack. If this kit does not sit in its own pack folder
--     (<Pack>/Kit/VoxelAnimalKit beside <Pack>/Animals) in a place that also has the Free pack, set
--     Kit.Settings.Library to the pack's Animals folder, or the kit finds the Free pack's animals.
--
-- Every animal is a Model with: an invisible anchored "Root" (PrimaryPart, pivot on the ground under the feet), named
-- MeshParts joined by Motor6Ds, AnimationController > Animator, a "Clips" folder of KeyframeSequences, "Variants"
-- (Rainbow SurfaceAppearances) and attributes (AnimalId, DisplayName, World, Biome, Rarity, RigType, PackNumber,
-- RestHeight, RestHover, Tex_Base, Tex_Golden, Tex_Crystal, Tex_Fossil, Tex_Spectral; v1.2 faces: FacePart, FaceDefault,
-- Expression). Animation runs on each client (AnimateClient calls Kit.startAnimating). Nothing has to be uploaded or
-- published.

local CollectionService = game:GetService("CollectionService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local RunService = game:GetService("RunService")
local ServerStorage = if RunService:IsServer() then game:GetService("ServerStorage") else nil
local Workspace = game:GetService("Workspace")

local Animator = require(script.Animator)
local ClipPlayer = require(script.ClipPlayer)

local Kit = {}

Kit.Version = "1.2"
Kit.Tag = "VoxelAnimal" -- models of the Free Ultimate pack (kit v1.0)
Kit.BiomeTag = "VoxelBiomeAnimal" -- models built for kit v1.1 (biome packs); the v1.0 kit never animates them
Kit.Mutations = { "Normal", "Golden", "Crystal", "Rainbow", "Fossil", "Spectral" }
Kit.Settings = {
	-- rigs farther than this from the camera keep their last pose (studs, plus the animal's own height)
	AnimateDistance = 300,
	-- nil = also animate "VoxelAnimal" models unless the Free pack's kit (v1.0) already does; true / false forces it
	-- (read again every few seconds, so it may change at any time)
	AnimateLegacy = nil :: boolean?,
	-- folder searched by find / list / spawn; nil = the "Animals" folder next to the kit's folder, else
	-- ReplicatedStorage / ServerStorage.CatchingAnimalsPack.Animals (the Free pack: see "Good to know" above)
	Library = nil :: Instance?,
}

local TEXTURED: { [string]: boolean } = { Golden = true, Crystal = true, Fossil = true, Spectral = true }
local SPECTRAL_TRANSPARENCY = 0.45
local SPARKLES_NAME = "SpectralSparkles"
local SPARKLE_TEXTURE = "rbxasset://textures/particles/sparkles_main.dds" -- built into Roblox, nothing to upload

export type SpawnOptions = {
	mutation: string?,
	scale: number?, -- multiplier of the animal's default (pack) size
	height: number?, -- or: the wanted shown height in studs
	parent: Instance?,
	outline: boolean?,
	motion: Animator.Mode?,
	speed: number?,
	name: string?,
}

export type Info = {
	Id: string,
	DisplayName: string,
	World: string,
	Biome: string,
	Rarity: string,
	RigType: string,
	PackNumber: number,
	Height: number,
	Clips: { string },
	Mutations: { string },
}

local PACK_NAME = "CatchingAnimalsPack"

local function packFolder(): Instance?
	local inRep = ReplicatedStorage:FindFirstChild(PACK_NAME)
	if inRep then
		return inRep
	end
	if ServerStorage then
		local inServer = ServerStorage:FindFirstChild(PACK_NAME)
		if inServer then
			return inServer
		end
	end
	-- the kit may also sit inside the pack folder wherever the developer put it
	local kitFolder = script.Parent
	if kitFolder and kitFolder.Parent and kitFolder.Parent.Name == PACK_NAME then
		return kitFolder.Parent
	end
	return nil
end

-- The folder that holds the animal templates, or nil: Kit.Settings.Library, else the "Animals" folder next to the
-- kit's folder (<Pack>/Kit/VoxelAnimalKit + <Pack>/Animals), else CatchingAnimalsPack.Animals.
function Kit.library(): Instance?
	local custom = Kit.Settings.Library
	if custom then
		return custom
	end
	local kitFolder = script.Parent
	local packRoot = if kitFolder then kitFolder.Parent else nil
	local beside = if packRoot then packRoot:FindFirstChild("Animals") else nil
	if beside then
		return beside
	end
	local pack = packFolder()
	return if pack then pack:FindFirstChild("Animals") else nil
end

local function templates(): { Model }
	local out: { Model } = {}
	local lib = Kit.library()
	if lib then
		for _, d in lib:GetDescendants() do
			if d:IsA("Model") and type(d:GetAttribute("AnimalId")) == "string" then
				table.insert(out, d)
			end
		end
	end
	table.sort(out, function(a: Model, b: Model): boolean
		local ia = (a:GetAttribute("PackNumber") or 0) :: number
		local ib = (b:GetAttribute("PackNumber") or 0) :: number
		if ia ~= ib then
			return ia < ib
		end
		return a.Name < b.Name
	end)
	return out
end

-- The template of an animal by its Id ("Lion", "TRex", "GuardDog_Alpha", …) or display name.
function Kit.find(id: string): Model?
	for _, m in templates() do
		if m:GetAttribute("AnimalId") == id or m.Name == id or m:GetAttribute("DisplayName") == id then
			return m
		end
	end
	return nil
end

-- All animal Ids in pack order (world → biome → rarity).
function Kit.list(): { string }
	local out = {}
	for _, m in templates() do
		table.insert(out, (m:GetAttribute("AnimalId") :: any) :: string)
	end
	return out
end

local function str(model: Model, attr: string): string
	local v = model:GetAttribute(attr)
	return if type(v) == "string" then v else ""
end

-- Which mutations a model (or template) supports.
function Kit.mutations(model: Model): { string }
	local out = { "Normal" }
	if model:GetAttribute("Tex_Golden") then
		table.insert(out, "Golden")
	end
	if model:GetAttribute("Tex_Crystal") then
		table.insert(out, "Crystal")
	end
	local variants = model:FindFirstChild("Variants")
	if variants and variants:FindFirstChild("Rainbow") then
		table.insert(out, "Rainbow")
	end
	if model:GetAttribute("Tex_Fossil") then
		table.insert(out, "Fossil")
	end
	if model:GetAttribute("Tex_Spectral") then
		table.insert(out, "Spectral")
	end
	return out
end

function Kit.info(id: string): Info?
	local m = Kit.find(id)
	if m == nil then
		return nil
	end
	return {
		Id = str(m, "AnimalId"),
		DisplayName = str(m, "DisplayName"),
		World = str(m, "World"),
		Biome = str(m, "Biome"),
		Rarity = str(m, "Rarity"),
		RigType = str(m, "RigType"),
		PackNumber = (m:GetAttribute("PackNumber") or 0) :: number,
		Height = ((m:GetAttribute("RestHeight") or 0) :: number) * m:GetScale(),
		Clips = ClipPlayer.list(m),
		Mutations = Kit.mutations(m),
	}
end

-- One warning per model and problem (setMutation runs over every part, often).
local warned: { [Model]: { [string]: boolean } } = setmetatable({}, { __mode = "k" }) :: any
local function warnOnce(model: Model, key: string, message: string)
	local seen = warned[model]
	if seen == nil then
		seen = {}
		warned[model] = seen
	end
	if not seen[key] then
		seen[key] = true
		warn(message)
	end
end

-- The atlas page of a part (attribute AtlasPage; 1 when missing).
local function pageOf(part: BasePart): number
	local page = part:GetAttribute("AtlasPage")
	return if type(page) == "number" and page > 1 then math.floor(page) else 1
end

-- Texture of one part for a key ("Tex_Base", "Tex_Golden", ...): the part's own attribute (v1.1 models with atlas
-- pages) wins over the model's (v1.0 models: one atlas for every part). A part on page 2+ without its own texture
-- falls back to the model's page-1 texture, which shows the wrong pixels: warn about it.
local function textureOf(model: Model, part: BasePart, key: string): string?
	local own = part:GetAttribute(key)
	if type(own) == "string" then
		return own
	end
	local shared = model:GetAttribute(key)
	if type(shared) ~= "string" then
		return nil
	end
	local page = pageOf(part)
	if page > 1 then
		warnOnce(
			model,
			`{key}_p{page}`,
			`[VoxelAnimalKit] {model.Name}: {part.Name} is on atlas page {page} but has no {key} of its own; it uses the page 1 texture`
		)
	end
	return shared
end

-- The Rainbow overlay of a part's atlas page: Variants.Rainbow (page 1, v1.0) or Variants.Rainbow_p<page>.
local function rainbowOf(model: Model, variants: Instance?, part: BasePart): SurfaceAppearance?
	if variants == nil then
		return nil
	end
	local page = pageOf(part)
	local name = if page > 1 then `Rainbow_p{page}` else "Rainbow"
	local sa = variants:FindFirstChild(name)
	if sa and sa:IsA("SurfaceAppearance") then
		return sa
	end
	if page > 1 and variants:FindFirstChild("Rainbow") then
		warnOnce(model, name, `[VoxelAnimalKit] {model.Name}: Variants.{name} is missing, so {part.Name} (atlas page {page}) stays without the Rainbow overlay`)
	end
	return nil
end

local function sparkleHost(model: Model): BasePart?
	local body = model:FindFirstChild("Body")
	if body and body:IsA("BasePart") then
		return body
	end
	local best: BasePart? = nil
	local volume = 0
	for _, d in model:GetChildren() do
		if d:IsA("MeshPart") then
			local v = d.Size.X * d.Size.Y * d.Size.Z
			if v > volume then
				best, volume = d, v
			end
		end
	end
	return best
end

local function addSparkles(model: Model)
	local host = sparkleHost(model)
	if host == nil then
		return
	end
	local h = ((model:GetAttribute("RestHeight") or 3) :: number) * model:GetScale()
	local u = math.clamp(h * 0.07, 0.25, 2.4)
	local e = Instance.new("ParticleEmitter")
	e.Name = SPARKLES_NAME
	e.Texture = SPARKLE_TEXTURE
	e.Color = ColorSequence.new(Color3.fromRGB(150, 255, 236), Color3.new(1, 1, 1))
	e.LightEmission = 1
	e.LightInfluence = 0
	e.Size = NumberSequence.new({ NumberSequenceKeypoint.new(0, 0), NumberSequenceKeypoint.new(0.3, u), NumberSequenceKeypoint.new(1, 0) })
	e.Transparency = NumberSequence.new(0.1, 1)
	e.Lifetime = NumberRange.new(0.8, 1.4)
	e.Rate = 10
	e.Speed = NumberRange.new(0.3, 1)
	e.SpreadAngle = Vector2.new(180, 180)
	e.Acceleration = Vector3.new(0, 1.5, 0)
	e.RotSpeed = NumberRange.new(-90, 90)
	e.Parent = host
end

-- ---------------------------------------------------------------- face expressions (v1.2)

-- The Face MeshPart and the default expression of a model with face expressions (attributes FacePart / FaceDefault,
-- set by InstallBiomeAnimals), else nil.
local function faceOf(model: Model): (MeshPart?, string)
	local partName = model:GetAttribute("FacePart")
	local default = model:GetAttribute("FaceDefault")
	if type(partName) ~= "string" or type(default) ~= "string" then
		return nil, ""
	end
	local part = model:FindFirstChild(partName)
	if part and part:IsA("MeshPart") then
		return part, default
	end
	return nil, default
end

-- The page texture a part shows in a mutation (what Kit.setMutation gives it).
local function pageTexture(model: Model, part: BasePart, mutation: string): string?
	local tex = if TEXTURED[mutation] then textureOf(model, part, "Tex_" .. mutation) else nil
	return tex or textureOf(model, part, "Tex_Base")
end

-- The Face TextureID of an expression in the model's current mutation; nil when the expression is unknown.
-- The default is the page texture; Rainbow keeps it (the overlay is fixed); a mutation without its own texture of the
-- expression shows the default face of that mutation (with one warning) rather than the Normal colours.
local function faceTexture(model: Model, part: MeshPart, default: string, name: string): string?
	local attr = model:GetAttribute("Mutation")
	local mutation = if type(attr) == "string" then attr else "Normal"
	if name == default or mutation == "Rainbow" then
		return pageTexture(model, part, mutation) or part.TextureID
	end
	local normal = part:GetAttribute("Expr_" .. name)
	if type(normal) ~= "string" or normal == "" then
		return nil
	end
	if not TEXTURED[mutation] then
		return normal
	end
	local own = part:GetAttribute(`Expr_{name}_{mutation}`)
	if type(own) == "string" and own ~= "" then
		return own
	end
	warnOnce(
		model,
		`Expr_{name}_{mutation}`,
		`[VoxelAnimalKit] {model.Name}: no {mutation} texture of the expression {name} (Expr_{name}_{mutation}); the face stays at its default`
	)
	return pageTexture(model, part, mutation) or part.TextureID
end

-- Shows a face expression (nil or "" = the default, FaceDefault) in the current mutation's colours and keeps it in the
-- model attribute Expression (nil for the default), so Kit.setMutation shows it again. From a Script it replicates;
-- the clips' Face markers change it again on each client. Returns false (one warning) for a model without a face or
-- an unknown expression, and changes nothing then.
function Kit.setExpression(model: Model, name: string?): boolean
	local part, default = faceOf(model)
	if part == nil then
		warnOnce(model, "FacePart", `[VoxelAnimalKit] {model.Name} has no face expressions (attributes FacePart / FaceDefault)`)
		return false
	end
	local want = if name == nil or name == "" then default else name
	local tex = faceTexture(model, part, default, want)
	if tex == nil then
		warnOnce(model, "Expr_" .. want, `[VoxelAnimalKit] {model.Name} has no expression "{want}" (no Expr_{want} on {part.Name})`)
		return false
	end
	if part.TextureID ~= tex then
		part.TextureID = tex
	end
	model:SetAttribute("Expression", if want == default then nil else want)
	return true
end

-- Texture, material, Rainbow overlay and Spectral look, the same way the game shows its mutations.
function Kit.setMutation(model: Model, mutation: string)
	if TEXTURED[mutation] and type(model:GetAttribute("Tex_" .. mutation)) ~= "string" then
		warn(`[VoxelAnimalKit] {model.Name} has no {mutation} texture`)
		return
	end
	local variants = model:FindFirstChild("Variants")
	for _, d in model:GetDescendants() do
		if d:IsA("ParticleEmitter") and d.Name == SPARKLES_NAME then
			d:Destroy()
			continue
		end
		if not d:IsA("MeshPart") then
			continue
		end
		local old = d:FindFirstChild("Rainbow")
		if old and old:IsA("SurfaceAppearance") then
			old:Destroy()
		end
		local shadow = d:GetAttribute("SpectralCastShadow")
		if type(shadow) == "boolean" then
			d.CastShadow = shadow
			d:SetAttribute("SpectralCastShadow", nil)
		end
		local baseMat = d:GetAttribute("BaseMaterial")
		local baseTr = d:GetAttribute("BaseTransparency")
		local baseColor = d:GetAttribute("BaseColor")
		local tex = if TEXTURED[mutation] then textureOf(model, d, "Tex_" .. mutation) else nil
		d.TextureID = tex or textureOf(model, d, "Tex_Base") or d.TextureID
		d.Material = if type(baseMat) == "string" then (Enum.Material :: any)[baseMat] else Enum.Material.Plastic
		d.Reflectance = 0
		d.Transparency = if type(baseTr) == "number" then baseTr else 0
		d.Color = if typeof(baseColor) == "Color3" then baseColor else Color3.new(1, 1, 1)
		if mutation == "Golden" then
			d.Material = Enum.Material.Metal
			d.Reflectance = 0.05
		elseif mutation == "Crystal" then
			d.Material = Enum.Material.Glass
			d.Transparency = 0.12
		elseif mutation == "Fossil" then
			d.Material = Enum.Material.Slate
		elseif mutation == "Spectral" then
			d.Material = Enum.Material.SmoothPlastic
			d.Transparency = math.max(d.Transparency, SPECTRAL_TRANSPARENCY)
			d:SetAttribute("SpectralCastShadow", d.CastShadow)
			d.CastShadow = false
		elseif mutation == "Rainbow" then
			local sa = rainbowOf(model, variants, d)
			if sa then
				local overlay = sa:Clone()
				overlay.Name = "Rainbow"
				overlay.Parent = d
				d.Color = Color3.fromHSV(0, 0.6, 1)
			end
		end
	end
	if mutation == "Spectral" then
		addSparkles(model)
	end
	model:SetAttribute("Mutation", if mutation == "Normal" then nil else mutation)
	-- v1.2: the face shows its current expression again, in the new mutation's colours (Rainbow: the default)
	local current = model:GetAttribute("Expression")
	if type(current) == "string" and current ~= "" and type(model:GetAttribute("FacePart")) == "string" then
		Kit.setExpression(model, current)
	end
end


-- A thin outline (Highlight). Roblox shows at most 31 Highlights at once, so keep it for a few animals.
function Kit.setOutline(model: Model, enabled: boolean, color: Color3?)
	local h = model:FindFirstChild("Outline")
	if not enabled then
		if h then
			h:Destroy()
		end
		return
	end
	if h == nil then
		local nh = Instance.new("Highlight")
		nh.Name = "Outline"
		nh.FillTransparency = 1
		nh.OutlineTransparency = 0
		nh.DepthMode = Enum.HighlightDepthMode.Occluded
		nh.Parent = model
		h = nh
	end
	(h :: Highlight).OutlineColor = color or Color3.fromRGB(28, 22, 40)
end

-- idle / walk / run; speed = ground speed in studs per second (sets the stride cadence).
function Kit.setMotion(model: Model, mode: Animator.Mode, speed: number?)
	model:SetAttribute("Motion", mode)
	model:SetAttribute("MotionSpeed", speed or 0)
end

-- Plays a clip (Eat, Celebrate, Spawn). From a Script every client plays it; from a LocalScript only you
-- see it. Returns the clip's length in seconds (0 if the animal has no such clip).
function Kit.play(model: Model, clip: string, opts: { looped: boolean?, speed: number? }?): number
	local length = ClipPlayer.length(model, clip)
	if length <= 0 then
		warn(`[VoxelAnimalKit] {model.Name} has no clip "{clip}" (has: {table.concat(ClipPlayer.list(model), ", ")})`)
		return 0
	end
	local speed = if opts and opts.speed then opts.speed else 1
	model:SetAttribute("Clip", clip)
	model:SetAttribute("ClipLooped", if opts then opts.looped == true else false)
	model:SetAttribute("ClipSpeed", speed)
	model:SetAttribute("ClipId", ((model:GetAttribute("ClipId") or 0) :: number) + 1)
	return length / speed
end

function Kit.stop(model: Model)
	model:SetAttribute("Clip", "")
	model:SetAttribute("ClipId", ((model:GetAttribute("ClipId") or 0) :: number) + 1)
end

-- Fortune Paw flips its coin. Returns the seconds it takes.
function Kit.toss(model: Model): number
	model:SetAttribute("TossId", ((model:GetAttribute("TossId") or 0) :: number) + 1)
	return Animator.TossTime
end

-- a > b for versions like "1.1", "1.10", "2.0.3".
local function newer(a: string, b: string): boolean
	local pa, pb = string.split(a, "."), string.split(b, ".")
	for i = 1, math.max(#pa, #pb) do
		local x, y = tonumber(pa[i] or "0") or 0, tonumber(pb[i] or "0") or 0
		if x ~= y then
			return x > y
		end
	end
	return false
end

-- Clones an animal at its default size (or opts.height / opts.scale) with its feet at cframe.
function Kit.spawn(id: string, cframe: CFrame?, opts: SpawnOptions?): Model
	local template = Kit.find(id)
	assert(template, `[VoxelAnimalKit] unknown animal "{id}" (see Kit.list())`)
	local o: SpawnOptions = opts or {}
	local model = template:Clone()
	model.Name = o.name or template.Name
	model:SetAttribute("Seed", math.random(1, 1000000))
	local rest = (template:GetAttribute("RestHeight") or 0) :: number
	if o.height and rest > 0 then
		model:ScaleTo(o.height / rest)
	elseif o.scale then
		model:ScaleTo(template:GetScale() * o.scale)
	end
	if o.mutation and o.mutation ~= "Normal" then
		Kit.setMutation(model, o.mutation)
	end
	if o.outline then
		Kit.setOutline(model, true)
	end
	if o.motion then
		Kit.setMotion(model, o.motion, o.speed)
	end
	model:PivotTo(cframe or CFrame.new())
	-- the template's tag; an untagged template built for kit 1.1 or newer (attribute KitVersion) gets Kit.BiomeTag
	local tag = Kit.Tag
	local kitVersion = template:GetAttribute("KitVersion")
	if CollectionService:HasTag(template, Kit.BiomeTag) then
		tag = Kit.BiomeTag
	elseif not CollectionService:HasTag(template, Kit.Tag) and type(kitVersion) == "string" and not newer("1.1", kitVersion) then
		tag = Kit.BiomeTag
	end
	if not CollectionService:HasTag(model, tag) then
		CollectionService:AddTag(model, tag)
	end
	model.Parent = o.parent or Workspace
	return model
end

-- ---------------------------------------------------------------- the one animator of this client

-- Every biome pack ships its own copy of this kit; one copy animates for all of them. The running copy sits in
-- shared[RUNTIME_KEY] and stamps its beat every frame. A copy with a newer Kit.Version stops it and takes over; so
-- does any copy when the beat is older than DEAD_AFTER (the running copy's script is gone). Copies that leave the
-- animating to another one check every RECHECK seconds whether it still runs.
local RUNTIME_KEY = "VoxelAnimalKitRuntime"
local RECHECK = 2 -- seconds between checks of the "VoxelAnimal" models, and of the runtime by a waiting copy
local DEAD_AFTER = 1 -- seconds without a beat: the running copy is gone
local TAGS = { Kit.BiomeTag, Kit.Tag }
local FREE_KIT_ROOTS: { Instance } = { ReplicatedStorage, Workspace }
local MARK = "VoxelAnimalKit" -- attribute of a biome pack's AnimateClient (kit 1.1+): never the Free pack's kit

type Settings = typeof(Kit.Settings)
type Runtime = {
	version: string,
	beat: number, -- os.clock() of the running copy's last frame
	settings: { Settings }, -- Kit.Settings of every copy that called startAnimating (the running copy first)
	kits: { Instance }, -- Kit folders of every copy of kit 1.1+ (running or waiting): never the Free pack's kit
	stop: () -> (),
}

local requested = false -- startAnimating was called on this copy: a second call does nothing
local polling = false -- this copy waits for the running copy and checks it every RECHECK seconds
local running: Runtime? = nil -- this copy's animator, while it runs
local registry: { [string]: any } = {}
local scope: Instance = Workspace -- models are animated while inside it
local world: Instance = game -- tagged models stay watched while inside it (they may come back into scope)
local watched: { [Model]: RBXScriptConnection } = {}
local connections: { RBXScriptConnection } = {}

-- The Free pack's AnimateClient (kit v1.0), enabled and running on this client: in the pack folder only a Script with
-- RunContext Client (how the Free pack ships it); in PlayerScripts also a LocalScript (its documented copy). A script
-- with the attribute VoxelAnimalKit is a biome pack's AnimateClient (kit 1.1+) and never counts.
local function freeScript(inst: Instance?, inPlayerScripts: boolean): boolean
	if inst == nil or not inst:IsA("BaseScript") or inst:GetAttribute(MARK) ~= nil then
		return false
	end
	local s = inst :: BaseScript
	if not s.Enabled then
		return false
	end
	if s.ClassName == "LocalScript" then
		return inPlayerScripts
	end
	return s.ClassName == "Script" and s.RunContext == Enum.RunContext.Client
end

-- A Kit folder of a copy of kit 1.1+: this copy's, or one registered with the running animator.
local function biomeKitFolder(folder: Instance): boolean
	if folder == script.Parent then
		return true
	end
	local rt = running
	return rt ~= nil and table.find(rt.kits, folder) ~= nil
end

-- The Free pack's Kit folder with its v1.0 AnimateClient (never the folder of a kit 1.1+ copy).
local function isFreeKit(kitFolder: Instance?): boolean
	return kitFolder ~= nil
		and not biomeKitFolder(kitFolder)
		and freeScript(kitFolder:FindFirstChild("AnimateClient"), false)
end

-- Whether the Free pack's kit v1.0 animates the "VoxelAnimal" models on this client: CatchingAnimalsPack/Kit with
-- its AnimateClient in ReplicatedStorage or the Workspace, or an AnimateClient copied into the player's PlayerScripts.
local function freeKitRunning(): boolean
	for _, root in FREE_KIT_ROOTS do
		local pack = root:FindFirstChild(PACK_NAME)
		if pack and isFreeKit(pack:FindFirstChild("Kit")) then
			return true
		end
	end
	local player = Players.LocalPlayer
	local playerScripts = if player then player:FindFirstChildOfClass("PlayerScripts") else nil
	if playerScripts then
		for _, c in playerScripts:GetChildren() do
			if c.Name == "AnimateClient" and freeScript(c, true) then
				return true
			end
		end
	end
	return false
end

local function addUnique(list: { any }, value: any)
	if table.find(list, value) == nil then
		table.insert(list, value)
	end
end

local OWN_SETTINGS: { Settings } = { Kit.Settings }

-- Settings that count for the animator: those of every copy while this one runs, else only its own.
local function allSettings(): { Settings }
	local rt = running
	return if rt then rt.settings else OWN_SETTINGS
end

-- Kit.Settings.AnimateLegacy of the first copy that sets it (nil = decide by the Free pack's kit).
local function legacySetting(): boolean?
	for _, s in allSettings() do
		local v = s.AnimateLegacy
		if type(v) == "boolean" then
			return v
		end
	end
	return nil
end

-- Whether "VoxelAnimal" models are animated now. Unless a setting forces it: only after game.Loaded (the Free pack's
-- AnimateClient may replicate after this script starts) and while the Free pack's kit v1.0 does not run.
local function legacyAllowed(): boolean
	local forced = legacySetting()
	if forced ~= nil then
		return forced
	end
	return game:IsLoaded() and not freeKitRunning()
end

-- The largest Kit.Settings.AnimateDistance of the copies.
local function animateDistance(): number
	local d = 0
	for _, s in allSettings() do
		local v = s.AnimateDistance
		if type(v) == "number" and v > d then
			d = v
		end
	end
	return d
end

local function forget(model: Model)
	local c = watched[model]
	if c then
		c:Disconnect()
		watched[model] = nil
	end
	Animator.detach(model)
end

-- Decides one model by its tags, every time it changes: Kit.BiomeTag always, Kit.Tag only when legacy, and only
-- inside `scope` (the Workspace). A model with both tags stays while either asks for it. Without a tag, or gone from
-- the place, it is forgotten (a tag added again, or the model coming back, fires the tag's added signal).
local function refresh(model: Model, legacy: boolean)
	local biome = CollectionService:HasTag(model, Kit.BiomeTag)
	local free = CollectionService:HasTag(model, Kit.Tag)
	if not (biome or free) or not model:IsDescendantOf(world) then
		forget(model)
	elseif (biome or legacy) and model:IsDescendantOf(scope) then
		Animator.attach(model)
	else
		Animator.detach(model) -- outside the Workspace, or a Free pack model that the Free pack's kit animates
	end
end

local function track(model: Model)
	if running == nil then
		return -- another copy animates (or this one stopped)
	end
	if watched[model] == nil then
		watched[model] = model.AncestryChanged:Connect(function()
			refresh(model, legacyAllowed())
		end)
	end
	refresh(model, legacyAllowed())
end

-- Every watched model again: the Free pack's kit may have arrived or gone, AnimateLegacy may have changed.
local function recheck()
	if running == nil then
		return
	end
	local legacy = legacyAllowed()
	for model in watched do
		refresh(model, legacy)
	end
end

local startPolling: () -> () -- defined after start

-- Stops this copy's animator: disconnects everything and detaches its rigs (joints, effects and flicker put back).
local function stop()
	for _, c in connections do
		c:Disconnect()
	end
	table.clear(connections)
	for model, c in watched do
		c:Disconnect()
		Animator.detach(model)
	end
	table.clear(watched)
	local rt = running
	if rt and registry[RUNTIME_KEY] == rt then
		registry[RUNTIME_KEY] = nil
	end
	running = nil
	if requested and script:IsDescendantOf(game) then
		startPolling() -- another copy took over: take back over if it goes away
	end
end

-- Claims the one animator of `reg` (`shared` on a client) and starts it. Returns false, and only adds this copy's
-- Settings and Kit folder to the running animator, when the same or a newer kit version runs there and its beat is
-- fresh. `within` = where models are animated, `root` = where tagged models stay watched; wire = connect the tag
-- signals and the frame loop (the kit's tests leave it off and call track / recheck themselves on unparented
-- instances; without frames the beat stays at the start time).
local function start(reg: { [string]: any }, within: Instance, root: Instance, wire: boolean): boolean
	if running then
		return true
	end
	local current = reg[RUNTIME_KEY]
	local own = script.Parent
	local settingsList: { Settings } = { Kit.Settings }
	local kits: { Instance } = {}
	if own then
		table.insert(kits, own)
	end
	if type(current) == "table" then
		local alive = type(current.beat) == "number" and os.clock() - current.beat <= DEAD_AFTER
		if alive and not newer(Kit.Version, tostring(current.version)) then
			if type(current.settings) == "table" then
				addUnique(current.settings, Kit.Settings)
			end
			if own and type(current.kits) == "table" then
				addUnique(current.kits, own)
			end
			return false
		end
		if type(current.settings) == "table" then
			for _, s in current.settings do
				addUnique(settingsList, s)
			end
		end
		if type(current.kits) == "table" then
			for _, k in current.kits do
				addUnique(kits, k)
			end
		end
		if type(current.stop) == "function" then
			pcall(current.stop) -- the older (or dead) copy detaches its rigs and disconnects
		end
	end
	local rt: Runtime = { version = Kit.Version, beat = os.clock(), settings = settingsList, kits = kits, stop = stop }
	registry, scope, world = reg, within, root
	reg[RUNTIME_KEY] = rt
	running = rt
	if not wire then
		return true
	end

	-- deferred: when it runs the tag is surely added (or removed); a stopped animator does nothing
	local function onAdded(inst: Instance)
		task.defer(function()
			if running == rt and inst:IsA("Model") then
				track(inst :: Model)
			end
		end)
	end
	local function onRemoved(inst: Instance)
		task.defer(function()
			if running == rt and inst:IsA("Model") and watched[inst :: Model] then
				refresh(inst :: Model, legacyAllowed())
			end
		end)
	end
	for _, tag in TAGS do
		table.insert(connections, CollectionService:GetInstanceAddedSignal(tag):Connect(onAdded))
		table.insert(connections, CollectionService:GetInstanceRemovedSignal(tag):Connect(onRemoved))
	end
	if not game:IsLoaded() then
		-- the first legacy decision waits for this (legacyAllowed is false until then)
		table.insert(connections, game.Loaded:Once(function()
			if running == rt then
				recheck()
			end
		end))
	end
	local since = 0
	table.insert(connections, RunService.PreSimulation:Connect(function(dt: number)
		rt.beat = os.clock() -- alive: waiting copies leave the animating to this one
		since += dt
		if since >= RECHECK then
			since = 0
			recheck()
		end
		local camera = Workspace.CurrentCamera
		local from = if camera then camera.CFrame.Position else Vector3.zero
		Animator.stepAll(dt, from, animateDistance())
	end))
	for _, tag in TAGS do
		for _, inst in CollectionService:GetTagged(tag) do
			if inst:IsA("Model") then
				track(inst :: Model)
			end
		end
	end
	return true
end

-- A waiting copy: every RECHECK seconds, take over when the running copy is gone (no runtime, or no fresh beat).
-- Stops when this copy runs, or when its own script left the place.
local function poll()
	if running == nil and script:IsDescendantOf(game) then
		start(shared :: any, Workspace, game, true)
	end
	if running == nil and script:IsDescendantOf(game) then
		task.delay(RECHECK, poll)
	else
		polling = false
	end
end

startPolling = function()
	if not polling then
		polling = true
		task.delay(RECHECK, poll)
	end
end

-- Client: animates every animal tagged Kit.BiomeTag (and Kit.Tag while the Free pack's kit v1.0 does not) in the
-- Workspace, one animator for every copy of the kit on this client. AnimateClient calls this; calling it again
-- does nothing.
function Kit.startAnimating()
	if requested or not RunService:IsClient() then
		return
	end
	requested = true
	if not start(shared :: any, Workspace, game, true) then
		startPolling()
	end
end

Kit.Animator = Animator
Kit.ClipPlayer = ClipPlayer
Animator.setExpression = Kit.setExpression -- v1.2: the Animator shows Face markers through it (one module, no cycle)

-- Internal hooks for the kit's own tests (BiomeKit.test.luau). Not part of the API; they may change in any version.
Kit._internal = {
	start = start,
	stop = stop,
	track = track,
	-- what a tag's removed signal does with a watched model
	untrack = function(model: Model)
		if watched[model] then
			refresh(model, legacyAllowed())
		end
	end,
	recheck = recheck,
	legacyAllowed = legacyAllowed,
	isFreeKit = isFreeKit,
	freeScript = freeScript,
	running = function(): boolean
		return running ~= nil
	end,
	RuntimeKey = RUNTIME_KEY,
}

return Kit
