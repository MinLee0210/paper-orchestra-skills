from __future__ import annotations

import pytest

from conftest import ROOT, load_script, run_script

SKILL = "skills/research-concept-figure"
check = load_script(f"{SKILL}/scripts/check_figure.py")
fetch = load_script(f"{SKILL}/scripts/fetch_reference_figures.py")


def span(text, x, y, size=7.5):
    return {"text": text, "size": size, "bbox": [x, y, x + 0.5 * size * len(text), y + size]}


def page(*spans, width=7.16 * 72, **extra):
    return {"width": width, "height": 170.0, "spans": list(spans), **extra}


# ---------------------------------------------------------------- checker ---
def test_clean_figure_passes():
    errors, warnings = check.analyze(page(span("encoder", 10, 10), span("head", 120, 10)), 7.16)
    assert errors == [] and warnings == []


def test_shrinking_a_wide_figure_makes_text_unreadable():
    errors, warnings = check.analyze(page(span("encoder", 10, 10)), width_in=3.0)
    assert any("prints at" in e for e in errors)
    assert any("draw the canvas" in w for w in warnings)


def test_subscript_gets_the_lower_limit_but_not_none():
    base = span("f", 10, 10, 7.5)
    ok = span("t", 13.8, 14, 5.2)
    assert check.analyze(page(base, ok))[0] == []
    tiny = span("t", 13.8, 14, 3.0)
    assert any(e.startswith("script") for e in check.analyze(page(base, tiny))[0])


def test_overlap_offpage_and_type3_are_errors():
    errors, _ = check.analyze(
        page(span("decoder", 10, 10), span("threshold", 18, 11), span("outside", 505, 10),
             fonts=[{"name": "F1", "type": "Type3"}])
    )
    assert any("overlap" in e for e in errors)
    assert any("off the page" in e for e in errors)
    assert any("Type 3" in e for e in errors)


def test_line_through_label_warns_but_a_surrounding_box_does_not():
    label = span("threshold", 20, 20)
    through = [((0, 23.75), (200, 23.75))]
    assert any("crosses" in w for w in check.analyze(page(label, strokes=through))[1])
    box = [((15, 15), (80, 15)), ((80, 15), (80, 33)), ((80, 33), (15, 33)), ((15, 33), (15, 15))]
    assert check.analyze(page(label, strokes=box))[1] == []


def test_word_budget_and_soft_images_warn():
    wordy = span("one two three four five six", 10, 10)
    image = {"bbox": [0, 40, 72, 80], "width": 60, "height": 30}
    _, warnings = check.analyze(page(wordy, images=[image]), max_words=3)
    assert any("words" in w for w in warnings)
    assert any("dpi" in w for w in warnings)


def test_figure_without_text_cannot_pass():
    assert check.analyze(page())[0]


def test_placeholder_preview_is_one_clear_error():
    errors, _ = check.analyze(page(span("encoder", 10, 10), span("PLACEHOLDER DATA", 12, 11, 34)))
    assert len(errors) == 1 and "placeholder" in errors[0]


# ---------------------------------------------------------------- fetcher ---
def test_catalog_entries_are_complete():
    catalog = fetch.load_catalog()
    assert len({e["id"] for e in catalog}) == len(catalog) >= 6
    for entry in catalog:
        assert fetch.ARXIV_ID.fullmatch(entry["id"])
        assert {"name", "figure", "page", "shapes", "look_for"} <= set(entry)


def test_selection_by_shape_and_id():
    catalog = fetch.load_catalog()
    chosen = fetch.select(catalog, ["2401.00001"], ["audio"])
    ids = [e["id"] for e in chosen]
    assert ids[0] == "2401.00001" and "2006.11477" in ids


@pytest.mark.parametrize("bad", ["../../etc", "2005.12872/../x", "http://evil", "12345"])
def test_only_arxiv_ids_are_accepted(bad):
    with pytest.raises(ValueError):
        fetch.select(fetch.load_catalog(), [bad], [])


def test_caption_pages_ignore_in_text_mentions():
    pages = ["as Figure 1 shows", "text\nFigure 1: overview", "Fig. 2. details"]
    assert fetch.caption_pages(pages) == [2, 3]


# --------------------------------------------------------------- template ---
def test_template_needs_data_or_an_explicit_placeholder(tmp_path):
    pytest.importorskip("matplotlib")
    pytest.importorskip("numpy")
    result = run_script(f"{SKILL}/assets/pipeline_figure_template.py", "--out", str(tmp_path / "f"))
    assert result.returncode != 0


def test_placeholder_render_is_watermarked_and_full_width(tmp_path):
    pytest.importorskip("matplotlib")
    pytest.importorskip("numpy")
    result = run_script(
        f"{SKILL}/assets/pipeline_figure_template.py", "--placeholder", "--out", str(tmp_path / "f"))
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "f.png").stat().st_size > 0
    fitz = pytest.importorskip("fitz")
    with fitz.open(tmp_path / "f.pdf") as doc:
        assert round(doc[0].rect.width / 72, 2) == 7.16
        assert "PLACEHOLDER" in doc[0].get_text()


def test_skill_is_referenced_by_the_plotting_stage():
    plotting = (ROOT / "skills/research-plotting/SKILL.md").read_text(encoding="utf-8")
    assert "research-concept-figure" in plotting
