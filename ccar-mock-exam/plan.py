"""Construit le plan d'un examen : quels scénarios, combien de questions par domaine / task statement."""
import random
from collections import defaultdict

from blueprint import DOMAINS, SCENARIOS, TASK_STATEMENTS


def domain_quotas(total: int) -> dict[int, int]:
    """Répartition par la méthode du plus grand reste (60 -> 16/11/12/12/9)."""
    raw = {d: total * w / 100 for d, (_, w) in DOMAINS.items()}
    quotas = {d: int(v) for d, v in raw.items()}
    leftover = total - sum(quotas.values())
    for d in sorted(raw, key=lambda d: raw[d] - quotas[d], reverse=True)[:leftover]:
        quotas[d] += 1
    return quotas


def _assign(total, chosen, rng):
    """Une tentative : domaines traités dans un ordre aléatoire, chaque question va au scénario éligible le moins chargé."""
    load = {s: 0 for s in chosen}
    slots = {s: [] for s in chosen}
    quotas = domain_quotas(total)
    order = [d for d, n in quotas.items() for _ in range(n)]
    rng.shuffle(order)
    ts_cycle = {}
    for d in quotas:
        ids = [t for t in TASK_STATEMENTS if t.startswith(f"{d}.")]
        rng.shuffle(ids)
        ts_cycle[d] = iter(ids * (quotas[d] // len(ids) + 1))
    for d in order:
        eligible = [s for s in chosen if d in SCENARIOS[s]["domains"]] or chosen
        target = min(eligible, key=lambda s: (load[s], rng.random()))
        load[target] += 1
        slots[target].append({"domain": d, "task_statement": next(ts_cycle[d])})
    return slots, max(load.values()) - min(load.values())


def build_plan(total: int, rng: random.Random, scenario_ids: list[int] | None = None) -> list[dict]:
    """Retourne une liste de scénarios : {id, slots:[{domain, task_statement}]}.

    Respecte les poids par domaine et les domaines primaires de chaque scénario, en équilibrant
    au mieux le nombre de questions par scénario (meilleur de 300 tirages).
    """
    best = None
    for _ in range(40 if not scenario_ids else 1):  # tirage libre : on écarte les combinaisons déséquilibrées
        chosen_try = scenario_ids or rng.sample(sorted(SCENARIOS), 4)
        for _ in range(300):
            slots, spread = _assign(total, chosen_try, rng)
            if best is None or spread < best[1]:
                best = (slots, spread, chosen_try)
            if spread <= 1:
                break
        if best[1] <= 3:
            break
    chosen = best[2]
    plan = []
    for s in chosen:
        rng.shuffle(best[0][s])
        plan.append({"id": s, "slots": best[0][s]})
    return plan
