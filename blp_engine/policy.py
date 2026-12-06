"""Bell-LaPadula (BLP) policy engine. Pure Python, no Django dependency.

Standalone demo:  python -m blp_engine.policy
"""
from dataclasses import dataclass, field
from typing import FrozenSet, List

LEVELS = {
    0: ("UNCLASSIFIED", "Ochiq"),
    1: ("CONFIDENTIAL", "Maxfiy"),
    2: ("SECRET", "O'ta maxfiy"),
    3: ("TOP_SECRET", "Mutlaqo maxfiy"),
}
COMPARTMENTS = ["Razvedka", "Operativ", "Kiber", "Logistika", "Artilleriya"]

READ, WRITE, CREATE, SEND, DECLASSIFY = "READ", "WRITE", "CREATE", "SEND", "DECLASSIFY"
READ_ACTIONS = {READ}
WRITE_ACTIONS = {WRITE, CREATE, SEND}

RULE_SS = "Simple Security (No Read Up)"
RULE_STAR = "★-Property (No Write Down)"
RULE_TRANQ = "Tranquility (Deklassifikatsiya)"


@dataclass(frozen=True)
class Label:
    """Security label = (level, set of compartments)."""
    level: int
    compartments: FrozenSet[str] = frozenset()


@dataclass
class Step:
    title: str
    detail: str
    ok: bool


@dataclass
class Decision:
    allowed: bool
    rule: str
    steps: List[Step] = field(default_factory=list)
    explanation: str = ""


def lv(n: int) -> str:
    return f"{n} · {LEVELS[n][1]} ({LEVELS[n][0]})"


def fmt(comps) -> str:
    return "{" + ", ".join(sorted(comps)) + "}" if comps else "{ } (bo'sh)"


def describe(label: Label) -> str:
    return f"{LEVELS[label.level][1]} {fmt(label.compartments)}"


def dominates(a: Label, b: Label) -> bool:
    """a dominates b  <=>  a.level >= b.level AND b.compartments ⊆ a.compartments."""
    return a.level >= b.level and b.compartments.issubset(a.compartments)


def check_read(subject: Label, obj: Label) -> Decision:
    """Simple Security Property (No Read Up)."""
    level_ok = subject.level >= obj.level
    missing = obj.compartments - subject.compartments
    comp_ok = not missing
    steps = [
        Step("1. Daraja taqqoslash", f"Sub'ekt {lv(subject.level)} ≥ Ob'ekt {lv(obj.level)}", level_ok),
        Step("2. Bo'limlar (need-to-know)",
             f"Ob'ekt {fmt(obj.compartments)} ⊆ Sub'ekt {fmt(subject.compartments)}"
             + (f" — yetishmaydi: {fmt(missing)}" if missing else ""), comp_ok),
    ]
    ok = level_ok and comp_ok
    if ok:
        expl = "Sub'ekt ob'ektni dominantlik qiladi: daraja yetarli va barcha bo'limlarga kirish bor. O'qishga ruxsat berildi."
    else:
        why = []
        if not level_ok:
            why.append(f"sub'ekt darajasi ({LEVELS[subject.level][1]}) ob'ekt darajasidan ({LEVELS[obj.level][1]}) past — yuqoriga o'qish taqiqlangan")
        if not comp_ok:
            why.append(f"sub'ektda {fmt(missing)} bo'limlariga ruxsat yo'q")
        expl = "O'qish taqiqlandi: " + "; ".join(why) + "."
    return Decision(ok, RULE_SS, steps, expl)


def check_write(subject: Label, target: Label) -> Decision:
    """★-Property (No Write Down) for WRITE / CREATE / SEND."""
    level_ok = target.level >= subject.level
    missing = subject.compartments - target.compartments
    comp_ok = not missing
    steps = [
        Step("1. Daraja taqqoslash", f"Nishon {lv(target.level)} ≥ Sub'ekt {lv(subject.level)}", level_ok),
        Step("2. Bo'limlar",
             f"Sub'ekt {fmt(subject.compartments)} ⊆ Nishon {fmt(target.compartments)}"
             + (f" — nishonda yo'q: {fmt(missing)}" if missing else ""), comp_ok),
    ]
    ok = level_ok and comp_ok
    if ok:
        expl = "Nishon darajasi va bo'limlari sub'ektnikidan kam emas. Yozishga ruxsat berildi."
    else:
        why = []
        if not level_ok:
            why.append(f"nishon darajasi ({LEVELS[target.level][1]}) sub'ekt darajasidan ({LEVELS[subject.level][1]}) past — pastga yozish taqiqlangan, axborot sizib chiqishi mumkin")
        if not comp_ok:
            why.append(f"sub'ekt bo'limlari {fmt(missing)} nishonda mavjud emas")
        expl = "Yozish taqiqlandi: " + "; ".join(why) + "."
    return Decision(ok, RULE_STAR, steps, expl)


def check_declassify(subject: Label, obj: Label, new_level: int, trusted: bool) -> Decision:
    """Tranquility: only a trusted officer who can read the object may lower its level."""
    can_read = check_read(subject, obj).allowed
    lowers = new_level < obj.level
    steps = [
        Step("1. Ishonchli ofitser", f"is_trusted_officer = {trusted}", trusted),
        Step("2. Hujjatga dominantlik", "Sub'ekt hujjatni o'qiy oladi" if can_read else "Sub'ekt hujjatni o'qiy olmaydi", can_read),
        Step("3. Daraja faqat pasaytiriladi", f"Yangi {new_level} < Joriy {obj.level}", lowers),
    ]
    ok = trusted and can_read and lowers
    if ok:
        expl = "Tranquility: daraja o'zgartirishga faqat ishonchli ofitser ruxsat etilgan. Deklassifikatsiya bajarildi."
    else:
        why = []
        if not trusted:
            why.append("daraja faqat ishonchli ofitser (is_trusted_officer) tomonidan pasaytiriladi")
        if not can_read:
            why.append("tahrirlash uchun hujjatni o'qish huquqi kerak")
        if not lowers:
            why.append("yangi daraja joriy darajadan past bo'lishi shart")
        expl = "Deklassifikatsiya taqiqlandi: " + "; ".join(why) + "."
    return Decision(ok, RULE_TRANQ, steps, expl)


def evaluate(action: str, subject: Label, obj: Label) -> Decision:
    if action in READ_ACTIONS:
        return check_read(subject, obj)
    if action in WRITE_ACTIONS:
        return check_write(subject, obj)
    raise ValueError(f"Unsupported action: {action}")


if __name__ == "__main__":
    soldier = Label(0, frozenset({"Logistika"}))
    general = Label(3, frozenset(COMPARTMENTS))
    secret_doc = Label(2, frozenset({"Razvedka"}))
    for act, s, o in [(READ, soldier, secret_doc), (READ, general, secret_doc),
                      (WRITE, soldier, secret_doc), (WRITE, general, Label(0))]:
        d = evaluate(act, s, o)
        print(f"{act:6} {'ALLOWED' if d.allowed else 'DENIED ':7} {d.rule} — {d.explanation}")
