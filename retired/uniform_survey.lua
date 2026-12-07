-- Read-only uniform schema survey for the currently loaded, paused fortress.
-- Detached objects are inspected then deleted; none are attached to game state.
local json = require 'json'
assert(dfhack.isMapLoaded() and dfhack.world.isFortressMode(), 'fortress map required')
assert(df.global.pause_state, 'game must be paused')

local entity = df.global.plotinfo.main.fortress_entity
assert(entity and entity.uniforms, 'fortress entity uniforms unavailable')
local slots = {'body', 'head', 'pants', 'gloves', 'shoes', 'shield', 'weapon'}
local out = {template_count=#entity.uniforms, templates={}, detached={}}

local function enum_name(enum, value)
    local ok, name = pcall(function() return enum[value] end)
    if ok and type(name) == 'string' then return name end
    return nil
end

local function plain_spec(s)
    local r = {}
    local raw = copyall(s)
    for k, v in pairs(raw) do
        local kind = type(v)
        if kind == 'string' or kind == 'number' or kind == 'boolean' then r[k] = v end
    end
    for _, k in ipairs({'item_type', 'item_subtype', 'material_class', 'mattype', 'matindex'}) do
        local ok, v = pcall(function() return s[k] end)
        if ok then r[k] = v end
    end
    local ok, v = pcall(function() return s.indiv_choice end)
    if ok and v then
        r.indiv_choice = {}
        for _, k in ipairs({'melee', 'ranged', 'any'}) do
            local good, flag = pcall(function() return v[k] end)
            if good then r.indiv_choice[k] = flag end
        end
    end
    local ok2, assigned = pcall(function() return s.assigned end)
    if ok2 and assigned then r.assigned_count = #assigned end
    return r
end

for ti, u in ipairs(entity.uniforms) do
    local t = {id=u.id, name=u.name, uniform_item_info_count=#u.uniform_item_info,
               category_counts={}, specs={}}
    for _, slot in ipairs(slots) do
        local ci = df.uniform_category[slot]
        local key = slot
        local specs = u.uniform_item_info[ci]
        t.category_counts[key] = #specs
        t.specs[key] = {}
        for _, s in ipairs(specs) do t.specs[key][#t.specs[key]+1] = plain_spec(s) end
    end
    out.templates[ti] = t
end

local detached_spec = df.squad_uniform_spec:new()
out.detached.uniform_spec = plain_spec(detached_spec)
detached_spec:delete()

local detached_position = df.squad_position:new()
local p = {equipment={category_counts={}}}
for _, key in ipairs({'name', 'nickname', 'id', 'flags', 'type'}) do
    local ok, value = pcall(function() return detached_position[key] end)
    if ok then p[key] = value end
end
local eq = detached_position.equipment
local raw_flags = copyall(eq.flags)
p.equipment.nickname = eq.nickname
p.equipment.flags = {}
for key, value in pairs(raw_flags) do
    local kind = type(value)
    if kind == 'string' or kind == 'number' or kind == 'boolean' then
        p.equipment.flags[key] = value
    end
end
for _, slot in ipairs(slots) do
    local ok, vec = pcall(function() return eq.uniform[slot] end)
    if ok and vec then p.equipment.category_counts[slot] = #vec end
end
for _, key in ipairs({'quiver', 'backpack', 'flask'}) do
    local ok, v = pcall(function() return eq[key] end)
    if ok then p.equipment[key] = v end
end
out.detached.position = p
local raw_position = copyall(detached_position)
p.scalar_fields = {}
for key, value in pairs(raw_position) do
    local kind = type(value)
    if kind == 'string' or kind == 'number' or kind == 'boolean' then
        p.scalar_fields[key] = value
    end
end
print('DETACHED_POSITION_FIELDS_BEGIN')
printall_recurse(detached_position)
print('DETACHED_POSITION_FIELDS_END')
if out.templates[0] and out.templates[0].specs.body[1] then
    local template_spec = entity.uniforms[0].uniform_item_info[df.uniform_category.body][0]
    out.templates[0].spec_fields = {}
    local raw_spec = copyall(template_spec)
    for key, value in pairs(raw_spec) do
        local kind = type(value)
        if kind == 'string' or kind == 'number' or kind == 'boolean' then
            out.templates[0].spec_fields[key] = value
        end
    end
end
detached_position:delete()

local ok, values = pcall(function() return df.uniform_category end)
if ok and values then
    out.category_enum = {}
    for _, slot in ipairs(slots) do
        local good, value = pcall(function() return values[slot] end)
        if good then out.category_enum[slot] = value end
    end
end
print('UNIFORM_SURVEY:' .. json.encode(out))
