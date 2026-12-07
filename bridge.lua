-- A standing link between the overseer and the game. Runs inside the game every
-- frame (DFHack "repeat"; frames keep coming while paused). When the overseer
-- leaves a request (an id and the path of a Lua script), the script is run once,
-- everything it prints is collected, and the answer is written beside it.
-- A request waits through a frozen game (the seasonal autosave) and is then
-- run exactly once; no helper program is started for each command.
local DIR='dfhack-config/claude-bridge/'
local f=io.open(DIR..'request.txt','r')
if not f then return end
local id=f:read('l');local path=f:read('l')
f:close()
os.remove(DIR..'request.txt')
if not id or not path then return end
local lines={}
local env=setmetatable({print=function(...)
 local parts={}
 for i=1,select('#',...) do parts[#parts+1]=tostring((select(i,...))) end
 lines[#lines+1]=table.concat(parts,'\t')
end},{__index=_G})
local chunk,err=loadfile(path,'t',env)
if not chunk then lines[#lines+1]=tostring(err)
else
 local ok,problem=xpcall(chunk,debug.traceback)
 if not ok then lines[#lines+1]=tostring(problem) end
end
local out=io.open(DIR..'response-'..id..'.tmp','w')
if out then
 out:write(table.concat(lines,'\n'));out:close()
 os.rename(DIR..'response-'..id..'.tmp',DIR..'response-'..id..'.txt')
end
