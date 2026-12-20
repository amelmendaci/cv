#!/usr/bin/env python3
"""Agent générateur d'examens blancs CCAR-F (Claude Certified Architect – Foundations).

Pipeline :  guide officiel -> plan (blueprint 27/18/20/20/15, 4 scénarios sur 6)
            -> génération par lots (sortie structurée) -> mélange des options
            -> vérification indépendante en aveugle -> régénération des questions douteuses
            -> examen HTML autonome (chrono, score 100-1000, rapport par domaine).
"""
import argparse
import json
import random
import sys
import time
from datetime import datetime
from pathlib import Path

import anthropic
from pydantic import BaseModel

from blueprint import DOMAINS, PASSING_SCALED, SCENARIOS, TASK_STATEMENTS, TIME_LIMIT_MIN, TOTAL_QUESTIONS
from plan import build_plan

HERE = Path(__file__).parent
BATCH = 8  # questions par appel : garde la sortie largement sous max_tokens


# ---------- schémas de sortie structurée ----------
class Option(BaseModel):
    text: str
    is_correct: bool
    rationale: str  # pourquoi cette option est juste / fausse (sans citer de lettre)


class GenQuestion(BaseModel):
    stem: str
    options: list[Option]


class GenBatch(BaseModel):
    questions: list[GenQuestion]


class Verdict(BaseModel):
    id: int
    choice: str  # A-D
    ambiguous: bool
    note: str


class VerdictBatch(BaseModel):
    verdicts: list[Verdict]


# ---------- prompts ----------
GEN_SYSTEM = """You are a senior item writer for the Claude Certified Architect – Foundations (CCAR-F) exam.
The official exam guide is provided below. It is your only source of truth for what is tested.

Write items that are indistinguishable in style and difficulty from the guide's sample questions (section 9):
- Scenario-based, single best answer, exactly 4 options.
- The stem describes a concrete production situation (symptoms, metrics, logs, constraints) and asks for
  "the most effective", "the best first step", "the root cause", etc. It never names the answer.
- Exactly one option is correct. Every distractor is a plausible approach a competent but under-informed engineer
  would pick: typically probabilistic instead of deterministic enforcement, over-engineering when a simpler
  fix exists, treating a symptom instead of the root cause, or a valid idea that is not the *first* step.
- Distractors must not be absurd, joke options, or "all/none of the above". Options have similar length and
  grammatical form; the correct one must not be longer or more detailed than the others.
- Test judgment and tradeoffs, not trivia. Test only behaviour stated in the guide's task statements, or
  well-documented Claude / Claude Code / Agent SDK / MCP behaviour. Never invent flags, parameters, APIs or
  config keys that you are not certain exist. If a distractor uses a non-existent feature, the stem must make
  the item answerable without knowing that fact.
- Each rationale (one per option) explains why the option is right or wrong, referring to options by content,
  never by letter (letters are shuffled afterwards).
- Write in English, like the real exam."""

SOLVER_SYSTEM = """You are an experienced Claude solution architect sitting the CCAR-F exam. The official exam
guide is provided below. For each question, pick the single best answer (A-D). Mark ambiguous=true if two options
are defensible, if none is clearly correct, or if the item relies on a feature you believe does not exist.
Keep notes to one sentence."""


def system_blocks(role_prompt: str, guide: str) -> list[dict]:
    return [
        {"type": "text", "text": role_prompt},
        {"type": "text", "text": f"<exam_guide>\n{guide}\n</exam_guide>", "cache_control": {"type": "ephemeral"}},
    ]


def load_guide(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        from pypdf import PdfReader

        return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
    return path.read_text(encoding="utf-8")


def previous_stems(out_dir: Path, limit: int = 120) -> list[str]:
    stems = []
    for f in sorted(out_dir.glob("exam-*.json")):
        try:
            for q in json.loads(f.read_text())["questions"]:
                stems.append(q["stem"][:90])
        except (OSError, KeyError, json.JSONDecodeError):
            continue
    return stems[-limit:]


# ---------- appels API ----------
def call_parse(client, model, system, user, schema):
    resp = client.messages.parse(
        model=model,
        max_tokens=16000,
        system=system,
        messages=[{"role": "user", "content": user}],
        output_format=schema,
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError(f"Requête refusée par le modèle : {getattr(resp, 'stop_details', None)}")
    if resp.stop_reason == "max_tokens" or resp.parsed_output is None:
        raise RuntimeError("Sortie tronquée ou invalide ; réessayez avec --batch plus petit.")
    return resp.parsed_output


def gen_batch(client, model, guide, scenario_id, slots, avoid, extra=""):
    sc = SCENARIOS[scenario_id]
    lines = [
        f"{i + 1}. Domain {s['domain']} ({DOMAINS[s['domain']][0]}) – Task Statement {s['task_statement']}: "
        f"{TASK_STATEMENTS[s['task_statement']]}"
        for i, s in enumerate(slots)
    ]
    avoid_txt = "\n".join(f"- {a}" for a in avoid) if avoid else "(none)"
    user = (
        f"Scenario {scenario_id}: {sc['name']}\n{sc['text']}\n\n"
        f"Write exactly {len(slots)} questions, in this order, each anchored in the scenario above and "
        f"targeting the given task statement:\n" + "\n".join(lines) + "\n\n"
        f"Do not repeat or closely paraphrase any of these existing questions:\n{avoid_txt}\n"
        f"{extra}\nReturn each question with exactly 4 options, exactly one is_correct."
    )
    batch = call_parse(client, model, system_blocks(GEN_SYSTEM, guide), user, GenBatch)
    if len(batch.questions) != len(slots):
        raise RuntimeError(f"{len(batch.questions)} questions reçues au lieu de {len(slots)}")
    return batch.questions


def valid(q: GenQuestion) -> bool:
    return len(q.options) == 4 and sum(o.is_correct for o in q.options) == 1


def finalize(q: GenQuestion, slot: dict, scenario_id: int, rng: random.Random) -> dict:
    opts = q.options[:]
    rng.shuffle(opts)
    return {
        "scenario": scenario_id,
        "domain": slot["domain"],
        "task_statement": slot["task_statement"],
        "stem": q.stem.strip(),
        "options": [{"text": o.text.strip(), "rationale": o.rationale.strip()} for o in opts],
        "answer": "ABCD"[[o.is_correct for o in opts].index(True)],
        "flagged": False,
    }


def verify(client, model, guide, questions: list[dict]) -> list[Verdict]:
    parts = []
    for i, q in enumerate(questions):
        opts = "\n".join(f"{'ABCD'[j]}. {o['text']}" for j, o in enumerate(q["options"]))
        parts.append(f"Question {i}: ({SCENARIOS[q['scenario']]['name']})\n{q['stem']}\n{opts}")
    out = call_parse(client, model, system_blocks(SOLVER_SYSTEM, guide), "\n\n".join(parts), VerdictBatch)
    return out.verdicts


# ---------- orchestration ----------
def make_exam(args, client, guide, rng) -> dict:
    out_dir = Path(args.out)
    avoid = previous_stems(out_dir)
    plan = build_plan(args.questions, rng, args.scenarios)
    questions: list[dict] = []

    for sc in plan:
        sid, slots = sc["id"], sc["slots"]
        print(f"\n== Scénario {sid} – {SCENARIOS[sid]['name']} ({len(slots)} questions)")
        built: list[dict] = []
        for start in range(0, len(slots), args.batch):
            chunk = slots[start : start + args.batch]
            raw = gen_batch(client, args.model, guide, sid, chunk, avoid + [b["stem"][:90] for b in built])
            for q, slot in zip(raw, chunk):
                if not valid(q):
                    print("   ! question invalide ignorée, régénération individuelle")
                    q = gen_batch(client, args.model, guide, sid, [slot], avoid)[0]
                built.append(finalize(q, slot, sid, rng))
            print(f"   générées : {len(built)}/{len(slots)}")

        if not args.no_verify:
            verdicts = {v.id: v for v in verify(client, args.model, guide, built)}
            bad = [
                i for i, q in enumerate(built)
                if i not in verdicts or verdicts[i].ambiguous or verdicts[i].choice.strip().upper()[:1] != q["answer"]
            ]
            print(f"   vérification en aveugle : {len(bad)} question(s) douteuse(s)")
            for i in bad:
                note = verdicts[i].note if i in verdicts else "no verdict"
                slot = {"domain": built[i]["domain"], "task_statement": built[i]["task_statement"]}
                extra = f"A previous draft was rejected by a reviewer ({note}). Make the item unambiguous."
                retry = gen_batch(client, args.model, guide, sid, [slot], avoid + [built[i]["stem"][:90]], extra)[0]
                if valid(retry):
                    new = finalize(retry, slot, sid, rng)
                    v2 = verify(client, args.model, guide, [new])[0]
                    new["flagged"] = v2.ambiguous or v2.choice.strip().upper()[:1] != new["answer"]
                    built[i] = new
                else:
                    built[i]["flagged"] = True
        questions.extend(built)

    return {
        "meta": {
            "created": datetime.now().isoformat(timespec="seconds"),
            "model": args.model,
            "verified": not args.no_verify,
            "time_limit_min": round(len(questions) * TIME_LIMIT_MIN / TOTAL_QUESTIONS),
            "passing_scaled": PASSING_SCALED,
        },
        "domains": {str(d): n for d, (n, _) in DOMAINS.items()},
        "scenarios": {str(s["id"]): {"name": SCENARIOS[s["id"]]["name"], "text": SCENARIOS[s["id"]]["text"]} for s in plan},
        "task_statements": TASK_STATEMENTS,
        "questions": questions,
    }


def render_html(exam: dict) -> str:
    tpl = (HERE / "template.html").read_text(encoding="utf-8")
    payload = json.dumps(exam, ensure_ascii=False).replace("</", "<\\/")
    return tpl.replace("__EXAM_JSON__", payload)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--guide", required=True, help="Guide d'examen officiel (PDF, .md ou .txt)")
    ap.add_argument("--out", default=str(HERE / "exams"))
    ap.add_argument("--model", default="claude-opus-5-5")
    ap.add_argument("--questions", type=int, default=TOTAL_QUESTIONS, help="60 = examen réel")
    ap.add_argument("--scenarios", type=int, nargs=4, choices=sorted(SCENARIOS), help="forcer 4 scénarios (défaut : tirage)")
    ap.add_argument("--batch", type=int, default=BATCH)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--no-verify", action="store_true", help="saute la vérification en aveugle (moins cher)")
    args = ap.parse_args()

    guide = load_guide(Path(args.guide))
    if "Task Statement" not in guide:
        sys.exit("Le guide ne semble pas lisible (aucun 'Task Statement'). Fournissez le PDF v1.2 officiel.")
    rng = random.Random(args.seed)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    client = anthropic.Anthropic()
    t0 = time.time()
    try:
        exam = make_exam(args, client, guide, rng)
    except anthropic.AuthenticationError:
        sys.exit("Authentification impossible : lancez `ant auth login` ou définissez ANTHROPIC_API_KEY.")
    except anthropic.RateLimitError:
        sys.exit("Limite de débit atteinte : réessayez dans quelques minutes (ou réduisez --batch).")
    except anthropic.APIConnectionError:
        sys.exit("Connexion à l'API impossible.")
    except anthropic.APIStatusError as e:
        sys.exit(f"Erreur API {e.status_code} : {e.message}")

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    (out_dir / f"exam-{stamp}.json").write_text(json.dumps(exam, ensure_ascii=False, indent=2), encoding="utf-8")
    html_path = out_dir / f"exam-{stamp}.html"
    html_path.write_text(render_html(exam), encoding="utf-8")
    flagged = sum(q["flagged"] for q in exam["questions"])
    print(f"\nExamen prêt en {time.time() - t0:.0f}s : {html_path}")
    if flagged:
        print(f"Attention : {flagged} question(s) restent douteuses (marquées dans le rapport).")


if __name__ == "__main__":
    main()
