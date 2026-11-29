#!/usr/bin/env python3
"""Check that the numbers in a LaTeX manuscript trace to the experimental log.

A number passes when it appears in a source file (allowing rounding of a more precise
source value and fraction-to-percent conversion), or when claims_grounding.json declares an
arithmetic derivation from source values that reproduces it. Unsupported decimals,
percentages, and scientific notation are errors; unsupported plain integers are warnings
unless --strict is given.

This is a floor, not a proof: it compares magnitudes and cannot tell whether a matching
number is used in the right sentence.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import sys
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal, DecimalException
from pathlib import Path

NUMBER = re.compile(
    r"(?<![A-Za-z0-9.\\#])(?<![A-Za-z]-)"  # not part of an identifier such as A100 or GPT-4
    r"((?:\d+(?:\.\d+)?|(?<![\w}\])])\.\d+)(?:[eE][-+]?\d+)?)"
    r"(?![0-9])(?!(?:st|nd|rd|th|D)\b)"
)
THOUSANDS = re.compile(r"(?<![\d.])\d{1,3}(?:,\d{3})+(?![\d])")
UNVERIFIED = "UNVERIFIED:"
FREE_CONSTANTS = {Decimal(1), Decimal(100)}

BRACED = r"\{(?:[^{}]|\{[^{}]*\})*\}"
OPTIONAL = r"(?:\[[^\]]*\])*"
# Constructs whose numbers are layout or identifiers, never claims.
NOT_CLAIMS = [
    r"\\begin\{(comment|thebibliography)\}.*?\\end\{\1\}",
    r"\\iffalse\b.*?\\fi\b",
    r"\\(?:no)?cite[a-zA-Z]*\*?" + OPTIONAL + BRACED,
    r"\\(?:ref|eqref|cref|Cref|autoref|pageref|label|url|input|include|bibliography|bibliographystyle)\*?"
    + BRACED,
    r"\\href" + BRACED,
    r"\\includegraphics\*?" + OPTIONAL + BRACED,
    r"\\(?:documentclass|usepackage)" + OPTIONAL + BRACED,
    r"\\begin\{(?:tabularx|tabular\*)\}" + OPTIONAL + BRACED + r"\s*" + BRACED,
    r"\\begin\{(?:tabular|longtable|array)\}" + OPTIONAL + BRACED,
    r"\\begin\{(?:minipage|subfigure|subtable|wrapfigure)\}" + OPTIONAL + r"(?:\s*" + BRACED + r"){1,2}",
    r"\\multicolumn\s*\{\s*\d+\s*\}\s*" + BRACED,
    r"\\multirow\s*" + OPTIONAL + BRACED + r"\s*" + BRACED,
    r"\\(?:cmidrule(?:\([^)]*\))?|cline)\s*" + BRACED,
    r"\\(?:vspace|hspace|resizebox|scalebox)\*?\s*" + BRACED,
    r"\\(?:setlength|addtolength|setcounter|addtocounter|fontsize)\s*" + BRACED + r"\s*" + BRACED,
    r"-?\d*\.?\d+\s*\\(?:linewidth|textwidth|columnwidth|textheight|paperwidth|baselineskip)",
    r"-?(?<![\w.])\d*\.?\d+(?:pt|em|ex|cm|mm|in|bp|pc)\b",
    r"\\\\\[[^\]]*\]",
]


def strip_comments(text: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)((?:\\\\)*)%.*", r"\1", line) for line in text.splitlines())


def blank(match: re.Match) -> str:
    """Remove a match while keeping line numbers stable."""
    return " " + "\n" * match.group(0).count("\n")


def join_thousands(text: str) -> str:
    return THOUSANDS.sub(lambda match: match.group(0).replace(",", ""), text)


def clean_tex(text: str) -> str:
    text = text.replace("{,}", "")
    for pattern in NOT_CLAIMS:
        text = re.sub(pattern, blank, text, flags=re.S)
    text = re.sub(
        r"(\d+(?:\.\d+)?)\s*(?:\\times|\\cdot)\s*10\^\{?\s*([-+]?\d+)\s*\}?", r"\1e\2", text
    )
    text = re.sub(r"(?<![\d.])10\^\{?\s*([-+]?\d+)\s*\}?", r"1e\1", text)
    # Integer super- and subscripts are notation (x^2, W_1), not measurements.
    text = re.sub(r"(?<!\\)[_^](?:\{\s*-?\d{1,2}\s*\}|-?\d(?![\d.]))", " ", text)
    return join_thousands(text)


def claim_text(tex: str) -> str:
    """Blank the preamble except macro definitions, titles, and abstracts."""
    marker = tex.find("\\begin{document}")
    if marker < 0:
        return tex
    preamble, body = tex[:marker], tex[marker:]
    keep = re.compile(r"^\s*\\(?:newcommand|renewcommand|providecommand|def|title)\b")
    lines, inside_abstract = [], False
    for line in preamble.split("\n"):
        inside_abstract = inside_abstract or "\\begin{abstract}" in line or "\\abstract{" in line
        lines.append(line if inside_abstract or keep.match(line) else "")
        if "\\end{abstract}" in line:
            inside_abstract = False
    return "\n".join(lines) + body


def included_files(main: Path) -> tuple[list[Path], list[str]]:
    """The main file and every local .tex file it inputs, in order."""
    root = main.parent.resolve()
    pending, seen, errors = [main.resolve()], [], []
    while pending:
        path = pending.pop(0)
        if path in seen:
            continue
        seen.append(path)
        text = strip_comments(path.read_text(encoding="utf-8", errors="replace"))
        for match in re.finditer(r"\\(?:input|include)(?![A-Za-z])\s*\{?([^{}\s]+)\}?", text):
            target = (root / match.group(1)).resolve()
            if not target.suffix:
                target = target.with_suffix(".tex")
            if root not in target.parents:
                errors.append(f"{path.name}: input '{match.group(1)}' is outside the paper directory")
            elif not target.is_file():
                errors.append(f"{path.name}: input '{match.group(1)}' does not exist")
            elif target.suffix == ".tex":
                pending.append(target)
    return seen, errors


def to_decimal(token: str) -> Decimal:
    return Decimal(token)


def source_values(texts: list[str]) -> tuple[set[Decimal], set[Decimal]]:
    """Return (verified, unverified-only) magnitudes found in the source texts."""
    verified: set[Decimal] = set()
    unverified: set[Decimal] = set()
    for text in texts:
        for line in join_thousands(text.replace("{,}", "")).splitlines():
            before, marker, after = line.partition(UNVERIFIED)
            verified.update(to_decimal(match.group(1)) for match in NUMBER.finditer(before))
            if marker:
                unverified.update(to_decimal(match.group(1)) for match in NUMBER.finditer(after))
    return verified, unverified - verified


def decimals_of(token: str) -> int | None:
    """Decimal places of a plain decimal, or None for integers and scientific notation."""
    if "." not in token or "e" in token.lower():
        return None
    return len(token.split(".")[1])


def rounds_to(value: Decimal, token: str) -> bool:
    places = decimals_of(token)
    target = to_decimal(token)
    if value == target:
        return True
    if places is None:
        return False
    quantum = Decimal(1).scaleb(-places)
    try:
        return any(value.quantize(quantum, rounding=mode) == target
                   for mode in (ROUND_HALF_UP, ROUND_HALF_EVEN))
    except DecimalException:
        return False


def matches(token: str, percent: bool, values: set[Decimal]) -> bool:
    if any(rounds_to(value, token) for value in values):
        return True
    return percent and any(value <= 1 and value != value.to_integral_value() and rounds_to(value * 100, token)
                           for value in values)


def evaluate(expression: str, allowed: set[Decimal]) -> Decimal:
    """Evaluate a derivation whose constants must all be source values or free constants."""
    tree = ast.parse(expression.strip(), mode="eval")

    def walk(node: ast.AST) -> Decimal:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = to_decimal(ast.get_source_segment(expression.strip(), node).replace("_", ""))
            if value not in allowed and value not in FREE_CONSTANTS:
                raise ValueError(f"operand {value} is not in the sources")
            return value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            operand = walk(node.operand)
            return -operand if isinstance(node.op, ast.USub) else operand
        if isinstance(node, ast.BinOp):
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
            if isinstance(node.op, ast.Pow) and abs(right) <= 10:
                return left ** right
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            arguments = [walk(argument) for argument in node.args]
            if node.func.id == "abs" and len(arguments) == 1:
                return abs(arguments[0])
            if node.func.id == "mean" and arguments:
                return sum(arguments, Decimal(0)) / len(arguments)
        raise ValueError("only numbers, + - * / **, abs() and mean() are allowed")

    return walk(tree.body)


def check_claims(path: Path, allowed: set[Decimal], citation_keys: set[str] | None
                 ) -> tuple[list[tuple[str, str]], list[str]]:
    """Return verified (value, derivation) pairs and the problems found."""
    errors: list[str] = []
    derived: list[tuple[str, str]] = []
    try:
        claims = json.loads(path.read_text(encoding="utf-8"))["claims"]
        if not isinstance(claims, list):
            raise TypeError
    except (OSError, ValueError, KeyError, TypeError):
        return derived, [f"{path.name}: expected an object with a 'claims' list"]
    for index, claim in enumerate(claims):
        where = f"{path.name}: claims[{index}]"
        if not isinstance(claim, dict) or not str(claim.get("claim", "")).strip():
            errors.append(f"{where} needs a non-empty 'claim'")
            continue
        for key in claim.get("citation_keys", []):
            if citation_keys is not None and key not in citation_keys:
                errors.append(f"{where} cites unknown key '{key}'")
        for item in claim.get("values", []):
            value, derivation = (item.get("value"), item.get("derivation")) if isinstance(item, dict) else (None, None)
            if not isinstance(value, str) or not isinstance(derivation, str):
                errors.append(f"{where} values need string 'value' and 'derivation'")
                continue
            token = value.strip().lstrip("+-")
            if not NUMBER.fullmatch(token):
                errors.append(f"{where} value '{value}' is not a number")
                continue
            try:
                result = abs(evaluate(derivation, allowed))
            except (DecimalException, ZeroDivisionError):
                errors.append(f"{where} derivation '{derivation}': division by zero or invalid arithmetic")
                continue
            except (ValueError, SyntaxError, RecursionError) as exc:
                errors.append(f"{where} derivation '{derivation}': {exc}")
                continue
            if not rounds_to(result, token):
                errors.append(f"{where} derivation '{derivation}' gives {result:.10g}, not {value}")
                continue
            derived.append((token, derivation))
    return derived, errors


def file_digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def check(paper: Path, sources: list[Path], claims: Path | None = None,
          citation_map: Path | None = None, strict: bool = False) -> dict:
    files, errors = included_files(paper)
    warnings: list[str] = []
    verified, unverified = source_values([path.read_text(encoding="utf-8") for path in sources])

    keys = None
    if citation_map:
        keys = set(json.loads(citation_map.read_text(encoding="utf-8")))
    derived: list[tuple[str, str]] = []
    if claims:
        derived, claim_errors = check_claims(claims, verified, keys)
        errors.extend(claim_errors)

    counts = {"checked": 0, "source": 0, "derived": 0, "unsupported": 0}
    used: set[Decimal] = set()
    for path in files:
        original = strip_comments(path.read_text(encoding="utf-8", errors="replace"))
        visible = clean_tex(claim_text(original))
        for lineno, line in enumerate(visible.split("\n"), 1):
            for match in NUMBER.finditer(line):
                token = match.group(1)
                percent = bool(re.match(r"\s*\$?\s*\\?%", line[match.end():]))
                counts["checked"] += 1
                if matches(token, percent, verified):
                    counts["source"] += 1
                    continue
                value = to_decimal(token)
                if any(to_decimal(other) == value for other, _ in derived):
                    counts["derived"] += 1
                    used.add(value)
                    continue
                counts["unsupported"] += 1
                context = " ".join(line[max(0, match.start() - 50):match.end() + 30].split())
                message = f"{path.name}:{lineno}: '{token}' in \"{context}\""
                if matches(token, percent, unverified):
                    errors.append(f"{message} comes only from an UNVERIFIED source value")
                elif strict or percent or "." in token or "e" in token.lower():
                    errors.append(f"{message} is not in the sources and has no derivation")
                else:
                    warnings.append(f"{message} is not in the sources")
    for token, derivation in derived:
        if to_decimal(token) not in used:
            warnings.append(f"derivation '{derivation}' for {token} was not needed by any number")

    root = paper.resolve().parent
    return {
        "ok": not errors,
        "paper": paper.name,
        "paper_sha256": file_digest(paper),
        "included_sha256": {str(path.relative_to(root)): file_digest(path) for path in files[1:]},
        "source_sha256": {path.name: file_digest(path) for path in sources},
        "counts": counts,
        "derived": [{"value": token, "derivation": derivation} for token, derivation in derived],
        "errors": errors,
        "warnings": warnings,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paper", help="main LaTeX file")
    parser.add_argument("--source", action="append", required=True,
                        help="evidence file; repeat for several (the experimental log first)")
    parser.add_argument("--claims", help="claims_grounding.json")
    parser.add_argument("--citation-map", help="citation_map.json, to check claim citation keys")
    parser.add_argument("--strict", action="store_true", help="unsupported integers are errors")
    parser.add_argument("--report", help="write the JSON report here")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    paper = Path(args.paper)
    sources = [Path(item) for item in args.source]
    claims = Path(args.claims) if args.claims else None
    citation_map = Path(args.citation_map) if args.citation_map else None
    missing = [str(path) for path in (paper, *sources, claims, citation_map) if path and not path.is_file()]
    if missing:
        print(f"error: missing file(s): {', '.join(missing)}", file=sys.stderr)
        return 2
    try:
        report = check(paper, sources, claims, citation_map, args.strict)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.report:
        target = Path(args.report)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for item in report["errors"]:
            print(f"ERROR   {item}")
        for item in report["warnings"]:
            print(f"WARNING {item}")
        counts = report["counts"]
        print(f"{counts['checked']} numbers: {counts['source']} from sources, "
              f"{counts['derived']} derived, {counts['unsupported']} unsupported")
        print("OK" if report["ok"] else "FAILED")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
