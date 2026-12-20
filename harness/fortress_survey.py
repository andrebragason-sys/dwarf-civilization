"""Read-only local survey. Never reveals hidden tiles or authorizes excavation."""
import json
from fortress_ai import ROOT
from fortress_autonomy import lua_string

SOURCE = (ROOT / 'lua' / 'terrain_survey.lua').read_text(encoding='utf-8')


def survey(steward, snapshot):
    payload = lua_string(json.dumps({'save': snapshot['save'], 'site': snapshot['site']}))
    return json.loads(steward._run('lua', 'local bound=require("json").decode(' + payload + ');\n' + SOURCE))
