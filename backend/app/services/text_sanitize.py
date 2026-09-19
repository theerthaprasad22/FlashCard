"""
Replaces Unicode symbols with ASCII equivalents, then strips anything still
outside Latin-1 that a basic PDF font can't encode. Shared by the PDF
extraction and PDF generation services (mirrors sanitizeText/sanitize in
the original Java services, which used nearly-identical mappings).
"""
import re

_REPLACEMENTS = {
    # Math operators
    "\u2260": "!=", "\u2264": "<=", "\u2265": ">=", "\u2248": "~=",
    "\u2261": "===", "\u221d": "proportional to", "\u221e": "infinity",
    # Set notation
    "\u2208": "in", "\u2209": "not in", "\u2282": "subset of",
    "\u2286": "subset of or equal to", "\u2283": "superset of",
    "\u222a": "union", "\u2229": "intersection", "\u2205": "empty set",
    # Calculus / logic
    "\u2211": "sum", "\u220f": "product", "\u222b": "integral",
    "\u2202": "d", "\u221a": "sqrt", "\u2200": "for all",
    "\u2203": "there exists", "\u2204": "there does not exist", "\u2207": "nabla",
    # Arrows
    "\u2192": "->", "\u2190": "<-", "\u2194": "<->",
    "\u21d2": "=>", "\u21d0": "<=", "\u21d4": "<=>",
    # Greek letters
    "\u03b1": "alpha", "\u03b2": "beta", "\u03b3": "gamma", "\u0393": "Gamma",
    "\u03b4": "delta", "\u0394": "Delta", "\u03b5": "epsilon", "\u03b6": "zeta",
    "\u03b7": "eta", "\u03b8": "theta", "\u0398": "Theta", "\u03bb": "lambda",
    "\u039b": "Lambda", "\u03bc": "mu", "\u03bd": "nu", "\u03be": "xi",
    "\u03c0": "pi", "\u03a0": "Pi", "\u03c1": "rho", "\u03c3": "sigma",
    "\u03a3": "Sigma", "\u03c4": "tau", "\u03c6": "phi", "\u03a6": "Phi",
    "\u03c7": "chi", "\u03c8": "psi", "\u03a8": "Psi", "\u03c9": "omega", "\u03a9": "Omega",
    # Typographic punctuation
    "\u201c": '"', "\u201d": '"', "\u2018": "'", "\u2019": "'",
    "\u2014": " - ", "\u2013": "-", "\u2022": "*", "\u00b7": "*",
}

_STRIP_RE = re.compile(r"[^\x09\x0A\x0D\x20-\xFF]")


def sanitize(text: str | None) -> str:
    if text is None:
        return ""
    for src, dst in _REPLACEMENTS.items():
        text = text.replace(src, dst)
    return _STRIP_RE.sub("?", text)
