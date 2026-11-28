"""Rule-based plain-English summaries of docket entry types. No AI service needed."""
from __future__ import annotations

import re

# (pattern, urgency, plain-English template). First match wins; order matters.
RULES: list[tuple[str, str, str]] = [
    (r"notice of removal", "high", "The case was moved (removed) from state court into federal court."),
    (r"temporary restraining order|\btro\b", "high", "A party asked for, or the court ruled on, an emergency order (TRO) to stop something right away."),
    (r"preliminary injunction", "high", "A party asked for, or the court ruled on, a court order to stop or require something while the case goes on."),
    (r"default judgment", "high", "The court entered or considered a default judgment, a ruling against a party that did not respond."),
    (r"entry of default|clerk'?s default|\bdefault\b", "high", "A party is (or may be) in default for not responding on time."),
    (r"voluntary petition|chapter (7|11|13) (petition|case)|petition for relief", "high", "A bankruptcy case was filed."),
    (r"notice of voluntary dismissal|stipulation of dismissal|dismissal", "high", "All or part of the case was dropped or dismissed."),
    (r"\bjudgment\b", "high", "The court entered a judgment, a decision that resolves claims in the case."),
    (r"answer to (the )?(amended )?complaint|\banswer\b", "medium", "A defendant filed its formal written response (answer) to the complaint."),
    (r"\bcomplaint\b", "high", "A complaint was filed: this starts a lawsuit or adds claims."),
    (r"summons returned executed", "medium", "Proof was filed that a defendant was formally served. In federal court a defendant usually has 21 days after service to respond (60 days for the U.S. government), FRCP 12(a)."),
    (r"summons issued|summons", "low", "The court issued a summons so the defendants can be formally served."),
    (r"motion to dismiss", "high", "A party asked the court to throw out the case or some of its claims."),
    (r"summary judgment", "high", "A party asked the judge to decide the case (or an issue) without a trial."),
    (r"order on motion for extension|order granting.*extension", "low", "The judge ruled on a request for more time."),
    (r"extension of time|motion for extension|enlarge", "low", "A party asked for more time to meet a deadline."),
    (r"intervene", "medium", "Someone asked to join the case as a party (intervene)."),
    (r"leave to file", "low", "A party asked permission to file a document."),
    (r"memorandum in opposition|opposition to motion|response in opposition", "medium", "A party filed a written argument opposing a motion."),
    (r"memorandum in support|brief in support", "medium", "A party filed a written argument supporting a motion."),
    (r"reply", "low", "A party filed a reply brief, the last word on a pending motion."),
    (r"scheduling order|set/reset deadlines|deadlines", "medium", "The court set or changed case deadlines. Check the docket for the new dates."),
    (r"notice of hearing|hearing set|\bhearing\b", "medium", "A hearing was held or scheduled."),
    (r"status report", "low", "A party told the court where the case stands (status report)."),
    (r"notice of appearance", "low", "A lawyer formally joined the case."),
    (r"withdraw", "low", "A lawyer asked to withdraw, or a filing was withdrawn."),
    (r"transcript", "low", "A transcript of a hearing was filed."),
    (r"meeting of creditors|341", "medium", "The bankruptcy meeting of creditors (341 meeting) was scheduled or held."),
    (r"proof of claim|claim", "low", "A creditor filed a claim for money it says it is owed."),
    (r"discharge", "high", "The bankruptcy court granted (or addressed) a discharge of debts."),
    (r"motion for relief from (the )?stay|relief from stay", "high", "A creditor asked the bankruptcy court to let it pursue collection or foreclosure."),
    (r"plan|disclosure statement", "medium", "A bankruptcy plan or disclosure statement was filed or ruled on."),
    (r"bnc certificate of mailing", "low", "The bankruptcy noticing center confirmed it mailed a court notice to the parties."),
    (r"\bmotion\b", "medium", "A party filed a motion asking the court to do something."),
    (r"minute (order|entry)|\.order|\border\b", "medium", "The judge entered an order. Open it to see what was decided."),
    (r"notice", "low", "A notice was filed."),
]


def extract_entry_type(description: str) -> str:
    """PACER RSS descriptions look like '[Answer to Complaint] (<a ...>6</a>)'."""
    m = re.search(r"\[([^\]]+)\]", description or "")
    text = m.group(1) if m else re.sub(r"<[^>]+>", " ", description or "")
    return re.sub(r"\s+", " ", text).strip().lstrip(".")


def summarize(entry_type: str, case_title: str = "") -> dict:
    t = (entry_type or "").lower()
    for pat, urgency, plain in RULES:
        if re.search(pat, t):
            return {"plain": plain, "urgency": urgency, "rule": pat}
    if not t:
        return {"plain": "A new entry was added to the docket. Open the docket for details.", "urgency": "low", "rule": ""}
    return {"plain": f"New docket entry: {entry_type}. Open the docket for details.", "urgency": "low", "rule": ""}
