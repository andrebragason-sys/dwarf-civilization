"""Read-only farm-site and seed-raw survey for the current fortress."""
import json

from fortress_ai import ROOT
from fortress_autonomy import lua_string

SOURCE = (ROOT / 'farm_survey.lua').read_text(encoding='utf-8')


def code(snapshot):
    if not isinstance(snapshot, dict):
        raise ValueError('Invalid fortress snapshot')
    save, site = snapshot.get('save'), snapshot.get('site')
    if not isinstance(save, str) or not save or type(site) is not int or site < 0:
        raise ValueError('Invalid fortress identity')
    bound = lua_string(json.dumps({'save': save, 'site': site}))
    return 'local bound=require("json").decode(' + bound + ');\n' + SOURCE


def survey(steward, snapshot):
    output = steward._run('lua', code(snapshot))
    marker = 'FARM_SURVEY_RESULT:'
    if marker not in output:
        raise RuntimeError('Farm survey returned no result; no game state was changed')
    try:
        result, _ = json.JSONDecoder().raw_decode(output.split(marker, 1)[1].lstrip())
    except (json.JSONDecodeError, TypeError) as exc:
        raise RuntimeError('Farm survey returned malformed data; no game state was changed') from exc
    if not isinstance(result, dict) or not isinstance(result.get('farm_candidates'), list):
        raise RuntimeError('Farm survey returned an invalid result shape')
    return result
