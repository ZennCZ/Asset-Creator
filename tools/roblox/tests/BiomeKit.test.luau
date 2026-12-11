-- Biome packs · VoxelAnimalKit v1.2 tests (v1.1 behaviour + face expressions, section 18)
-- Run through Studio MCP execute_luau (datamodel_type "Edit") once Rojo has synced ReplicatedStorage.VoxelAnimalPipeline.BiomeKit.
-- Everything is built on unparented instances: nothing is added to or removed from the place.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local shared = ReplicatedStorage:FindFirstChild("VoxelAnimalPipeline")
local biomeKit = if shared then shared:FindFirstChild("BiomeKit") else nil
local kitModule = if biomeKit then biomeKit:FindFirstChild("VoxelAnimalKit") else nil
if not (kitModule and kitModule:IsA("ModuleScript")) then
	return "FAIL: ReplicatedStorage.VoxelAnimalPipeline.BiomeKit.VoxelAnimalKit missing (is Rojo connected?)"
end
local Kit = require(kitModule:Clone()) :: any
local Animator = Kit.Animator
local ClipPlayer = Kit.ClipPlayer

local passed, failed, log = 0, 0, {}
local function check(name: string, ok: boolean, detail: any?)
	if ok then
		passed += 1
	else
		failed += 1
		table.insert(log, "FAIL " .. name .. (if detail ~= nil then " -> " .. tostring(detail) else ""))
	end
end

local function angleX(cf: CFrame): number
	local rx = cf:ToEulerAnglesXYZ()
	return math.deg(rx)
end

-- Root -> Body (atlas page 1) -> Head (atlas page 2); clips pitch the head `angle` degrees at half time.
-- Returns the model, Body, Head, the Head's Motor6D and the FxFlash light.
local function makeRig(withMotion: boolean): (Model, MeshPart, MeshPart, Motor6D, PointLight)
	local model = Instance.new("Model")
	model.Name = "TestCritter"
	local root = Instance.new("Part")
	root.Name = "Root"
	root.Anchored = true
	root.Transparency = 1
	root.Size = Vector3.new(2, 3, 2)
	root.CFrame = CFrame.new(0, 1.5, 0)
	root.Parent = model
	model.PrimaryPart = root
	local function mesh(name: string, cf: CFrame, page: number): MeshPart
		local p = Instance.new("MeshPart")
		p.Name = name
		p.Size = Vector3.one
		p.CFrame = cf
		p:SetAttribute("AtlasPage", page)
		p:SetAttribute("Tex_Base", "rbxassetid://" .. (100 + page))
		p:SetAttribute("Tex_Golden", "rbxassetid://" .. (200 + page))
		p:SetAttribute("Tex_Crystal", "rbxassetid://" .. (300 + page))
		p:SetAttribute("Tex_Spectral", "rbxassetid://" .. (400 + page))
		p:SetAttribute("BaseMaterial", "Plastic")
		p:SetAttribute("BaseTransparency", 0)
		p:SetAttribute("BaseColor", Color3.new(1, 1, 1))
		p.Parent = model
		return p
	end
	local body = mesh("Body", CFrame.new(0, 1, 0), 1)
	local head = mesh("Head", CFrame.new(0, 2, -1), 2)
	local function motor(p0: BasePart, p1: BasePart, pivot: Vector3): Motor6D
		local m = Instance.new("Motor6D")
		m.Name = p1.Name
		m.Part0 = p0
		m.Part1 = p1
		m.C0 = p0.CFrame:Inverse() * CFrame.new(pivot)
		m.C1 = p1.CFrame:Inverse() * CFrame.new(pivot)
		m.Parent = p0
		return m
	end
	motor(root, body, Vector3.new(0, 1, 0))
	local headMotor = motor(body, head, Vector3.new(0, 1.5, -0.5))
	for key, id in { Tex_Base = 101, Tex_Golden = 201, Tex_Crystal = 301, Tex_Spectral = 401 } do
		model:SetAttribute(key, "rbxassetid://" .. id)
	end
	model:SetAttribute("RestHeight", 3)
	model:SetAttribute("WalkClipSpeed", 2)
	model:SetAttribute("RunClipSpeed", 6)
	local variants = Instance.new("Folder")
	variants.Name = "Variants"
	for page, name in { "Rainbow", "Rainbow_p2" } do
		local sa = Instance.new("SurfaceAppearance")
		sa.Name = name
		sa:SetAttribute("Page", page)
		sa.Parent = variants
	end
	variants.Parent = model
	local clips = Instance.new("Folder")
	clips.Name = "Clips"
	clips.Parent = model
	local function clip(name: string, length: number, loop: boolean, angle: number, marker: string?)
		local kfs = Instance.new("KeyframeSequence")
		kfs.Name = name
		kfs.Loop = loop
		for _, t in { 0, length / 2, length } do
			local kf = Instance.new("Keyframe")
			kf.Time = t
			local rootPose = Instance.new("Pose")
			rootPose.Name = "Root"
			rootPose.Weight = 0
			local bodyPose = Instance.new("Pose")
			bodyPose.Name = "Body"
			local headPose = Instance.new("Pose")
			headPose.Name = "Head"
			headPose.EasingStyle = Enum.PoseEasingStyle.Linear
			headPose.CFrame = if t == length / 2 then CFrame.Angles(math.rad(angle), 0, 0) else CFrame.identity
			bodyPose:AddSubPose(headPose)
			rootPose:AddSubPose(bodyPose)
			kf:AddPose(rootPose)
			if marker and t == length / 2 then
				local mk = Instance.new("KeyframeMarker")
				mk.Name = "Fx"
				mk.Value = marker
				kf:AddMarker(mk)
			end
			kf.Parent = kfs
		end
		kfs.Parent = clips
	end
	clip("Celebrate", 1, false, 30, "FxFlash")
	if withMotion then
		clip("Idle", 2, true, 10, nil)
		clip("Walk", 1, true, 20, nil)
		clip("Run", 0.5, true, 40, nil)
	end
	local light = Instance.new("PointLight")
	light.Name = "FxFlash"
	light.Enabled = false
	light:SetAttribute("Flash", 5)
	light.Parent = head
	return model, body, head, headMotor, light
end

-- 1 API: same functions as v1.0, plus the v1.1 fields
check("version", Kit.Version == "1.2", Kit.Version)
check("tags", Kit.Tag == "VoxelAnimal" and Kit.BiomeTag == "VoxelBiomeAnimal")
check("Spectral listed", table.find(Kit.Mutations, "Spectral") ~= nil)
for _, fn in { "spawn", "find", "list", "info", "mutations", "setMutation", "setOutline", "setMotion", "play", "stop", "toss", "startAnimating", "library" } do
	check("API " .. fn, type(Kit[fn]) == "function")
end

-- 2 ClipPlayer: looped sampling and markers
local rig, bodyPart, headPart, headMotor, light = makeRig(true)
local walk = ClipPlayer.parse(ClipPlayer.find(rig, "Walk"))
check("sampleAt 0.25 s", math.abs(angleX(ClipPlayer.sampleAt(walk, "Head", 0.25, 1, true)) - 10) < 0.01)
check("sampleAt wraps", math.abs(angleX(ClipPlayer.sampleAt(walk, "Head", 1.25, 1, true)) - 10) < 0.01)
check("sampleAt clamps a one-shot", math.abs(angleX(ClipPlayer.sampleAt(walk, "Head", 1.25, 1, false))) < 0.01)
check("markers parsed", #ClipPlayer.parse(ClipPlayer.find(rig, "Celebrate")).markers == 1)
local none1 = ClipPlayer.markersBetween(walk, 0, 0.5)
check("no markers: one shared frozen empty list", none1 == ClipPlayer.markersBetween(walk, 0.2, 0.9) and #none1 == 0 and table.isfrozen(none1))

-- 3 motion clips drive the joints (v1.1 model)
local r = Animator.attach(rig)
check("motion clips found", r ~= nil and r.motion ~= nil)
Kit.setMotion(rig, "walk", 0)
Animator.step(r, 0.3)
check("walk clip at 0.3 s", math.abs(angleX(headMotor.Transform) - 12) < 0.05, angleX(headMotor.Transform))
Kit.setMotion(rig, "walk", 3) -- 1.5x the clip speed (WalkClipSpeed 2, scale 1)
Animator.step(r, 0.1)
check("walk speed follows the ground speed", math.abs(angleX(headMotor.Transform) - 18) < 0.05, angleX(headMotor.Transform))
Kit.setMotion(rig, "run", 100) -- clamped to 2.2x, crossfades from walk
Animator.step(r, 0.1)
-- Walk -> Run keeps the step of the cycle: walk 0.45 / 1 s = run 0.225 / 0.5 s, + 0.1 s * 2.2 = 0.445 (8.8 deg);
-- the fading walk follows in step (0.89 s, 4.4 deg); blend 0.1 / 0.25 = 0.4 -> 4.4 + 0.4 * 4.4 = 6.16 deg
local a = angleX(headMotor.Transform)
check("run crossfades from walk", math.abs(a - 6.16) < 0.05, a)
check("run continues the walk phase", math.abs(r.motionTime - 0.445) < 1e-6, r.motionTime)

-- 4 clip markers fire effects
Kit.play(rig, "Celebrate")
Animator.step(r, 0.3)
check("no flash before the marker", light.Enabled == false)
Animator.step(r, 0.3)
check("marker flashes the light", light.Enabled == true)

-- 5 a model without Idle / Walk / Run clips keeps the procedural motion of v1.0
local old, _, _, oldHead = makeRig(false)
local r0 = Animator.attach(old)
check("no motion clips", r0 ~= nil and r0.motion == nil)
Kit.setMotion(old, "walk", 0)
Animator.step(r0, 0.2)
local expected = Animator.jointPose(r0, "Head", r0.time, r0.phase, 1, false, 3)
check("procedural walk", (oldHead.Transform.Position - expected.Position).Magnitude < 1e-4
	and oldHead.Transform.LookVector:Dot(expected.LookVector) > 0.99999)

-- 6 mutations with atlas pages
Kit.setMutation(rig, "Golden")
check("Golden page 1", bodyPart.TextureID == "rbxassetid://201", bodyPart.TextureID)
check("Golden page 2", headPart.TextureID == "rbxassetid://202", headPart.TextureID)
check("Golden metal", headPart.Material == Enum.Material.Metal)
Kit.setMutation(rig, "Rainbow")
local overlay2 = headPart:FindFirstChild("Rainbow")
local overlay1 = bodyPart:FindFirstChild("Rainbow")
check("Rainbow overlay of page 2", overlay2 ~= nil and overlay2:GetAttribute("Page") == 2)
check("Rainbow overlay of page 1", overlay1 ~= nil and overlay1:GetAttribute("Page") == 1)
check("Rainbow uses the base texture", headPart.TextureID == "rbxassetid://102", headPart.TextureID)
Kit.setMutation(rig, "Spectral")
check("Spectral texture", headPart.TextureID == "rbxassetid://402", headPart.TextureID)
check("Spectral see-through, no shadow", headPart.Transparency >= 0.449 and headPart.CastShadow == false, headPart.Transparency) -- float32: 0.45 is stored as 0.4499999881
check("Spectral sparkles", bodyPart:FindFirstChild("SpectralSparkles") ~= nil)
check("Spectral removed the overlay", headPart:FindFirstChild("Rainbow") == nil)
check("mutations() lists Spectral", table.find(Kit.mutations(rig), "Spectral") ~= nil)
Kit.setMutation(rig, "Normal")
check("Normal base texture page 2", headPart.TextureID == "rbxassetid://102", headPart.TextureID)
check("Normal opaque with shadow", headPart.Transparency == 0 and headPart.CastShadow == true)
check("Normal removed the sparkles", bodyPart:FindFirstChild("SpectralSparkles") == nil)
check("Mutation attribute cleared", rig:GetAttribute("Mutation") == nil)

-- 7 a v1.0 model of the Free pack behaves as with kit v1.0
local pack = ReplicatedStorage:FindFirstChild("CatchingAnimalsPack")
local animals = if pack then pack:FindFirstChild("Animals") else nil
local free: Model? = nil
if animals then
	for _, d in animals:GetDescendants() do
		if d:IsA("Model") and type(d:GetAttribute("Tex_Golden")) == "string" then
			free = d
			break
		end
	end
end
check("found a Free pack model", free ~= nil)
if free then
	local copy = free:Clone()
	Kit.setMutation(copy, "Golden")
	local allGolden = true
	for _, d in copy:GetDescendants() do
		if d:IsA("MeshPart") and d.TextureID ~= copy:GetAttribute("Tex_Golden") then
			allGolden = false
		end
	end
	check("v1.0 Golden on every part", allGolden)
	check("v1.0 has no Spectral", table.find(Kit.mutations(copy), "Spectral") == nil)
	Kit.setMutation(copy, "Normal")
	local allBase = true
	for _, d in copy:GetDescendants() do
		if d:IsA("MeshPart") and d.TextureID ~= copy:GetAttribute("Tex_Base") then
			allBase = false
		end
	end
	check("v1.0 Normal restores the base texture", allBase)
	local r1 = Animator.attach(copy)
	check("v1.0 model stays procedural", r1 ~= nil and r1.motion == nil)
	Animator.detach(copy)
	copy:Destroy() -- an unparented test clone, never part of the place
end

-- 8 the library next to the kit folder (biome pack layout <Pack>/Kit/VoxelAnimalKit + <Pack>/Animals)
local testPack = Instance.new("Folder")
testPack.Name = "CatchingAnimals_TestPack"
local kitFolder = Instance.new("Folder")
kitFolder.Name = "Kit"
kitFolder.Parent = testPack
local moduleCopy = kitModule:Clone()
moduleCopy.Parent = kitFolder
local lib = Instance.new("Folder")
lib.Name = "Animals"
lib.Parent = testPack
local template = makeRig(true)
template:SetAttribute("AnimalId", "TestCritter")
template.Parent = lib
local Kit2 = require(moduleCopy) :: any
check("library next to the kit", Kit2.library() == lib)
check("find in its own library", Kit2.find("TestCritter") == template)

-- helpers for the sections below (all on unparented instances)
local CollectionService = game:GetService("CollectionService")

local function near(x: number, y: number, tolerance: number?): boolean
	return math.abs(x - y) <= (tolerance or 1e-4) -- float32 properties and attributes
end

-- A world (stands in for the DataModel) with a "Workspace" (models animate there) and a "storage" folder.
local function sandbox(): (Folder, Folder, Folder)
	local world = Instance.new("Folder")
	world.Name = "TestWorld"
	local inside = Instance.new("Folder")
	inside.Name = "TestWorkspace"
	inside.Parent = world
	local outside = Instance.new("Folder")
	outside.Name = "TestStorage"
	outside.Parent = world
	return world, inside, outside
end

-- KeyframeMarker ("Fx" or `markerName`, value) at `time` of one of the model's clips (before the clip is parsed).
local function addMarker(model: Model, clipName: string, time: number, value: string, markerName: string?)
	local kfs = ClipPlayer.find(model, clipName) :: KeyframeSequence
	local kf: Keyframe? = nil
	for _, k in kfs:GetChildren() do
		if k:IsA("Keyframe") and math.abs(k.Time - time) < 1e-6 then
			kf = k
		end
	end
	if kf == nil then
		local nk = Instance.new("Keyframe")
		nk.Time = time
		nk.Parent = kfs
		kf = nk
	end
	local mk = Instance.new("KeyframeMarker")
	mk.Name = markerName or "Fx"
	mk.Value = value;
	(kf :: Keyframe):AddMarker(mk)
end

-- A Flash light (the rig's flash table counts how often a marker fired it).
local function addFlash(part: BasePart, name: string)
	local l = Instance.new("PointLight")
	l.Name = name
	l.Enabled = false
	l:SetAttribute("Flash", 5)
	l.Parent = part
end

-- 9 the tag rule: Kit.BiomeTag always, Kit.Tag only when legacy, decided per model and checked again
local KitT = require(kitModule:Clone()) :: any
local IT = KitT._internal
local AT = KitT.Animator
local regT = {}
local worldT, insideT, outsideT = sandbox()
check("runtime starts", IT.start(regT, insideT, worldT, false) == true and IT.running())
local function tagged(tags: { string }, withMotion: boolean): Model
	local m = makeRig(withMotion)
	for _, t in tags do
		CollectionService:AddTag(m, t)
	end
	m.Parent = insideT
	return m
end
local biomeM = tagged({ KitT.BiomeTag }, true)
local freeM = tagged({ KitT.Tag }, false)
local bothM = tagged({ KitT.BiomeTag, KitT.Tag }, true)
local plainM = tagged({}, true)
KitT.Settings.AnimateLegacy = false
for _, m in { biomeM, freeM, bothM, plainM } do
	IT.track(m) -- what the tag's added signal does
end
check("biome model animated", AT.get(biomeM) ~= nil)
check("AnimateLegacy false: Free model left alone", AT.get(freeM) == nil)
check("AnimateLegacy false: model with both tags animated", AT.get(bothM) ~= nil)
check("untagged model ignored", AT.get(plainM) == nil)
KitT.Settings.AnimateLegacy = true
IT.recheck()
check("AnimateLegacy true: Free model animated on the re-check", AT.get(freeM) ~= nil)
KitT.Settings.AnimateLegacy = false
IT.recheck()
check("AnimateLegacy false again: Free model detached, biome model kept", AT.get(freeM) == nil and AT.get(biomeM) ~= nil)
biomeM.Parent = outsideT
IT.track(biomeM) -- what its AncestryChanged handler does
check("out of the Workspace: detached", AT.get(biomeM) == nil)
biomeM.Parent = insideT
IT.track(biomeM)
check("back in the Workspace: attached", AT.get(biomeM) ~= nil)
CollectionService:RemoveTag(bothM, KitT.Tag)
IT.untrack(bothM) -- what the tag's removed signal does
check("one of two tags removed: still animated", AT.get(bothM) ~= nil)
CollectionService:RemoveTag(bothM, KitT.BiomeTag)
IT.untrack(bothM)
check("last tag removed: detached", AT.get(bothM) == nil)
local fakePack = Instance.new("Folder")
fakePack.Name = "CatchingAnimalsPack"
local fakeKit = Instance.new("Folder")
fakeKit.Name = "Kit"
fakeKit.Parent = fakePack
check("Kit folder without AnimateClient: no Free kit", IT.isFreeKit(fakeKit) == false)
-- test scripts have no Source and stay unparented: they never run
local fakeLocal = Instance.new("LocalScript")
fakeLocal.Name = "AnimateClient"
fakeLocal.Parent = fakeKit
check("a LocalScript AnimateClient in the pack folder is not the Free kit", IT.isFreeKit(fakeKit) == false)
check("a LocalScript AnimateClient in PlayerScripts counts", IT.freeScript(fakeLocal, true) == true)
fakeLocal:SetAttribute("VoxelAnimalKit", "1.1")
check("a biome pack's AnimateClient copy in PlayerScripts does not count", IT.freeScript(fakeLocal, true) == false)
fakeLocal.Parent = nil
-- a Script with RunContext Client, as the Free pack ships it
local function clientScriptNamed(name: string): (Script, boolean)
	local sc = Instance.new("Script")
	sc.Name = name
	local ok = pcall(function()
		sc.RunContext = Enum.RunContext.Client
	end)
	return sc, ok
end
local fakeClient, canSetContext = clientScriptNamed("AnimateClient")
fakeClient.Parent = fakeKit
check("Free kit found by its AnimateClient (Script, RunContext Client)", canSetContext and IT.isFreeKit(fakeKit) == true,
	if canSetContext then nil else "RunContext cannot be set here")
fakeClient:SetAttribute("VoxelAnimalKit", "1.1")
check("an AnimateClient with the VoxelAnimalKit attribute is not the Free kit", IT.isFreeKit(fakeKit) == false)
fakeClient:SetAttribute("VoxelAnimalKit", nil)
fakeClient.Enabled = false
check("a disabled AnimateClient does not count", IT.isFreeKit(fakeKit) == false)
KitT.Settings.AnimateLegacy = nil
local placePack = ReplicatedStorage:FindFirstChild("CatchingAnimalsPack")
local placeFree = placePack ~= nil and IT.isFreeKit(placePack:FindFirstChild("Kit"))
check("AnimateLegacy nil: follows the Free pack's kit", IT.legacyAllowed() == (game:IsLoaded() and not placeFree), placeFree)
local libT = Instance.new("Folder")
libT.Name = "Animals"
local biomeTemplate = makeRig(true)
biomeTemplate.Name = "TestBiome"
biomeTemplate:SetAttribute("AnimalId", "TestBiome")
CollectionService:AddTag(biomeTemplate, KitT.BiomeTag)
biomeTemplate.Parent = libT
local freeTemplate = makeRig(false)
freeTemplate.Name = "TestFree"
freeTemplate:SetAttribute("AnimalId", "TestFree")
freeTemplate.Parent = libT
KitT.Settings.Library = libT
local holder = Instance.new("Folder")
local spawnedBiome = KitT.spawn("TestBiome", CFrame.new(4, 0, 0), { parent = holder })
check("spawn keeps the template's biome tag", CollectionService:HasTag(spawnedBiome, KitT.BiomeTag)
	and not CollectionService:HasTag(spawnedBiome, KitT.Tag) and spawnedBiome.Parent == holder)
local spawnedFree = KitT.spawn("TestFree", nil, { parent = holder })
check("spawn tags a v1.0 template VoxelAnimal", CollectionService:HasTag(spawnedFree, KitT.Tag)
	and not CollectionService:HasTag(spawnedFree, KitT.BiomeTag) and spawnedFree.Parent == holder)
for _, v in { "1.1", "1.2" } do
	local untagged = makeRig(true)
	untagged.Name = "TestUntagged" .. v
	untagged:SetAttribute("AnimalId", untagged.Name)
	untagged:SetAttribute("KitVersion", v)
	untagged.Parent = libT
	local spawned = KitT.spawn(untagged.Name, nil, { parent = holder })
	check(`spawn: untagged template with KitVersion {v} gets the biome tag`, CollectionService:HasTag(spawned, KitT.BiomeTag)
		and not CollectionService:HasTag(spawned, KitT.Tag))
end
IT.stop()
check("stop detaches and clears the registry", not IT.running() and regT[IT.RuntimeKey] == nil and AT.get(biomeM) == nil)

-- 10 one animator per client for every copy of the kit (shared registry; here a test table)
local KA = require(kitModule:Clone()) :: any
-- KB sits in a Kit folder that looks like the Free pack's (CatchingAnimalsPack/Kit with a client AnimateClient)
local kbPack = Instance.new("Folder")
kbPack.Name = "CatchingAnimalsPack"
local kbKit = Instance.new("Folder")
kbKit.Name = "Kit"
kbKit.Parent = kbPack
local kbModule = kitModule:Clone()
kbModule.Parent = kbKit
local kbClient = clientScriptNamed("AnimateClient")
kbClient.Parent = kbKit
local KB = require(kbModule) :: any
local KC = require(kitModule:Clone()) :: any
local KD = require(kitModule:Clone()) :: any
KC.Version = "1.3"
KD.Version = "1.0.9"
local key = KA._internal.RuntimeKey
local reg = {}
local worldR, insideR = sandbox()
check("first copy runs", KA._internal.start(reg, insideR, worldR, false) == true and reg[key] ~= nil and reg[key].version == "1.2")
local entry = reg[key]
check("starting the running copy again changes nothing", KA._internal.start(reg, insideR, worldR, false) == true and reg[key] == entry)
local kbBefore = KA._internal.isFreeKit(kbKit)
check("a copy of the same version leaves it running", KB._internal.start(reg, insideR, worldR, false) == false and not KB._internal.running())
check("a waiting copy's Kit folder is never taken for the Free kit", canSetContext and kbBefore == true and KA._internal.isFreeKit(kbKit) == false,
	`before {kbBefore}, after {KA._internal.isFreeKit(kbKit)}`)
check("an older copy leaves it running", KD._internal.start(reg, insideR, worldR, false) == false and reg[key] == entry)
local herd, _, _, herdHead = makeRig(true)
herd:SetAttribute("Seed", 7)
CollectionService:AddTag(herd, KA.BiomeTag)
herd.Parent = insideR
KA._internal.track(herd)
KB._internal.track(herd) -- not running: does nothing
local ra = KA.Animator.get(herd)
check("only the running copy animates", ra ~= nil and KB.Animator.get(herd) == nil)
KA.Animator.step(ra, 0.3)
check("the running copy moves the joints", herdHead.Transform ~= CFrame.identity)
KB.Settings.AnimateLegacy = true -- set on a copy that left the animating to another one, after it started
check("a newer copy takes over", KC._internal.start(reg, insideR, worldR, false) == true and reg[key].version == "1.3")
check("the older copy stopped cleanly", not KA._internal.running() and KA.Animator.get(herd) == nil and herdHead.Transform == CFrame.identity)
KC._internal.track(herd)
check("the newer copy animates", KC.Animator.get(herd) ~= nil)
check("Settings of every copy count", KC._internal.legacyAllowed() == true)
check("Kit folders of the copies carry over to the newer copy", KC._internal.isFreeKit(kbKit) == false)
KC._internal.stop()
check("stopping the runtime clears the registry", reg[key] == nil and KC.Animator.get(herd) == nil)
-- a runtime whose beat stopped (its pack was removed) is replaced, even by the same version
local KE = require(kitModule:Clone()) :: any
local KF = require(kitModule:Clone()) :: any
local regDead = {}
check("a live runtime of the same version is kept", KE._internal.start(regDead, insideR, worldR, false) == true
	and KF._internal.start(regDead, insideR, worldR, false) == false)
local herd2, _, _, herd2Head = makeRig(true)
herd2:SetAttribute("Seed", 7)
CollectionService:AddTag(herd2, KE.BiomeTag)
herd2.Parent = insideR
KE._internal.track(herd2)
KE.Animator.step(KE.Animator.get(herd2), 0.3)
regDead[key].beat = os.clock() - 5
check("a dead runtime is replaced by the same version", KF._internal.start(regDead, insideR, worldR, false) == true
	and regDead[key] ~= nil and regDead[key].version == "1.2" and not KE._internal.running())
check("the dead copy's rigs are put back", KE.Animator.get(herd2) == nil and herd2Head.Transform == CFrame.identity)
KF._internal.stop()

-- 11 markers of looped motion clips
local mr, _, mHead = makeRig(true)
mr:SetAttribute("Seed", 5) -- start offset 5 * 0.37 = 1.85 s: wraps to 0.85 in the 1 s Walk
addMarker(mr, "Walk", 0.5, "FxStep")
addMarker(mr, "Run", 0, "FxRunStart")
addMarker(mr, "Celebrate", 0, "FxPop")
for _, n in { "FxStep", "FxRunStart", "FxPop" } do
	addFlash(mHead, n)
end
Kit.setMotion(mr, "walk", 2) -- 1x (WalkClipSpeed 2)
local rm = Animator.attach(mr)
local function fired(name: string): number
	return rm.flash[name] or 0
end
check("start offset wraps into the clip", near(rm.motionTime, 0.85, 1e-6), rm.motionTime)
Animator.step(rm, 0.01)
check("no marker right after attach", fired("FxStep") == 0, fired("FxStep"))
Animator.step(rm, 0.14) -- 1.0 = 0
Animator.step(rm, 0.6) -- 0.6
check("walk marker fires when passed", fired("FxStep") == 1, fired("FxStep"))
Animator.step(rm, 0.8) -- 1.4 = 0.4: wraps without passing 0.5
check("a wrap alone fires nothing", fired("FxStep") == 1, fired("FxStep"))
Animator.step(rm, 0.2) -- 0.6
check("once per loop", fired("FxStep") == 2, fired("FxStep"))
Kit.setMotion(mr, "walk", 3) -- 1.5x
Animator.step(rm, 0.3) -- + 0.45 = 1.05 = 0.05
check("rate change: wrap without the marker", fired("FxStep") == 2, fired("FxStep"))
Animator.step(rm, 0.32) -- + 0.48 = 0.53 (at 1x it would still be before the marker)
check("rate change: 1.5x reaches the marker sooner", fired("FxStep") == 3, fired("FxStep"))
Animator.step(rm, 1.4) -- + 2.1: two whole loops in one step
check("a step over whole loops fires the marker once", fired("FxStep") == 4, fired("FxStep"))
Kit.setMotion(mr, "idle")
Animator.step(rm, 0.1)
Kit.setMotion(mr, "run", 6) -- 1x (RunClipSpeed 6), entered from idle at 0
Animator.step(rm, 0.01)
check("a clip entered at 0 fires its marker at 0", fired("FxRunStart") == 1, fired("FxRunStart"))
Kit.setMotion(mr, "walk", 2)
Animator.step(rm, 0.1) -- run 0.01 / 0.5 = walk 0.02, + 0.1 = 0.12
Kit.setMotion(mr, "run", 6)
Animator.step(rm, 0.01) -- walk 0.12 / 1 = run 0.06, + 0.01 = 0.07
check("Walk <-> Run keep the phase (no restart at 0)", fired("FxRunStart") == 1 and near(rm.motionTime, 0.07, 1e-6), rm.motionTime)
Kit.play(mr, "Celebrate")
Animator.step(rm, 0.01)
check("a one-shot fires its marker at 0", fired("FxPop") == 1, fired("FxPop"))
Kit.play(mr, "Celebrate")
Animator.step(rm, 0.01)
check("restarting the one-shot fires it again", fired("FxPop") == 2, fired("FxPop"))

local celebrate = ClipPlayer.parse(ClipPlayer.find(mr, "Celebrate") :: KeyframeSequence) -- FxPop at 0, FxFlash at 0.5
local function values(list: { any }): string
	local out = {}
	for _, m in list do
		table.insert(out, m.value)
	end
	table.sort(out)
	return table.concat(out, ",")
end
check("looped: a step landing on the length fires the marker at 0", values(ClipPlayer.markersBetween(celebrate, 0.6, 1, false, true)) == "FxPop",
	values(ClipPlayer.markersBetween(celebrate, 0.6, 1, false, true)))
check("one-shot: reaching the end does not fire the marker at 0", #ClipPlayer.markersBetween(celebrate, 0.6, 1, false, false) == 0)
check("one-shot: held at the end fires nothing", #ClipPlayer.markersBetween(celebrate, 1, 1, false, false) == 0)

-- 12 an action clip at full weight holds back the motion markers
Kit.setMotion(mr, "walk", 2)
Animator.step(rm, 0.15) -- Celebrate at full weight (fade in 0.12 s)
rm.motionTime = 0.45
Animator.step(rm, 0.1) -- walk passes 0.5 under the clip
check("motion marker skipped under a full-weight action clip", fired("FxStep") == 4, fired("FxStep"))
Kit.stop(mr)
rm.motionTime = 0.45
Animator.step(rm, 0.1) -- the clip fades out (weight < 1): markers fire again
check("motion marker fires again while the action clip fades", fired("FxStep") == 5, fired("FxStep"))

-- 13 base look with non-default values, Crystal on page 2, a missing Rainbow_p2 / page texture
local br, bBody, bHead = makeRig(true)
local baseColor = Color3.fromRGB(200, 120, 40)
bBody:SetAttribute("BaseMaterial", "Neon")
bBody:SetAttribute("BaseTransparency", 0.2)
bBody:SetAttribute("BaseColor", baseColor)
Kit.setMutation(br, "Golden")
Kit.setMutation(br, "Normal")
check("Normal restores BaseMaterial", bBody.Material == Enum.Material.Neon, bBody.Material)
check("Normal restores BaseTransparency", near(bBody.Transparency, 0.2), bBody.Transparency)
check("Normal restores BaseColor", near(bBody.Color.R, baseColor.R, 1e-3) and near(bBody.Color.G, baseColor.G, 1e-3)
	and near(bBody.Color.B, baseColor.B, 1e-3), bBody.Color)
Kit.setMutation(br, "Spectral")
check("Spectral over BaseTransparency 0.2", near(bBody.Transparency, 0.45), bBody.Transparency)
Kit.setMutation(br, "Crystal")
check("Crystal page 2 texture", bHead.TextureID == "rbxassetid://302", bHead.TextureID)
check("Crystal page 1 texture", bBody.TextureID == "rbxassetid://301", bBody.TextureID)
check("Crystal glass on page 2", bHead.Material == Enum.Material.Glass and near(bHead.Transparency, 0.12), bHead.Transparency)
local bVariants = br:FindFirstChild("Variants")
local rainbow2 = if bVariants then bVariants:FindFirstChild("Rainbow_p2") else nil
if rainbow2 then
	rainbow2.Parent = nil -- the test rig's own overlay of page 2
end
local okRainbow, errRainbow = pcall(Kit.setMutation, br, "Rainbow")
check("missing Rainbow_p2 warns, no error", okRainbow, errRainbow)
check("page 2 stays without an overlay", bHead:FindFirstChild("Rainbow") == nil)
check("page 1 keeps its overlay", bBody:FindFirstChild("Rainbow") ~= nil)
bHead:SetAttribute("Tex_Golden", nil)
local okGolden, errGolden = pcall(Kit.setMutation, br, "Golden")
check("page 2 without its own texture falls back with a warning", okGolden and bHead.TextureID == "rbxassetid://201", errGolden or bHead.TextureID)

-- 14 the Spectral flicker is local (LocalTransparencyModifier) and goes away again
local sr, sBody, sHead = makeRig(true)
sr:SetAttribute("Seed", 11)
local rsp = Animator.attach(sr)
Kit.setMutation(sr, "Spectral")
Animator.step(rsp, 0.1)
local swing = 0.06 * (1 + math.sin(2 * math.pi * (rsp.time * 0.5 + rsp.seed)))
local wantLtm = math.min(swing, 0.95 - sHead.Transparency) / (1 - sHead.Transparency)
check("Spectral flicker on LocalTransparencyModifier", sHead.LocalTransparencyModifier > 0 and near(sHead.LocalTransparencyModifier, wantLtm, 1e-3),
	sHead.LocalTransparencyModifier)
check("Spectral flicker leaves Transparency alone", near(sHead.Transparency, 0.45), sHead.Transparency)
Kit.setMutation(sr, "Normal")
Animator.step(rsp, 0.1)
check("Normal resets the flicker", sHead.LocalTransparencyModifier == 0 and sBody.LocalTransparencyModifier == 0)
Kit.setMutation(sr, "Spectral")
Animator.step(rsp, 0.1)
Animator.detach(sr)
check("detach resets the flicker", sHead.LocalTransparencyModifier == 0 and sBody.LocalTransparencyModifier == 0)

-- 15 detach puts back FxMotion emitters and lights
local fr, fBody, _, fHeadMotor, fFlash = makeRig(true)
fr:SetAttribute("Seed", 13)
local dust = Instance.new("ParticleEmitter")
dust.Name = "FxDust"
dust.Enabled = false
dust.Rate = 0
dust:SetAttribute("FxMotion", "walk")
dust.Parent = fBody
local glow = Instance.new("PointLight")
glow.Name = "FxGlow"
glow.Brightness = 3
glow:SetAttribute("PulsePeriod", 2)
glow.Parent = fBody
Kit.setMotion(fr, "walk", 2)
local rf = Animator.attach(fr)
Animator.step(rf, 0.2)
check("FxMotion emitter runs in its motion", dust.Enabled == true)
check("pulse light pulses", glow.Brightness < 2.99 and glow.Brightness > 1.19, glow.Brightness)
Kit.play(fr, "Celebrate")
Animator.step(rf, 0.6) -- passes the FxFlash marker at 0.5
check("marker flash is on", fFlash.Enabled == true)
Animator.detach(fr)
check("detach turns FxMotion emitters off", dust.Enabled == false)
check("detach restores the pulse brightness", near(glow.Brightness, 3), glow.Brightness)
check("detach turns a flashing light off", fFlash.Enabled == false)
check("detach resets the joints", fHeadMotor.Transform == CFrame.identity)

-- 16 a mode switch in the middle of a crossfade goes on from the pose shown
local cr, _, _, cHeadMotor = makeRig(true)
cr:SetAttribute("Seed", 2)
Kit.setMotion(cr, "walk", 2)
local rc = Animator.attach(cr)
Animator.step(rc, 0.3)
Kit.setMotion(cr, "run", 6)
Animator.step(rc, 0.1) -- crossfade walk -> run at 0.4
local shown = angleX(cHeadMotor.Transform)
Kit.setMotion(cr, "walk", 2)
Animator.step(rc, 1e-4)
check("back to walk mid-crossfade: no pop", math.abs(angleX(cHeadMotor.Transform) - shown) < 0.2, `{shown} -> {angleX(cHeadMotor.Transform)}`)
check("back to walk mid-crossfade: the blend goes on", near(rc.blend, 0.6, 0.01), rc.blend)
shown = angleX(cHeadMotor.Transform)
Kit.setMotion(cr, "idle")
Animator.step(rc, 1e-4)
check("a third clip mid-crossfade starts from the shown pose", math.abs(angleX(cHeadMotor.Transform) - shown) < 0.2, `{shown} -> {angleX(cHeadMotor.Transform)}`)
Animator.step(rc, 0.3)
check("the crossfade ends", rc.blend == 1 and rc.fromPose == nil and rc.fromMode == nil)

-- 17 a looped motion step that lands exactly on the clip length fires the marker at 0 once
local lr, _, lHead = makeRig(true)
lr:SetAttribute("Seed", 1)
addMarker(lr, "Run", 0, "FxLoop")
addFlash(lHead, "FxLoop")
Kit.setMotion(lr, "run", 6) -- 1x (RunClipSpeed 6)
local rl = Animator.attach(lr)
rl.motionTime = 0.25
rl.motionFresh = false
Animator.step(rl, 0.25) -- 0.5 = the Run length
check("looped motion landing on the length fires the marker at 0", (rl.flash.FxLoop or 0) == 1, rl.flash.FxLoop)
Animator.step(rl, 0.01)
check("... and not again on the next step", (rl.flash.FxLoop or 0) == 1, rl.flash.FxLoop)

-- 18 face expressions (v1.2): Kit.setExpression, mutations, Face markers, clip starts
check("API setExpression", type(Kit.setExpression) == "function" and Animator.setExpression == Kit.setExpression)
-- a Face part on atlas page 3 (its page textures 103 / 203 / 303 / 403 are the default face, Neutral)
local function addFace(model: Model, head: MeshPart): MeshPart
	local face = Instance.new("MeshPart")
	face.Name = "Face"
	face.Size = Vector3.one
	face.CFrame = head.CFrame * CFrame.new(0, 0, -0.6)
	face:SetAttribute("AtlasPage", 3)
	for key, id in { Tex_Base = 103, Tex_Golden = 203, Tex_Crystal = 303, Tex_Spectral = 403 } do
		face:SetAttribute(key, "rbxassetid://" .. id)
	end
	face:SetAttribute("Expr_Blink", "rbxassetid://901")
	face:SetAttribute("Expr_Blink_Golden", "rbxassetid://911")
	face:SetAttribute("Expr_Blink_Crystal", "rbxassetid://921")
	face:SetAttribute("Expr_Blink_Spectral", "rbxassetid://931")
	face:SetAttribute("Expr_Ping", "rbxassetid://902") -- no mutation textures of its own
	face:SetAttribute("Expr_Focus", "rbxassetid://903")
	face:SetAttribute("BaseMaterial", "Plastic")
	face:SetAttribute("BaseTransparency", 0)
	face:SetAttribute("BaseColor", Color3.new(1, 1, 1))
	face.TextureID = "rbxassetid://103"
	face.Parent = model
	local m = Instance.new("Motor6D")
	m.Name = "Face"
	m.Part0 = head
	m.Part1 = face
	m.C0 = head.CFrame:Inverse() * face.CFrame
	m.C1 = CFrame.identity
	m.Parent = head
	local sa = Instance.new("SurfaceAppearance")
	sa.Name = "Rainbow_p3"
	sa:SetAttribute("Page", 3)
	sa.Parent = model:FindFirstChild("Variants")
	model:SetAttribute("FacePart", "Face")
	model:SetAttribute("FaceDefault", "Neutral")
	return face
end

-- a model without a face: setExpression refuses, Face markers change nothing
local nf, _, nfHead = makeRig(true)
addMarker(nf, "Walk", 0.25, "Blink", "Face")
nf:SetAttribute("Seed", 0)
check("no face: setExpression returns false", Kit.setExpression(nf, "Blink") == false and nf:GetAttribute("Expression") == nil)
Kit.setMotion(nf, "walk", 2)
local rnf = Animator.attach(nf)
check("no face: the rig has no face", rnf ~= nil and rnf.face == false)
Animator.step(rnf, 0.3) -- passes the Face marker at 0.25
check("no face: a Face marker changes nothing", nf:GetAttribute("Expression") == nil and nfHead.TextureID == "", nfHead.TextureID)
Animator.detach(nf)

local xr, _, xHead = makeRig(true)
local xFace = addFace(xr, xHead)
check("setExpression Blink", Kit.setExpression(xr, "Blink") == true and xFace.TextureID == "rbxassetid://901"
	and xr:GetAttribute("Expression") == "Blink", xFace.TextureID)
Kit.setMutation(xr, "Golden")
check("setMutation shows the expression again (Golden)", xFace.TextureID == "rbxassetid://911", xFace.TextureID)
check("the other parts get their Golden page", xHead.TextureID == "rbxassetid://202", xHead.TextureID)
Kit.setMutation(xr, "Crystal")
check("Crystal expression", xFace.TextureID == "rbxassetid://921", xFace.TextureID)
Kit.setMutation(xr, "Spectral")
check("Spectral expression", xFace.TextureID == "rbxassetid://931", xFace.TextureID)
Kit.setMutation(xr, "Rainbow")
local xOverlay = xFace:FindFirstChild("Rainbow")
check("Rainbow keeps the default face", xFace.TextureID == "rbxassetid://103" and xr:GetAttribute("Expression") == "Blink", xFace.TextureID)
check("Rainbow overlay of the face page", xOverlay ~= nil and xOverlay:GetAttribute("Page") == 3)
check("Rainbow: setExpression keeps the default face", Kit.setExpression(xr, "Ping") == true and xFace.TextureID == "rbxassetid://103")
Kit.setMutation(xr, "Normal")
check("back to Normal shows the expression again", xFace.TextureID == "rbxassetid://902", xFace.TextureID)
Kit.setMutation(xr, "Golden")
check("Golden without its own Ping texture: the Golden default face", xFace.TextureID == "rbxassetid://203", xFace.TextureID)
Kit.setMutation(xr, "Normal")
check("default by name", Kit.setExpression(xr, "Neutral") == true and xFace.TextureID == "rbxassetid://103"
	and xr:GetAttribute("Expression") == nil, xFace.TextureID)
Kit.setExpression(xr, "Blink")
check("nil = the default", Kit.setExpression(xr, nil) == true and xFace.TextureID == "rbxassetid://103" and xr:GetAttribute("Expression") == nil)
check("unknown expression: false, nothing changes", Kit.setExpression(xr, "Grin") == false and xFace.TextureID == "rbxassetid://103")

-- the Animator: Face markers, clip starts, action clips own the face, mutation changes, detach
addMarker(xr, "Walk", 0.25, "Ping", "Face")
addMarker(xr, "Walk", 0.75, "Neutral", "Face")
addMarker(xr, "Celebrate", 0, "Focus", "Face")
addMarker(xr, "Celebrate", 0.5, "Blink", "Face")
xr:SetAttribute("Seed", 0) -- start offset 0
Kit.setExpression(xr, "Blink")
Kit.setMotion(xr, "idle")
local rx = Animator.attach(xr)
check("a rig with a face", rx ~= nil and rx.face == true)
Animator.step(rx, 0.01)
check("attach: the Idle clip's face (no Face marker: the default)", xFace.TextureID == "rbxassetid://103", xFace.TextureID)
Kit.setMotion(xr, "walk", 2) -- 1x, entered from idle at 0
Animator.step(rx, 0.1) -- walk 0.1
check("walk entered at 0: the default face", xFace.TextureID == "rbxassetid://103", xFace.TextureID)
Animator.step(rx, 0.2) -- walk 0.3: passes Ping at 0.25
check("a Face marker of the motion clip", xFace.TextureID == "rbxassetid://902" and xr:GetAttribute("Expression") == "Ping", xFace.TextureID)
Kit.play(xr, "Celebrate")
Animator.step(rx, 0.01) -- celebrate 0.01, walk 0.31
check("an action clip starts with its Face marker at 0", xFace.TextureID == "rbxassetid://903", xFace.TextureID)
Animator.step(rx, 0.3) -- celebrate 0.31, walk 0.61
Animator.step(rx, 0.3) -- celebrate 0.61 passes Blink at 0.5; walk 0.91 passes Neutral at 0.75 under the action clip
check("the action clip's Face marker; motion Face markers wait", xFace.TextureID == "rbxassetid://901", xFace.TextureID)
Animator.step(rx, 0.5) -- celebrate reaches its end (holds, starts fading); walk 1.41 = 0.41
Animator.step(rx, 0.2) -- faded out: the walk's face at 0.41 (Ping since 0.25) comes back
check("when the action clip ends, the motion clip's face comes back", rx.clip == nil and xFace.TextureID == "rbxassetid://902", xFace.TextureID)
Kit.setExpression(xr, "Blink")
xr:SetAttribute("Mutation", "Golden") -- as if a Script's setMutation replicated (the Face texture is not touched here)
Animator.step(rx, 0.01)
check("a Mutation change shows the current expression in its colours", xFace.TextureID == "rbxassetid://911", xFace.TextureID)
xr:SetAttribute("Mutation", nil)
Animator.step(rx, 0.01)
check("... and back", xFace.TextureID == "rbxassetid://901", xFace.TextureID)
Kit.setMotion(xr, "idle")
Animator.step(rx, 0.01)
check("switching to a clip without a Face marker at its start: the default face", xFace.TextureID == "rbxassetid://103", xFace.TextureID)
Kit.play(xr, "Celebrate")
Animator.step(rx, 0.01)
check("restarting the action clip shows its start face again", xFace.TextureID == "rbxassetid://903", xFace.TextureID)
Animator.detach(xr)
check("detach shows the default face", xFace.TextureID == "rbxassetid://103" and xr:GetAttribute("Expression") == nil, xFace.TextureID)

return string.format("%d passed, %d failed\n%s", passed, failed, table.concat(log, "\n"))
