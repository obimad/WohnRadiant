"""Prüft beschreibende Fremdfelder mit dem zentralen BSI-Schutzwerkzeug.

Rohdaten bleiben erhalten. Die Anwendung behandelt Namen ausschließlich als Text.
"""

import sys
import json
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.source_guard import load_guard


def main():
    sanitizer = load_guard()
    interventions, findings = [], []
    framed = []

    def clean(value, path):
        if isinstance(value, str):
            text, changes = sanitizer.bereinigen(value)
            if changes:
                interventions.append({"field": path, "changes": changes})
            markers = sanitizer.trigger_markieren(text)
            if markers:
                findings.append({"field": path, "findings": markers})
            return text
        if isinstance(value, list):
            return [clean(item, f"{path}[{i}]") for i, item in enumerate(value)]
        if isinstance(value, dict):
            return {key: clean(item, f"{path}.{key}") for key, item in value.items()}
        return value

    for relative in ("data/processed/facilities.json", "web/data/places.json"):
        path = ROOT / relative
        values = clean(json.loads(path.read_text(encoding="utf-8")), relative)
        path.write_text(json.dumps(values, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        for i, row in enumerate(values):
            payload = json.dumps(row, ensure_ascii=False)
            framed.append(sanitizer.rahmen({f"{relative}:{i}": payload}, secrets.token_hex(8)))
    (ROOT / ".research/osm-felder.gerahmt.txt").write_text("\n".join(framed), encoding="utf-8")
    audit = {"sanitizer": Path(sanitizer.__file__).name, "changed_fields": len(interventions), "findings_count": len(findings), "interventions": interventions, "findings": findings}
    (ROOT / "data/processed/input_check.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"checked_records": len(framed), "changed_fields": len(interventions), "findings": len(findings)}), flush=True)
    if findings:
        raise RuntimeError("Eingabebefunde vorhanden; vor Browserprüfung den gerahmten Befund einordnen.")


if __name__ == "__main__":
    main()
