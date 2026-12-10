"""UX fix 16: several languages. Every message key the code uses exists in frontend/src/locales/en.json and zh.json,
with no empty values, and neither file names the client."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOC = ROOT / "frontend" / "src" / "locales"
SRC = ROOT / "frontend" / "src"
LANGS = ("en", "zh")


def load(lang: str) -> dict:
    return json.loads((LOC / f"{lang}.json").read_text(encoding="utf8"))


def flat(d: dict, pre: str = "") -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in d.items():
        if isinstance(v, dict):
            out |= flat(v, f"{pre}{k}.")
        else:
            out[pre + k] = v
    return out


def has(keys: dict[str, str], k: str) -> bool:
    """A key, or its plural forms (i18next: key_one / key_other)."""
    return k in keys or f"{k}_other" in keys


def has_prefix(keys: dict[str, str], pre: str) -> bool:
    return any(x.startswith(pre) for x in keys)


# Keys in the frontend: i18n.t('a.b'), t('a.b'), and screen helpers such as  const tt = (k…) => i18n.t(`trends.${k}`…)
HELPER = re.compile(r"const (\w+) = \(k: string[^=]*=> i18n\.t\(`([\w.]*)\$\{k\}`")
CALL = r"(?<![\w.]){name}\((['`])([^'`]+)\1"


def frontend_keys() -> tuple[set[str], set[str]]:
    """(exact keys, dynamic prefixes) used in the .ts / .tsx files."""
    exact, dyn = set(), set()
    for f in list(SRC.rglob("*.tsx")) + list(SRC.rglob("*.ts")):
        s = f.read_text(encoding="utf8")
        helpers = {"t": "", "i18n.t": ""}
        for name, pre in HELPER.findall(s):
            helpers[name] = pre
        if "useTranslation" not in s and "i18n" not in s:
            continue
        for name, pre in helpers.items():
            for _, k in re.findall(CALL.format(name=re.escape(name)), s):
                full = pre + k
                if "${" in full:
                    dyn.add(full.split("${")[0])
                elif re.fullmatch(r"[\w.-]+", full) and "." in full:
                    exact.add(full)
    return exact, dyn


def test_language_files_have_the_same_keys_and_no_empty_values():
    en, zh = flat(load("en")), flat(load("zh"))
    base = lambda ks: {re.sub(r"_(one|other)$", "", k) for k in ks}
    assert base(en) == base(zh), (base(en) ^ base(zh))
    for lang, keys in (("en", en), ("zh", zh)):
        empty = [k for k, v in keys.items() if not str(v).strip()]
        assert not empty, f"{lang}.json: empty values {empty}"


def test_every_key_used_in_the_frontend_exists_in_both_files():
    exact, dyn = frontend_keys()
    assert len(exact) > 300, len(exact)   # the scan really found the keys
    for lang in LANGS:
        keys = flat(load(lang))
        missing = sorted(k for k in exact if not has(keys, k))
        assert not missing, f"{lang}.json is missing {missing}"
        nodyn = sorted(p for p in dyn if p and not has_prefix(keys, p))
        assert not nodyn, f"{lang}.json has nothing under {nodyn}"


def test_language_files_do_not_name_the_client():
    bad = re.compile(r"dsv", re.I)
    for lang in LANGS:
        txt = (LOC / f"{lang}.json").read_text(encoding="utf8")
        hits = [txt[max(0, m.start() - 40):m.end() + 40] for m in bad.finditer(txt)]
        assert not hits, f"{lang}.json names the client: {hits}"


# ---------------------------------------------------------------- backend messages (UX fix 16b)
def render(m, en: dict[str, str]) -> str:
    """A backend message rendered with en.json the way the frontend does (src/i18n.ts), in English."""
    from app.fmt import day_label, day_n, fmt, hhmm, to_fixed, when, WD as WDN
    from app.i18n import Msg, RichMsg

    def val(v):
        if isinstance(v, (Msg, RichMsg)):
            return render(v, en)
        if isinstance(v, bool):
            return str(v)
        if isinstance(v, (int, float)):
            return fmt(v)
        if isinstance(v, (list, tuple)):
            return en["common.sep"].join(val(x) for x in v)
        if isinstance(v, dict):
            if "d" in v: return day_label(v["d"])
            if "ds" in v: return day_n(v["ds"])
            if "wd" in v: return WDN[v["wd"] % 7]
            if "w" in v: return when(v["w"])
            if "hm" in v: return hhmm(v["hm"])
            if "f" in v: return to_fixed(v["f"], v.get("n", 1))
            if "m" in v:
                m = v["m"]
                return f"{m} min" if m < 60 else f"{m // 60} h" + (f" {m % 60} min" if m % 60 else "")
        return "" if v is None else str(v)

    key, p = m.key, m.params
    if key == "common.firstSentence":                   # cut after translating, as src/i18n.ts does
        s = val(p["v"])
        return s[:s.find(". ") + 1] if ". " in s else s
    tpl = en.get(key)
    if tpl is None and "count" in p:
        tpl = en.get(f"{key}_{'one' if p['count'] == 1 else 'other'}")
    assert tpl is not None, f"en.json has no {key}"
    vals = {k: (fmt(v) if k == "count" and isinstance(v, (int, float)) else val(v)) for k, v in p.items()}
    if "count" in p and "n" not in vals:
        vals["n"] = fmt(p["count"])
    out = re.sub(r"\{\{(\w+)(?:, *\w+)?\}\}", lambda g: vals.get(g.group(1), g.group(0)), tpl)
    return re.sub(r"</?b>", "", out)


def collect(obj, out: list):
    from app.i18n import Msg, RichMsg
    if isinstance(obj, (Msg, RichMsg)):
        out.append(obj)
        for v in obj.params.values():
            collect(v, out)
    elif isinstance(obj, dict):
        for v in obj.values():
            collect(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            collect(v, out)


def test_backend_messages_match_their_english_text(tmp_path, monkeypatch):
    """Every message any screen sends (all roles, several times, now / looking back / projection), rendered with en.json,
    reads exactly like the English text the backend writes. So the frontend shows the same English, and zh.json has
    the same keys to translate."""
    from app import service as svc
    from app.engine import ROLES
    from app.i18n import RichMsg
    from app.screens import VIEWS
    from app.state import Store
    store = Store(tmp_path / "state.json")
    monkeypatch.setattr(svc, "get_store", lambda: store)
    en = flat(load("en"))
    for r in ROLES:
        try:
            svc.seed(20 * 1440 + 540, r)
        except svc.ActionError:
            pass
    msgs: list = []
    collect(svc.meta(), msgs)
    for t in (16 * 1440 + 540, 18 * 1440 + 1200, 19 * 1440 + 960, 20 * 1440 + 540, 23 * 1440 + 600):   # Thu 20 16:00: MGR-05 lend card (UX fix 20)
        for r in ROLES:
            for v in VIEWS:
                collect(svc.frame(t, None, r, v, {}), msgs)
            collect(svc.frame(t, t - 600, r, "priorities", {}), msgs)
            collect(svc.frame(t, t + 300, r, "priorities", {}), msgs)
    for wi in (-20, 0, 20, 50):
        collect(svc.get_whatif(wi), msgs)
    for i in (0, 5, 100):
        collect(svc.get_order(i, 20 * 1440 + 540, None, "out"), msgs)
        collect(svc.get_asn(i, 20 * 1440 + 540, None, "in"), msgs)
    assert len(msgs) > 1000, len(msgs)
    seen, bad = set(), []
    for m in msgs:
        k = (m.key, str(m) if not isinstance(m, RichMsg) else "".join(s[0] for s in m))
        if k in seen:
            continue
        seen.add(k)
        try:
            got = render(m, en)
        except AssertionError as e:
            bad.append(str(e))
            continue
        grp = lambda x: re.sub(r"(?<=\d),(?=\d{3})", "", x)   # the frontend adds thousands separators where the old text had none
        if grp(got) != grp(k[1]):
            bad.append(f"{m.key}: en.json gives {got!r}, the backend writes {k[1]!r}")
    assert not bad, "\n".join(sorted(set(bad))[:40])


def test_every_backend_message_call_has_its_key_and_values():
    """Static check of every M("key", text, values) / RM(...) call in the backend, including paths the screens test does
    not reach: the key is in en.json (or its plural forms), and every {{value}} its template uses is passed."""
    import ast
    en = flat(load("en"))
    bad = []
    for f in (ROOT / "backend" / "app").rglob("*.py"):
        tree = ast.parse(f.read_text(encoding="utf8"))
        for n in ast.walk(tree):
            if not (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("M", "RM") and n.args):
                continue
            k = n.args[0]
            if any(isinstance(kw.arg, type(None)) for kw in n.keywords):
                continue                                     # **params: checked at run time
            names = {kw.arg for kw in n.keywords}
            if isinstance(k, ast.Constant):
                keys = [k.value]
            elif isinstance(k, ast.JoinedStr):              # f"…{x}…": every key with that prefix and suffix
                rx = "".join(re.escape(v.value) if isinstance(v, ast.Constant) else r"[\w-]+" for v in k.values)
                keys = sorted({b for b in (re.sub(r"_(one|other)$", "", x) for x in en) if re.fullmatch(rx, b)})
                if not keys:
                    bad.append(f"{f.name}:{n.lineno} no key matches {rx}")
                    continue
            elif isinstance(k, ast.IfExp) and all(isinstance(x, ast.Constant) for x in (k.body, k.orelse)):
                keys = [k.body.value, k.orelse.value]
            else:
                continue
            dyn = isinstance(k, ast.JoinedStr)            # an f-string key: at least one matching key must get all its values
            miss = []
            for key in keys:
                tpls = [en[x] for x in (key, f"{key}_one", f"{key}_other") if x in en]
                if not tpls:
                    miss.append(f"{f.name}:{n.lineno} en.json has no {key}")
                    continue
                need = {v for t in tpls for v in re.findall(r"\{\{(\w+)", t)} - names - ({"n"} if "count" in names else set())
                if need:
                    miss.append(f"{f.name}:{n.lineno} {key} needs {sorted(need)}")
            if miss and (not dyn or len(miss) == len(keys)):
                bad.extend(miss[:3] if dyn else miss)
    assert not bad, "\n".join(bad[:40])
