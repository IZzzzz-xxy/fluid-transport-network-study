# -*- coding: utf-8 -*-
"""轻量 LaTeX → HTML 渲染器：覆盖学习资料中出现的公式命令（分数、根号、上下标、希腊字母、cases/bmatrix 等）。"""
import html
import re

SYMBOLS = {
    "Delta": "Δ", "delta": "δ", "rho": "ρ", "gamma": "γ", "Gamma": "Γ", "Sigma": "Σ",
    "sigma": "σ", "pi": "π", "Pi": "Π", "alpha": "α", "beta": "β", "zeta": "ζ", "eta": "η",
    "lambda": "λ", "Lambda": "Λ", "mu": "μ", "nu": "ν", "xi": "ξ", "theta": "θ", "Theta": "Θ",
    "tau": "τ", "phi": "φ", "varphi": "φ", "omega": "ω", "Omega": "Ω", "varepsilon": "ε",
    "epsilon": "ε", "kappa": "κ", "chi": "χ", "psi": "ψ", "Psi": "Ψ", "partial": "∂",
    "nabla": "∇", "infty": "∞", "cdot": "·", "times": "×", "div": "÷", "pm": "±", "mp": "∓",
    "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥", "ne": "≠", "neq": "≠", "approx": "≈",
    "sim": "∼", "simeq": "≃", "equiv": "≡", "propto": "∝", "to": "→", "rightarrow": "→",
    "leftarrow": "←", "Rightarrow": "⇒", "Longrightarrow": "⟹", "longrightarrow": "⟶",
    "leftrightarrow": "↔", "sum": "Σ", "prod": "Π", "int": "∫", "oint": "∮", "cdots": "⋯",
    "ldots": "…", "dots": "…", "vdots": "⋮", "ddots": "⋱", "circ": "∘", "degree": "°",
    "prime": "′", "angle": "∠", "perp": "⊥", "parallel": "∥", "forall": "∀", "exists": "∃",
    "in": "∈", "notin": "∉", "subset": "⊂", "cup": "∪", "cap": "∩", "emptyset": "∅",
    "lvert": "|", "rvert": "|", "vert": "|", "mid": "|", "langle": "⟨", "rangle": "⟩",
    "quad": "\u2003", "qquad": "\u2003\u2003",
}
OPS = {"max", "min", "ln", "lg", "log", "exp", "sin", "cos", "tan", "lim", "sup", "inf", "arg"}
SPACE_CMDS = {",": "\u2009", ";": "\u2002", ":": "\u2002", "!": "", " ": " "}
DROP = {"limits", "nolimits", "displaystyle", "textstyle", "scriptstyle", "mathstrut"}
LEFT_RIGHT = {"left", "right", "big", "Big", "bigg", "Bigg", "bigl", "bigr", "Bigl", "Bigr", "biggl", "biggr"}
UNKNOWN = set()


def _expand(text):
    if text is None:
        return ""
    t = text.replace("\u2003", "&emsp;").replace("\u2002", "&ensp;").replace("\u2009", "&thinsp;")
    return t


class Tex:
    def __init__(self, s, escape=True, display=False):
        self.s = s
        self.i = 0
        self.escape = escape
        self.display = display

    # ---- 基础工具 ----
    def lit(self, t):
        return html.escape(t) if self.escape else t

    def parse(self):
        return self.seq()

    def seq(self):
        out = []
        while self.i < len(self.s):
            c = self.s[self.i]
            if c == "{":
                raw = self.read_group()
                out.append(Tex(raw, self.escape, self.display).parse())
            elif c == "}":
                self.i += 1
            elif c == "\\":
                out.append(self.command())
            elif c in "^_":
                self.i += 1
                atom = self.atom()
                tag = "sup" if c == "^" else "sub"
                out.append(f"<{tag}>{atom}</{tag}>")
            elif c == "~":
                self.i += 1
                out.append("&nbsp;")
            elif c == "&":
                self.i += 1
                out.append("&emsp;")
            elif c == "$":
                self.i += 1
            else:
                j = self.i
                while j < len(self.s) and self.s[j] not in "\\{}^_&~$":
                    j += 1
                out.append(_expand(self.lit(self.s[self.i:j])))
                self.i = j
        return "".join(out)

    def read_group(self):
        """当前字符为 '{'，返回其内部原文（不含外层花括号），并把指针移到 '}' 之后。"""
        depth = 0
        start = self.i + 1
        while self.i < len(self.s):
            if self.s[self.i] == "{":
                depth += 1
            elif self.s[self.i] == "}":
                depth -= 1
                if depth == 0:
                    raw = self.s[start:self.i]
                    self.i += 1
                    return raw
            self.i += 1
        return self.s[start:]

    def skip_ws(self):
        while self.i < len(self.s) and self.s[self.i] == " ":
            self.i += 1

    def atom(self):
        self.skip_ws()
        if self.i >= len(self.s):
            return ""
        c = self.s[self.i]
        if c == "{":
            raw = self.read_group()
            return Tex(raw, self.escape, self.display).parse()
        if c == "\\":
            return self.command()
        self.i += 1
        return self.lit(c)

    def arg(self):
        return self.atom()

    # ---- 命令 ----
    def command(self):
        self.i += 1  # '\'
        if self.i >= len(self.s):
            return ""
        c = self.s[self.i]
        if c == "\\":  # 行分隔
            self.i += 1
            return " "
        if c in SPACE_CMDS:
            self.i += 1
            return _expand(SPACE_CMDS[c])
        if c in "{}$%&#_":
            self.i += 1
            return self.lit(c)
        if not c.isalpha():
            self.i += 1
            return self.lit(c)
        j = self.i
        while j < len(self.s) and self.s[j].isalpha():
            j += 1
        name = self.s[self.i:j]
        self.i = j

        if name in ("frac", "dfrac", "tfrac"):
            a = self.arg()
            b = self.arg()
            return f'<span class="frac"><span class="num">{a}</span><span class="den">{b}</span></span>'
        if name == "sqrt":
            self.skip_ws()
            if self.i < len(self.s) and self.s[self.i] == "[":
                k = self.s.find("]", self.i)
                self.i = (k + 1) if k > 0 else len(self.s)
            a = self.arg()
            return f'<span class="sqrt">√<span class="rad">{a}</span></span>'
        if name in ("text", "textrm", "textup", "mbox"):
            self.skip_ws()
            raw = self.read_group() if self.i < len(self.s) and self.s[self.i] == "{" else ""
            t = raw.replace(" ", "&nbsp;") if self.escape else raw
            return f'<span class="tex-text">{t}</span>'
        if name in ("mathrm", "mathbf", "mathit", "mathsf", "mathcal", "mathbb"):
            raw = self.read_group() if self.i < len(self.s) and self.s[self.i] == "{" else self.arg()
            return f'<span class="tex-{name}">{Tex(raw, self.escape, self.display).parse()}</span>'
        if name == "operatorname":
            raw = self.read_group()
            return f'<span class="tex-op">{_expand(self.lit(raw))}</span>'
        if name in ("bar", "overline"):
            return f'<span class="bar">{self.arg()}</span>'
        if name == "underline":
            return f'<span class="underline">{self.arg()}</span>'
        if name == "hat":
            return f'<span class="hat">{self.arg()}</span>'
        if name in LEFT_RIGHT:
            self.skip_ws()
            if self.i < len(self.s) and self.s[self.i] == ".":
                self.i += 1
            return ""
        if name in ("begin",):
            env = self.read_group().strip()
            return self.environment(env)
        if name in ("end",):
            self.read_group()
            return ""
        if name in DROP:
            return ""
        if name in SYMBOLS:
            if self.i < len(self.s) and self.s[self.i] == " ":
                self.i += 1
            return _expand(SYMBOLS[name])
        if name in OPS:
            if self.i < len(self.s) and self.s[self.i] == " ":
                self.i += 1
            return f'<span class="tex-op">{name}</span>'
        UNKNOWN.add(name)
        return self.lit(name)

    # ---- 环境 ----
    def environment(self, env):
        endtok = "\\end{" + env + "}"
        k = self.s.find(endtok, self.i)
        if k < 0:
            body = self.s[self.i:]
            self.i = len(self.s)
        else:
            body = self.s[self.i:k]
            self.i = k + len(endtok)
        rows = split_top(body, r"\\")
        rows_html = []
        for r in rows:
            cells = split_top(r, "&")
            cells_html = [Tex(c.strip(), self.escape, self.display).parse() for c in cells]
            if env == "cases":
                rows_html.append('<span class="case-row">' + "".join(f'<span class="case-cell">{c}</span>' for c in cells_html) + "</span>")
            else:
                rows_html.append('<span class="matrix-row">' + "".join(f'<span class="matrix-cell">{c}</span>' for c in cells_html) + "</span>")
        if env == "cases":
            return '<span class="cases"><span class="brace">{</span><span class="cases-body">' + "".join(rows_html) + "</span></span>"
        br = {"bmatrix": ("[", "]"), "pmatrix": ("(", ")"), "vmatrix": ("|", "|"), "Bmatrix": ("{", "}")}.get(env, ("", ""))
        return (f'<span class="matrix"><span class="m-open">{br[0]}</span>'
                f'<span class="m-body">{"".join(rows_html)}</span><span class="m-close">{br[1]}</span></span>')


def split_top(s, delim):
    """按 delim 在花括号深度 0 处切分。"""
    parts = []
    depth = 0
    start = 0
    i = 0
    L = len(delim)
    while i < len(s):
        ch = s[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif depth == 0 and s.startswith(delim, i):
            parts.append(s[start:i])
            i += L
            start = i
            continue
        i += 1
    parts.append(s[start:])
    return parts


def render(tex, escape=True, display=False):
    t = tex.strip()
    if t.startswith("$$"):
        t = t[2:]
    if t.endswith("$$"):
        t = t[:-2]
    elif t.endswith("$"):
        t = t[:-1]
    return Tex(t.strip(), escape=escape, display=display).parse()


def render_inline(already_escaped):
    """用于 inline() 中已做 html.escape 的 $...$ 内容。"""
    return Tex(already_escaped, escape=False, display=False).parse()
