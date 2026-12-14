--!strict
-- InstallProp (edit-time build tool, NOT shipped; run through Studio MCP execute_luau, datamodel "Edit")
--
-- Builds a voxel prop into ServerStorage.PropSource.<Name>: ONE anchored Model of MeshParts (one per exported
-- object, PrimaryPart = <Name>, pivot at the bottom centre with no rotation, standing on y = 0) with the textures of
-- OUR uploaded atlas decals, collision, glass, neon, the asset.json PointLight and the fx (built by FxBuild, ranges in
-- studs), plus a client Script "PropFxRunner" that starts PropFx (kit) for pulsing lights and fired bursts.
--
-- A ModuleScript: Rojo (default.project.json) syncs this file to ServerStorage.BiomePackTools.InstallProp, FxBuild to
-- BiomePackTools.FxBuild and work/roblox/props to BiomePackTools.PropBundles, so the data of a prop is the
-- ModuleScript PropBundles.<Name> (= work/roblox/props/<Name>.json from tools/roblox/prop_bundle.py).
-- JSON -> Lua: a null field is absent (glass / light of a prop without them), [] and {} are both empty tables.
-- One-line calls (prop_bundle.py prints them; the clone always runs the synced Source):
--   return require(game.ServerStorage.BiomePackTools.InstallProp:Clone())("install", "<Name>")
--   ("check", name)          -> JSON summary of the synced bundle (read-only): stamp (compare it with the one
--                               prop_bundle.py printed), page map, unresolved decal keys, structure problems
--   ("images", name, extra?) -> JSON { [ledgerKey] = imageId } for the atlas decals still to resolve (the image id
--                               behind each uploaded Decal); store them with prop_bundle.py <slug> --images '<json>'.
--                               extra = { keys = { ledgerKey, ... } } or { limit = n, offset = m } splits the calls
--   ("install", name, extra?) -> JSON report; replaces only ServerStorage.PropSource.<Name>. The previous build moves
--                               to PropSource._Previous.<Name> (one generation). One ChangeHistoryService recording:
--                               Ctrl+Z undoes the whole install. extra = { rotate = "x90" | "none" | "x-90" } forces
--                               the stand-up rotation (default: chosen from the measured height, see below).
-- Touches nothing outside ServerStorage.PropSource.
--
-- Orientation [Measured 2026-12-14]: an FBX uploaded as an Open Cloud Model arrives Z-up (lying). The installer
-- measures a world AABB over the corners of all parts (not GetBoundingBox, which is pivot-relative) for the
-- rotations x90 (CFrame.Angles(math.rad(90), 0, 0), the measured fix), none and x-90 about the box centre and keeps
-- the one whose height matches the bundle's heightStuds (5 %); among equals the one with <Name> (lid / top) above
-- <Name>_P2, then the order x90, none, x-90. The front faces -Z (no yaw). The inserted Model and its PackageLink are
-- dropped: the parts move into a fresh Model, so PivotTo(CFrame.new(pos)) keeps the prop upright afterwards.

local ChangeHistoryService = game:GetService("ChangeHistoryService")
local CollectionService = game:GetService("CollectionService")
local HttpService = game:GetService("HttpService")
local InsertService = game:GetService("InsertService")
local ServerStorage = game:GetService("ServerStorage")

local SOURCE = "PropSource"
local PREVIOUS = "_Previous" -- PropSource._Previous.<Name> = the build the last install replaced
local TAG = "VoxelProp"
local LIGHT_NAME = "PropLight"
local RUNNER = "PropFxRunner"
local HEIGHT_TOLERANCE = 0.05 -- of heightStuds (at least 0.1 stud)
local ROTATIONS: { { name: string, cf: CFrame } } = {
	{ name = "x90", cf = CFrame.Angles(math.rad(90), 0, 0) },
	{ name = "none", cf = CFrame.identity },
	{ name = "x-90", cf = CFrame.Angles(math.rad(-90), 0, 0) },
}

-- the client Script that starts PropFx (tools/roblox/kit/PropFx.luau) when the prop is in the Workspace
local RUNNER_SOURCE = [[
-- PropFxRunner (added by InstallProp): starts PropFx on this client (pulsing lights, bursts the server fires).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local model = script.Parent
if not (model and model:IsA("Model") and model:IsDescendantOf(workspace)) then
	return
end
local module = ReplicatedStorage:FindFirstChild("PropFx", true)
if module == nil then
	local shared = ReplicatedStorage:WaitForChild("VoxelAnimalPipeline", 10)
	module = if shared then shared:FindFirstChild("PropFx", true) else nil
end
if module and module:IsA("ModuleScript") then
	(require :: any)(module).start(model)
else
	warn(model.Name .. ": PropFx is not in ReplicatedStorage (sync the kit), its lights do not pulse")
end
]]

-- a ModuleScript under ServerStorage.BiomePackTools, required through a clone (require caches per instance)
local function requireClone(source: Instance, what: string): any
	local copy = source:Clone()
	local ok, result = pcall(require :: any, copy)
	copy:Destroy()
	if not ok then
		error(`{what} did not load: {tostring(result)}`)
	end
	return result
end

local function tools(): Instance?
	return ServerStorage:FindFirstChild("BiomePackTools")
end

local function loadFxBuild(): any
	local folder = tools()
	local module = if folder then folder:FindFirstChild("FxBuild") else nil
	if not (module and module:IsA("ModuleScript")) then
		error("no ServerStorage.BiomePackTools.FxBuild: is Rojo connected (default.project.json)?")
	end
	return requireClone(module, "FxBuild")
end
local FxBuild = loadFxBuild()

local function ensure(parent: Instance, name: string): Instance
	local f = parent:FindFirstChild(name)
	if f == nil then
		f = Instance.new("Folder")
		f.Name = name
		f.Parent = parent
	end
	return f :: Instance
end

-- bundle table from the Rojo-synced ModuleScript ServerStorage.BiomePackTools.PropBundles.<Name>
local function fetch(name: string): any
	local folder = tools()
	local bundles = if folder then folder:FindFirstChild("PropBundles") else nil
	local source = if bundles then bundles:FindFirstChild(name) else nil
	if not (source and source:IsA("ModuleScript")) then
		error(
			`no bundle ServerStorage.BiomePackTools.PropBundles.{name}: is Rojo connected (default.project.json maps`
				.. ` "PropBundles" to work/roblox/props) and did tools/roblox/prop_bundle.py <slug> run?`
		)
	end
	local data = requireClone(source, `bundle {name}`)
	if type(data) ~= "table" or data.kind ~= "prop" or data.name ~= name or type(data.parts) ~= "table" then
		error(`bundle {name} is not a prop install bundle of {name} (re-run tools/roblox/prop_bundle.py <slug>)`)
	end
	return data
end

-- "opaque" | "glass" | "neon" for an object of prop `name`, nil for a stranger
local function objectKind(name: string, obj: string): string?
	if obj == name or string.match(obj, "^" .. name .. "_P%d+$") then
		return "opaque"
	elseif obj == name .. "_Glass" then
		return "glass"
	elseif obj == name .. "_Neon" then
		return "neon"
	end
	return nil
end

local function collisionFidelity(value: any): Enum.CollisionFidelity?
	local ok, item = pcall(function()
		return (Enum.CollisionFidelity :: any)[value]
	end)
	return if ok then item else nil
end

local function structureProblems(b: any): { string }
	local problems: { string } = {}
	local known: { [string]: boolean } = {}
	for _, obj in b.objects or {} do
		known[obj] = true
		if b.parts[obj] == nil then
			table.insert(problems, `object {obj}: no page in parts`)
		end
		if objectKind(b.name, obj) == nil then
			table.insert(problems, `object {obj}: not {b.name}, {b.name}_P<k>, {b.name}_Glass or {b.name}_Neon`)
		end
	end
	if not known[b.name] then
		table.insert(problems, `main object {b.name} missing`)
	end
	if collisionFidelity(b.collision) == nil then
		table.insert(problems, `collision {tostring(b.collision)} is not a CollisionFidelity`)
	end
	if (b.glass ~= nil) ~= (known[b.name .. "_Glass"] == true) then
		table.insert(problems, `glass settings and object {b.name}_Glass do not match`)
	end
	if b.light and not known[b.light.at or ""] then
		table.insert(problems, `light at {tostring(b.light.at)}: not an object`)
	end
	for _, fx in b.fx or {} do
		if not known[fx.part or ""] then
			table.insert(problems, `fx {fx.name}: part {fx.part} is not an object`)
		end
		if not FxBuild.KINDS[fx.kind] then
			table.insert(problems, `fx {fx.name}: unknown kind {fx.kind}`)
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

local function textureWarnings(b: any): { string }
	local out: { string } = {}
	for _, obj in b.objects or {} do
		local part = b.parts[obj]
		if part and (type(part.tex) ~= "string" or part.tex == "") then
			table.insert(out, `part {obj}: texture page {part.page} not resolved (run "images", then prop_bundle.py --images)`)
		end
	end
	return out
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

-- world AABB over the corners of the parts, each moved by xf first
local function aabb(parts: { BasePart }, xf: CFrame): (Vector3, Vector3)
	local lo = Vector3.one * math.huge
	local hi = -lo
	for _, p in parts do
		local cf = xf * p.CFrame
		local half = p.Size / 2
		for _, sx in { -1, 1 } do
			for _, sy in { -1, 1 } do
				for _, sz in { -1, 1 } do
					local c = cf * Vector3.new(half.X * sx, half.Y * sy, half.Z * sz)
					lo = lo:Min(c)
					hi = hi:Max(c)
				end
			end
		end
	end
	return lo, hi
end

local function round(x: number): number
	return math.floor(x * 1000 + 0.5) / 1000
end

local function check(name: string): string
	local b = fetch(name)
	local pages: { [string]: number } = {}
	for obj, part in b.parts do
		pages[obj] = part.page
	end
	local problems = structureProblems(b)
	return HttpService:JSONEncode({
		name = b.name,
		slug = b.slug,
		stamp = b.stamp or false,
		model = if type(b.model) == "number" then b.model else false,
		heightStuds = b.heightStuds,
		collision = b.collision,
		objects = b.objects,
		pages = pages,
		fx = #(b.fx or {}),
		light = b.light ~= nil,
		texturesMissing = #textureWarnings(b),
		decalsToResolve = #decalKeys(b),
		decalKeys = decalKeys(b),
		problems = problems,
		ok = #problems == 0, -- structure only; textures are reported above
	})
end

local function images(name: string, extra: any?): string
	local b = fetch(name)
	local decals = b.decals or {}
	local keys = decalKeys(b)
	local opts: any = extra
	if type(opts) == "table" and type(opts.keys) == "table" then
		keys = {}
		for _, key in opts.keys do
			if decals[key] == nil then
				error(`images: {key} is not a decal to resolve of the {name} bundle (see "check" decalKeys)`)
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

local function install(name: string, extra: any?, undo: boolean): string
	local b = fetch(name)
	if type(b.model) ~= "number" then
		error(`{name}: the bundle has no model asset id (upload first, then run prop_bundle.py)`)
	end
	local opts: any = if type(extra) == "table" then extra else {}
	local warnings: { string } = textureWarnings(b)
	for _, problem in structureProblems(b) do
		table.insert(warnings, problem)
	end

	-- the inserted asset: one BasePart per object (its Model, PackageLink and anything else are dropped)
	local asset = InsertService:LoadAsset(b.model)
	local found: { [string]: BasePart } = {}
	local strangers: { string } = {}
	for _, d in asset:GetDescendants() do
		if d:IsA("BasePart") then
			if found[d.Name] or b.parts[d.Name] == nil then
				table.insert(strangers, d.Name)
			else
				found[d.Name] = d
			end
		end
	end
	if #strangers > 0 then
		table.insert(warnings, `the model asset has parts that are no object of the bundle: {table.concat(strangers, ", ")}`)
	end
	local list: { BasePart } = {}
	for _, obj in b.objects do
		if found[obj] then
			table.insert(list, found[obj])
		else
			table.insert(warnings, `missing mesh {obj}`)
		end
	end
	local main = found[b.name]
	if main == nil then
		asset:Destroy()
		error(`{name}: the model asset {b.model} has no part {name}`)
	end

	-- stand it up: pick the rotation whose AABB height matches heightStuds (see the header)
	local lo0, hi0 = aabb(list, CFrame.identity)
	local centre = (lo0 + hi0) / 2
	local want = b.heightStuds
	local tolerance = math.max(want * HEIGHT_TOLERANCE, 0.1)
	local p2 = found[b.name .. "_P2"]
	local best: any = nil
	for i, rot in ROTATIONS do
		local xf = CFrame.new(centre) * rot.cf * CFrame.new(-centre)
		local lo, hi = aabb(list, xf)
		local err = math.abs((hi.Y - lo.Y) - want)
		local cand = {
			name = rot.name,
			xf = xf,
			order = i,
			err = err,
			fits = err <= tolerance,
			height = hi.Y - lo.Y,
			top = if p2 then (xf * main.Position).Y > (xf * p2.Position).Y else nil,
		}
		if opts.rotate ~= nil then
			if opts.rotate == rot.name then
				best = cand
			end
		elseif best == nil then
			best = cand
		else
			local function rank(c: any): { number }
				return { if c.fits then 0 else 1, if c.top == false then 1 else 0, if c.fits then 0 else c.err, c.order }
			end
			local a, z = rank(cand), rank(best)
			for k = 1, 4 do
				if a[k] ~= z[k] then
					if a[k] < z[k] then
						best = cand
					end
					break
				end
			end
		end
	end
	if best == nil then
		asset:Destroy()
		error(`extra.rotate must be "x90", "none" or "x-90", got {tostring(opts.rotate)}`)
	end
	if not best.fits then
		table.insert(warnings, `height {round(best.height)} studs after rotation {best.name} is not heightStuds {want}`)
	end
	if best.top == false then
		table.insert(warnings, `{name} ends below {name}_P2 after rotation {best.name} (upside down? pass extra.rotate)`)
	end
	local lo, hi = aabb(list, best.xf)
	local bottom = Vector3.new((lo.X + hi.X) / 2, lo.Y, (lo.Z + hi.Z) / 2)
	local move = CFrame.new(-bottom) * best.xf
	local size = hi - lo

	local model = Instance.new("Model")
	model.Name = name
	local appearances = 0
	local textured = 0
	for _, obj in b.objects do
		local part = found[obj]
		if part == nil then
			continue
		end
		part.CFrame = move * part.CFrame
		part.Anchored = true
		for _, child in part:GetChildren() do
			if child:IsA("SurfaceAppearance") then
				child:Destroy() -- an FBX SurfaceAppearance would hide our TextureID
				appearances += 1
			end
		end
		local info = b.parts[obj]
		part:SetAttribute("AtlasPage", info.page)
		if part:IsA("MeshPart") and type(info.tex) == "string" and info.tex ~= "" then
			part.TextureID = info.tex
			textured += 1
		end
		local kind = objectKind(name, obj)
		if kind == "glass" then
			part.Transparency = if b.glass and type(b.glass.transparency) == "number" then b.glass.transparency else 0.4
			part.Material = Enum.Material.Glass
			part.CanCollide = false
		elseif kind == "neon" then
			part.Material = Enum.Material.Neon
			part.CanCollide = false
		else
			part.CanCollide = true
			local fidelity = collisionFidelity(b.collision)
			local ok = fidelity ~= nil and part:IsA("MeshPart") and pcall(function()
				(part :: MeshPart).CollisionFidelity = fidelity :: Enum.CollisionFidelity
			end)
			if not ok then
				table.insert(warnings, `part {obj}: CollisionFidelity {tostring(b.collision)} not set`)
			end
		end
		part.Parent = model
	end
	asset:Destroy()
	model.PrimaryPart = main
	main.PivotOffset = main.CFrame:Inverse() -- pivot = bottom centre at the origin, no rotation
	if appearances > 0 then
		table.insert(warnings, `removed {appearances} SurfaceAppearance(s) of the FBX`)
	end

	local light = b.light
	if light then
		local host = model:FindFirstChild(light.at or "")
		if host and host:IsA("BasePart") then
			local pl = Instance.new("PointLight")
			pl.Name = LIGHT_NAME
			pl.Color = Color3.fromHex(light.color)
			pl.Range = math.clamp(light.range or 8, 0, 60)
			pl.Brightness = light.brightness or 1
			pl.Shadows = false
			pl.Parent = host
		else
			table.insert(warnings, `light: no part {tostring(light.at)}`)
		end
	end

	local h = size.Y
	local runtime = false
	for _, fx in b.fx or {} do
		local warning = FxBuild.addFx(model, fx, h, "studs")
		if warning then
			table.insert(warnings, warning)
		elseif fx.kind == "light" or fx.burst then
			runtime = true -- pulse / flash lights and burst emitters need PropFx at run time
		end
	end
	local runner: string | boolean = false
	if runtime then
		local runnerScript = Instance.new("Script")
		runnerScript.Name = RUNNER
		local ok, err = pcall(function()
			runnerScript.RunContext = Enum.RunContext.Client
			runnerScript.Source = RUNNER_SOURCE
		end)
		if ok then
			runnerScript.Parent = model
			runner = runnerScript:GetFullName()
		else
			runnerScript:Destroy()
			table.insert(warnings, `{RUNNER} not added ({tostring(err)}): call PropFx.start(model) from game code`)
		end
	end

	model:SetAttribute("PropName", name)
	model:SetAttribute("PropSlug", b.slug)
	model:SetAttribute("HeightStuds", round(h))
	model:SetAttribute("Stamp", b.stamp)
	model.ModelStreamingMode = Enum.ModelStreamingMode.Atomic
	CollectionService:AddTag(model, TAG)

	-- swap: the old build moves to our _Previous folder (one generation), nothing else is touched
	local source = ensure(ServerStorage, SOURCE)
	local previous: string | boolean = false
	local current = source:FindFirstChild(name)
	if current then
		local parked = ensure(source, PREVIOUS)
		local older = parked:FindFirstChild(name)
		if older then
			older:Destroy() -- the generation before, inside our own _Previous folder
		end
		current.Parent = parked
		previous = current:GetFullName()
	end
	model.Parent = source

	local fxCount = #(b.fx or {})
	return HttpService:JSONEncode({
		name = name,
		slug = b.slug,
		stamp = b.stamp or false,
		path = model:GetFullName(),
		rotation = best.name,
		heightStuds = want,
		height = round(h),
		size = { round(size.X), round(size.Y), round(size.Z) },
		heightBefore = round(hi0.Y - lo0.Y),
		parts = #list,
		textured = textured,
		light = light ~= nil,
		fx = fxCount,
		runner = runner,
		previous = previous,
		undo = undo,
		warnings = warnings,
		ok = #warnings == 0 and #list == #b.objects and textured == #list,
	})
end

return function(mode: string, name: string, extra: any?): string
	if mode == "check" then
		return check(name)
	elseif mode == "images" then
		return images(name, extra)
	elseif mode == "install" then
		local began, recording = pcall(function()
			return ChangeHistoryService:TryBeginRecording(`InstallProp {name}`)
		end)
		local rec: string? = if began then recording else nil
		local ok, result = pcall(install, name, extra, rec ~= nil)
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
