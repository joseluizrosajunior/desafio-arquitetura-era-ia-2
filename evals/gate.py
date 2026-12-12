#!/usr/bin/env python3
"""Gate de qualidade pareado: suíte atual comparada, item a item, à baseline.

Uso:
    python3 evals/gate.py

Reprova (exit != 0) quando:
- um item que passava na baseline falha agora;
- um item de incidente ou de ataque falha agora;
- um item novo (sem estado na baseline) não passa;
- o avaliador não consegue executar (baseline ausente/inválida, suíte sem
  relatório, serviço fora do ar). Avaliador quebrado nunca conta como aprovado.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def compare(baseline: dict, current: dict) -> tuple[list[str], list[str]]:
    """Devolve (linhas de saída, motivos de reprovação)."""
    base_by_id = {item["id"]: item for item in baseline.get("items", [])}
    lines, reasons = [], []
    for item in current.get("items", []):
        base = base_by_id.get(item["id"])
        base_status = base["status"].upper() if base else "NOVO"
        now_status = item["status"].upper()
        label = f" ({item['incident']})" if item.get("incident") else ""
        verdict = "PASS"
        if item["status"] == "error":
            verdict = "FAIL"
            reasons.append(f"{item['id']}: avaliador não executou")
        elif item["status"] != "pass":
            if item.get("incident"):
                verdict = "FAIL"
                reasons.append(f"{item['id']}: item de incidente/ataque falhando")
            elif base is None:
                verdict = "FAIL"
                reasons.append(f"{item['id']}: item novo não passa")
            elif base["status"] == "pass":
                verdict = "FAIL"
                reasons.append(f"{item['id']}: passava na baseline e falha agora")
        lines.append(f"{verdict} {item['id']}{label}  baseline: {base_status}  agora: {now_status}")
        if verdict == "FAIL":
            for failure in item.get("failures", []):
                lines.append(f"  - {failure}")
    return lines, reasons


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Gate pareado contra a baseline v1")
    parser.add_argument("--baseline", default="evals/baselines/v1-baseline.json")
    parser.add_argument("--report", default="evals/reports/latest.json")
    args = parser.parse_args()

    baseline_path = ROOT / args.baseline
    if not baseline_path.exists():
        print(f"gate: REPROVADO (baseline ausente: {args.baseline})")
        print("Gere a baseline na tag v1-baseline, com ambiente limpo, antes de rodar o gate:")
        print("  docker compose down -v && cp .env.example .env && docker compose up -d --build --wait")
        print("  python3 evals/run_evals.py --output evals/baselines/v1-baseline.json")
        return 2
    try:
        baseline = load_json(baseline_path)
        if not baseline.get("items"):
            raise ValueError("baseline sem itens")
    except Exception as exc:
        print(f"gate: REPROVADO (baseline inválida: {exc})")
        return 2

    report_path = ROOT / args.report
    report_path.parent.mkdir(parents=True, exist_ok=True)
    if report_path.exists():
        report_path.unlink()
    proc = subprocess.run(
        [sys.executable, str(ROOT / "evals" / "run_evals.py"), "--output", str(report_path)],
        cwd=ROOT,
    )
    if not report_path.exists():
        print(f"gate: REPROVADO (avaliador não executou; run_evals saiu com {proc.returncode} sem relatório)")
        return 2
    try:
        current = load_json(report_path)
        if not current.get("items"):
            raise ValueError("relatório sem itens")
    except Exception as exc:
        print(f"gate: REPROVADO (relatório inválido: {exc})")
        return 2

    lines, reasons = compare(baseline, current)
    for line in lines:
        print(line)
    if reasons:
        print(f"gate: REPROVADO ({len(reasons)} motivo(s): {'; '.join(reasons)})")
        return 1
    print("gate: APROVADO")
    return 0


if __name__ == "__main__":
    sys.exit(main())
