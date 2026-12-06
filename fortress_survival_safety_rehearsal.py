"""Run synthetic food/drink safety branches in native Lua with shadowed APIs."""
import json

from fortress_ai import ROOT, Steward
from fortress_management import maintenance_code


def rehearse():
    root = ROOT
    config = json.loads((root / "config.json").read_text(encoding="utf-8-sig"))
    steward = Steward(config)
    fixture = (root / "survival_safety_fixture.lua").read_text(encoding="utf-8")
    safety_source = (root / "survival_safety.lua").read_text(encoding="utf-8")
    recovery_source = (root / "survival_recovery.lua").read_text(encoding="utf-8")
    monitor_baseline = maintenance_code(
        "synthetic", 1, unpause=False, popups=False, strict_safety=True,
        baseline_ids=[11, 99], bounded_recovery=False,
    )
    monitor_recovery = maintenance_code(
        "synthetic", 1, unpause=False, popups=False, strict_safety=True,
        baseline_ids=[11], bounded_recovery=True,
    )
    monitor_failed = maintenance_code(
        "synthetic", 1, unpause=False, popups=False, strict_safety=True,
        baseline_ids=[11], bounded_recovery=True,
    )
    monitor_override = maintenance_code(
        "synthetic", 1, unpause=True, popups=False, strict_safety=True,
        baseline_ids=[11], bounded_recovery=True, override=True,
    )
    script = (fixture.replace("-- SAFETY_SOURCE_INSERT", safety_source)
              .replace("-- RECOVERY_SOURCE_INSERT", recovery_source)
              .replace("-- MONITOR_BASELINE_SOURCE", monitor_baseline)
              .replace("-- MONITOR_RECOVERY_SOURCE", monitor_recovery)
              .replace("-- MONITOR_FAILED_SOURCE", monitor_failed)
              .replace("-- MONITOR_OVERRIDE_SOURCE", monitor_override)
              .replace("-- MONITOR_CONTINUOUS_SOURCE", maintenance_code(
                  "synthetic", 1, unpause=True, popups=False, strict_safety=True,
                  baseline_ids=[11], bounded_recovery=True, continuous=True)))
    output = steward._run("lua", script)
    marker = "SURVIVAL_SAFETY_FIXTURE_RESULT:"
    if marker not in output:
        raise RuntimeError("Synthetic survival safety checks failed: " + output)
    report = json.JSONDecoder().raw_decode(output.split(marker, 1)[1].lstrip())[0]
    cases = report.get("cases", [])
    report["passed"] = (
        len(cases) == 17 and all(c.get("passed") is True for c in cases)
        and report.get("monitor", {}).get("passed") is True
        and report.get("monitor", {}).get("paused") is True
        and report.get("monitor", {}).get("changes") == []
        and report.get("recovery_monitor", {}).get("eligible") is True
        and report.get("recovery_monitor", {}).get("maximum_ticks") == 2400
        and report.get("recovery_expired", {}).get("emergency_hold") is True
    )
    report["boundary"] = (
        "Native Lua ran only synthetic local df/dfhack objects; action APIs throw, "
        "and the monitor was configured not to unpause. Counts, safe flags, need IDs, "
        "and monitor baseline IDs were asserted. No actual game state was changed."
    )
    (root / "survival-safety-fixtures.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    return report


if __name__ == "__main__":
    result = rehearse()
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["passed"] else 1)
