from __future__ import annotations

import json

import pytest

from conftest import ROOT, load_script, run_script

CHECK = "skills/research-evidence-audit/scripts/check_numbers.py"
checker = load_script(CHECK)
EXAMPLE = ROOT / "examples/paper-project"

LOG = """\
- 20,000 train examples; learning rate 3e-4; hardware A100
- exact match 69.83 for ours, 58.4 for the baseline, accuracy 0.712
- UNVERIFIED: 88.8
"""


def run_check(tmp_path, body, claims=None, preamble="", **kwargs):
    (tmp_path / "log.md").write_text(LOG)
    paper = tmp_path / "paper.tex"
    paper.write_text(f"{preamble}\n\\begin{{document}}\n{body}\n\\end{{document}}\n")
    claims_path = None
    if claims is not None:
        claims_path = tmp_path / "claims.json"
        claims_path.write_text(json.dumps({"claims": claims}))
    return checker.check(paper, [tmp_path / "log.md"], claims_path, **kwargs)


def derivation(value, expression):
    return [{"claim": "a computed value", "values": [{"value": value, "derivation": expression}]}]


def demo_args(*extra):
    return [
        str(EXAMPLE / "final_paper.tex"),
        "--source", str(EXAMPLE / "raw_materials/experimental_log.md"),
        "--source", str(EXAMPLE / "raw_materials/idea.md"),
        "--citation-map", str(EXAMPLE / "literature_agent_output/citation_map.json"),
        "--json", *extra,
    ]


def test_demo_paper_needs_exactly_its_computed_values():
    completed = run_script(CHECK, *demo_args())
    assert completed.returncode == 1
    errors = json.loads(completed.stdout)["errors"]
    flagged = sorted(error.split("'")[1] for error in errors)
    assert flagged == sorted(["0.5", "11.4", "13.2", "8.9", "10.6", "1.5", "4.1", "0.1"])


def test_demo_paper_passes_with_its_derivations():
    completed = run_script(CHECK, *demo_args("--claims", str(EXAMPLE / "claims_grounding.json")))
    report = json.loads(completed.stdout)
    assert completed.returncode == 0, report["errors"]
    assert report["counts"]["derived"] == 8


def test_source_values_allow_rounding_percent_and_notation(tmp_path):
    report = run_check(
        tmp_path,
        "We use 20{,}000 examples, rate $3\\times10^{-4}$. Scores 69.8 and 71.2\\% hold.",
    )
    assert report["ok"], report["errors"]
    assert report["counts"]["unsupported"] == 0


@pytest.mark.parametrize("body", [
    "The score is 70.1.",
    "A gain of 12\\% was seen.",
    "The score is 69.84.",
    "Error fell to $5\\times10^{-4}$.",
])
def test_unsupported_values_are_errors(tmp_path, body):
    assert not run_check(tmp_path, body)["ok"]


def test_layout_numbers_and_identifiers_are_ignored(tmp_path):
    body = "\n".join([
        "GPT-4 and ResNet50 on an A100, 2nd run, $x^2$ and $W_1$. % 123.4 in a comment",
        "\\includegraphics[width=0.48\\linewidth]{figures/fig_9.9.pdf}",
        "\\vspace{-2.5mm}\\cite{Smith2019Deep}\\ref{tab:1.5}",
        "\\begin{tabular}{l p{3.5cm} c}\\multicolumn{2}{c}{A} \\\\[2.5pt]",
        "\\cmidrule(lr){2-3}\\end{tabular}",
    ])
    report = run_check(tmp_path, body, preamble="\\documentclass[10pt]{article}")
    assert report["counts"]["checked"] == 0, report


def test_macros_and_included_files_are_checked(tmp_path):
    (tmp_path / "extra.tex").write_text("Included value 55.5.\n")
    report = run_check(tmp_path, "\\input{extra}", preamble="\\newcommand{\\acc}{44.4}")
    joined = "\n".join(report["errors"])
    assert "'44.4'" in joined and "'55.5'" in joined
    assert list(report["included_sha256"]) == ["extra.tex"]


def test_missing_input_is_an_error(tmp_path):
    assert not run_check(tmp_path, "\\input{tables/missing}")["ok"]


def test_plain_integers_warn_unless_strict(tmp_path):
    relaxed = run_check(tmp_path, "We ran 13 seeds.")
    assert relaxed["ok"] and relaxed["warnings"]
    assert not run_check(tmp_path, "We ran 13 seeds.", strict=True)["ok"]


def test_unverified_values_are_errors(tmp_path):
    report = run_check(tmp_path, "The score is 88.8.")
    assert any("UNVERIFIED" in error for error in report["errors"])


def test_valid_derivation_supports_a_value(tmp_path):
    report = run_check(tmp_path, "A relative gain of 19.6\\%.",
                       derivation("19.6", "(69.83 - 58.4) / 58.4 * 100"))
    assert report["ok"], report["errors"]


@pytest.mark.parametrize("value, expression", [
    ("12.0", "69.83 - 58.4"),
    ("1.0", "59.4 - 58.4"),
    ("11.4", "11.4"),
    ("1", "__import__('os').system('true')"),
    ("1", "100 / (100 - 100)"),
    ("1", "100 +"),
])
def test_bad_derivations_are_rejected(tmp_path, value, expression):
    report = run_check(tmp_path, f"Value {value}.", derivation(value, expression))
    assert any("derivation" in error for error in report["errors"])


def test_claim_citation_keys_must_exist(tmp_path):
    (tmp_path / "map.json").write_text(json.dumps({"Known2020": {}}))
    report = run_check(tmp_path, "Text.", [{"claim": "x", "citation_keys": ["Nope2024"]}],
                       citation_map=tmp_path / "map.json")
    assert any("Nope2024" in error for error in report["errors"])


def test_missing_source_is_a_usage_error(tmp_path):
    completed = run_script(CHECK, str(EXAMPLE / "final_paper.tex"), "--source", str(tmp_path / "none.md"))
    assert completed.returncode == 2
