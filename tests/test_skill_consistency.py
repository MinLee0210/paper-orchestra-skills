"""Guards against cross-skill contradictions that were found and fixed once."""
from __future__ import annotations

from conftest import ROOT


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_reviewer_caps_defined_in_one_place():
    refinement = read("skills/research-content-refinement/references/reviewer-rubric.md")
    evaluation = read("skills/research-evaluation/references/agentreview.md")
    assert "cap Presentation at 2" in refinement and "caps Soundness at 2" in refinement
    for phrase in ("Presentation at 2", "Soundness at 2"):
        assert phrase not in evaluation
    assert "reviewer-rubric.md" in evaluation
    # The 1-10 anchors live only in the refinement rubric; the evaluation file links to them.
    assert "| 8 |" not in evaluation and "Top 10%" not in evaluation


def test_tie_handling_is_consistent():
    text = read("skills/research-content-refinement/SKILL.md")
    assert "gains >= drops → accept and continue" not in text
    assert "gains >= drops → accept the revision, then stop" in text
    assert "a tie counts as a stall" in text


def test_tabularx_exception_is_declared_where_packages_are_restricted():
    assert "tabularx" in read("skills/research-section-writing/SKILL.md")
    assert "tabularx" in read("skills/research-template/SKILL.md")
    assert "tabularx" in read("skills/research-content-refinement/SKILL.md")


def test_autoresearch_does_not_override_integrity_gates():
    text = read("skills/research-autoresearch/SKILL.md")
    assert "Autonomy boundary" in text
    assert "**Never stop.**" not in text
    assert "adapt and keep going — produce the best draft" not in text


def test_user_bib_is_reverified_not_merged():
    assert "never copied into the paper" in read("skills/research-orchestra/SKILL.md")
    assert (ROOT / "skills/research-literature-review/scripts/bib_to_candidates.py").exists()
    assert "bib_to_candidates.py" in read("skills/research-literature-review/SKILL.md")


def test_trigger_descriptions_do_not_claim_everything():
    assert "for all systems conference paper writing" not in read("skills/research-systems-paper-writing/SKILL.md")
    assert "produces research presentations and papers" not in read("skills/research-autoresearch/SKILL.md")


def test_evidence_gate_is_wired_into_the_pipeline():
    orchestra = read("skills/research-orchestra/SKILL.md")
    assert "research-evidence-audit" in orchestra and "check_numbers.py" in orchestra
    assert "claims_grounding.json" in read("skills/research-section-writing/SKILL.md")
    refinement = read("skills/research-content-refinement/SKILL.md")
    assert "adds an unsupported number is rejected" in refinement


def test_revisions_never_edit_the_log_to_pass_the_audit():
    assert "Never add a number to the experimental log" in read("skills/research-evidence-audit/SKILL.md")
    assert "Do not edit the experimental log" in read("skills/research-content-refinement/SKILL.md")


def test_autonomous_project_routes_to_the_budgeted_loop():
    text = read("skills/research-autoresearch/SKILL.md")
    for name in ("research-task-setup", "research-experiment-loop", "research-ablation-study"):
        assert name in text
