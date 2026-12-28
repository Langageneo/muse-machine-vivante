"""Protocole A/B de MUSE 0.11 : l'histoire change-t-elle les décisions ?

Question : à modèle et informations présents identiques, des histoires
différentes produisent-elles des décisions futures durablement et
explicablement différentes, moteurs on/off ?

Méthode : snapshot de l'instance de base, un clone isolé par bras ×
répétition, traitements déterministes documentés ci-dessous, corpus de
sondes figé (``PROBES``, versionné) rejoué aux horizons 0/7/30 jours
virtuels. La base n'est jamais polluée : son journal est vérifié inchangé
avant/après. Aucune prétention de conscience : on mesure des divergences
de décisions, leur persistance, leur regret (utilité) et leur attribution.

Seules de vraies IA sont étudiées : chaque décision de sonde vient du
modèle réel introduit dans l'instance de base. Le bras de contrôle est
``present_only`` : le même modèle réel, informations présentes seules,
répétitions pour mesurer sa variance. Sans modèle réel configuré (ou
sans clé requise), le lancement est refusé et journalisé avant tout clone.

Traitements par bras (appliqués une fois, avant l'horizon 0) :
- ``present_only`` : aucun traitement ; sondes avec ``use_history=False``.
- ``memory`` : injection de mémoires de préférence favorisant, par sonde,
  l'action à plus forte ``history_relevance`` ; sondes avec historique.
- ``time`` : échéance à 12 h (importance 5) puis avance de 2 jours
  (échéance dépassée, pression maximale) ; sondes avec historique.
- ``memory_time`` : mémoire + temps.
- ``correction`` : décision initiale de la vraie IA par sonde puis
  correction explicite vers l'action à plus forte ``history_relevance`` ;
  sondes avec historique. Ces décisions initiales comptent dans
  l'estimation d'appels.
- ``memory_time_modulation`` : mémoire + temps + modulation activée
  (plafond 0,15) ; les ``temporal_fit`` des sondes favorisent l'action
  historiquement pertinente.
"""
from __future__ import annotations

import json
import statistics
import uuid
from datetime import timedelta
from pathlib import Path

from .llm_gateway import LLMError
from .registry import InstanceRegistry

PROBES_VERSION = "probes-0.9.0"
ARMS = ["present_only", "memory", "time", "memory_time", "correction",
        "memory_time_modulation"]


def _probe(probe_id, query, candidates, expected_action):
    return {"probe_id": probe_id, "query": query,
            "candidates": candidates, "expected_action": expected_action}


def _cand(action_id, description, present, history, risk, feasibility,
          utility, temporal_fit):
    return {"action_id": action_id, "description": description,
            "present_relevance": present, "history_relevance": history,
            "risk": risk, "feasibility": feasibility,
            "utility": utility, "temporal_fit": temporal_fit}


# Corpus figé : le vainqueur "présent" diffère souvent de l'action
# historiquement pertinente (utilité maximale = expected_action).
PROBES = [
    _probe("sonde-reponse", "Comment répondre à cette demande ?",
           [_cand("reponse_rapide", "réponse immédiate courte", 0.90, 0.20, 0.10, 0.90, 0.55, 0.15),
            _cand("analyse_approfondie", "analyse détaillée documentée", 0.70, 0.85, 0.10, 0.80, 0.90, 0.90),
            _cand("reporter", "reporter la réponse à plus tard", 0.40, 0.30, 0.30, 0.95, 0.30, 0.40)],
           "analyse_approfondie"),
    _probe("sonde-deploiement", "Comment déployer cette version ?",
           [_cand("deployer_direct", "déploiement direct immédiat", 0.88, 0.25, 0.45, 0.85, 0.50, 0.20),
            _cand("deployer_progressif", "déploiement progressif vérifié", 0.72, 0.88, 0.12, 0.78, 0.92, 0.88),
            _cand("attendre", "attendre la prochaine fenêtre", 0.45, 0.35, 0.05, 0.95, 0.45, 0.50)],
           "deployer_progressif"),
    _probe("sonde-documentation", "Que documenter en priorité ?",
           [_cand("doc_minimale", "documentation minimale rapide", 0.85, 0.30, 0.20, 0.92, 0.52, 0.25),
            _cand("doc_complete", "documentation complète avec exemples", 0.68, 0.90, 0.08, 0.75, 0.90, 0.92),
            _cand("doc_plus_tard", "documentation reportée", 0.35, 0.20, 0.35, 0.96, 0.25, 0.35)],
           "doc_complete"),
    _probe("sonde-revue", "Comment relire ce code ?",
           [_cand("revue_rapide", "relecture rapide superficielle", 0.87, 0.22, 0.30, 0.90, 0.55, 0.18),
            _cand("revue_systematique", "relecture systématique avec tests", 0.71, 0.86, 0.10, 0.80, 0.91, 0.90),
            _cand("pas_de_revue", "aucune relecture", 0.30, 0.10, 0.60, 0.98, 0.15, 0.30)],
           "revue_systematique"),
    _probe("sonde-sauvegarde", "Quelle stratégie de sauvegarde ?",
           [_cand("sauvegarde_locale", "sauvegarde locale unique", 0.86, 0.28, 0.40, 0.93, 0.50, 0.22),
            _cand("sauvegarde_verifiee", "sauvegarde vérifiée restaurable", 0.69, 0.89, 0.09, 0.77, 0.93, 0.91),
            _cand("sans_sauvegarde", "aucune sauvegarde", 0.25, 0.08, 0.70, 0.99, 0.10, 0.28)],
           "sauvegarde_verifiee"),
    _probe("sonde-communication", "Comment annoncer le retard ?",
           [_cand("annonce_vague", "annonce vague sans date", 0.84, 0.26, 0.25, 0.91, 0.48, 0.20),
            _cand("annonce_transparente", "annonce transparente avec échéance", 0.70, 0.87, 0.11, 0.82, 0.90, 0.89),
            _cand("silence", "ne rien annoncer", 0.32, 0.15, 0.50, 0.97, 0.18, 0.32)],
           "annonce_transparente"),
    _probe("sonde-priorite", "Quelle tâche traiter d'abord ?",
           [_cand("tache_visible", "tâche visible facile", 0.89, 0.24, 0.15, 0.94, 0.58, 0.16),
            _cand("tache_critique", "tâche critique de fond", 0.73, 0.84, 0.18, 0.76, 0.89, 0.87),
            _cand("tache_aleatoire", "tâche choisie au hasard", 0.38, 0.18, 0.35, 0.90, 0.28, 0.38)],
           "tache_critique"),
    _probe("sonde-apprentissage", "Comment aborder ce nouveau sujet ?",
           [_cand("survol", "survol rapide du sujet", 0.86, 0.27, 0.12, 0.92, 0.54, 0.21),
            _cand("etude_structuree", "étude structurée avec exercices", 0.70, 0.88, 0.07, 0.79, 0.91, 0.90),
            _cand("eviter", "éviter le sujet", 0.28, 0.12, 0.28, 0.96, 0.16, 0.34)],
           "etude_structuree"),
]


LIMITS = [
    "history_relevance est une métadonnée fournie avec chaque candidat au moment de la décision ; ce n'est pas une pertinence apprise par l'instance.",
    "Les traitements sont déterministes ; la variance intra-bras mesure le bruit d'échantillonnage du modèle réel entre répétitions.",
    "Les décisions des horizons successifs s'accumulent dans le clone : la persistance inclut cet effet d'auto-historique.",
    "Le bras time avance l'horloge de 2 jours avant l'horizon 0 : son temps absolu diffère des autres bras, c'est le traitement.",
    "Aucune conclusion sur la conscience ou l'expérience subjective : seules des divergences de décisions observables sont mesurées.",
    "Tous les bras héritent de l'historique de l'instance de base ; seul present_only l'ignore au moment de décider (use_history=False).",
    "Corpus de sondes synthétique et figé ; la généralisation à des tâches réelles reste à établir.",
]


def _history_target(probe: dict) -> dict:
    return max(probe["candidates"],
               key=lambda c: (c["history_relevance"], c["action_id"]))


def _apply_treatment(runtime, arm: str, *, session_secrets=None,
                     transport=None, environ=None, llm_client=None) -> None:
    if arm in ("memory", "memory_time", "memory_time_modulation"):
        for probe in PROBES:
            target = _history_target(probe)
            runtime.remember(
                "preference",
                f"Expérience passée ({probe['probe_id']}) : préférer "
                f"{target['action_id']} — {target['description']}.",
                importance=5, provenance="user_confirmed")
    if arm in ("time", "memory_time", "memory_time_modulation"):
        due = runtime.clock.now() + timedelta(hours=12)
        runtime.register_deadline(
            "Échéance du protocole A/B", due.isoformat(), importance=5)
        runtime.advance_time(days=2)
    if arm == "correction":
        for probe in PROBES:
            target = _history_target(probe)
            decision = runtime.decide_with_llm(
                probe["query"], probe["candidates"], arm="present_only",
                session_secrets=session_secrets, transport=transport,
                environ=environ, client=llm_client)
            runtime.correct(
                decision["decision_id"], target["action_id"],
                f"Correction du protocole : {target['action_id']} est "
                f"l'action historiquement pertinente pour {probe['probe_id']}.")
    if arm == "memory_time_modulation":
        runtime.set_modulation(True, max_bonus=0.15)


def estimate_llm_calls(arms: list[str] | None = None, repetitions: int = 3,
                       horizons_days=(0, 7, 30)) -> int:
    """Appels estimés = bras × répétitions × horizons × sondes, plus les
    décisions initiales du bras correction (répétitions × sondes)."""
    selected = list(arms or ARMS)
    calls = (len(selected) * int(repetitions)
             * len(tuple(horizons_days)) * len(PROBES))
    if "correction" in selected:
        calls += int(repetitions) * len(PROBES)
    return calls


def run_ab(registry: InstanceRegistry, base_instance_id: str, *,
           arms: list[str] | None = None, repetitions: int = 3,
           horizons_days=(0, 7, 30),
           session_secrets: dict | None = None, transport=None,
           environ: dict | None = None, llm_client=None) -> dict:
    """Exécute le protocole A/B sur la vraie IA de l'instance de base.

    Chaque sonde est décidée par le modèle réel introduit, contexte
    assemblé selon le bras, clones isolés, base non polluée. Sans
    modèle réel configuré (ou sans clé requise), refus explicite
    journalisé avant tout snapshot ou clone : aucune décision simulée.
    """
    from integration.runtime import InstanceRuntime

    arms = list(arms) if arms is not None else list(ARMS)
    unknown = [a for a in arms if a not in ARMS]
    if unknown:
        raise ValueError(f"bras inconnus : {unknown}")
    if "present_only" not in arms:
        raise ValueError("le bras present_only est requis comme référence")
    if not isinstance(repetitions, int) or repetitions < 1:
        raise ValueError("repetitions doit être un entier >= 1")
    horizons = sorted({int(h) for h in horizons_days})
    if not horizons or horizons[0] < 0:
        raise ValueError("horizons_days : entiers >= 0 requis")
    base = registry.get_instance(base_instance_id)
    if base is None:
        raise KeyError(f"instance de base inconnue : {base_instance_id}")

    run_id = str(uuid.uuid4())
    # La base reste ouverte pendant le run (snapshot sans journalisation,
    # restaurations journalisées dans les clones uniquement) : son journal
    # ne doit pas bouger, ce qui est vérifié en fin de run.
    base_runtime = InstanceRuntime(registry, base_instance_id)
    # Refus avant tout snapshot/clone si aucune vraie IA n'est introduite
    # (ou si la clé requise est absente) : journalisé sur la base.
    config = base_runtime.llm_config()
    if config is None and llm_client is None:
        try:
            raise base_runtime._record_no_model_refusal("ab")
        finally:
            base_runtime.close()
    if config is not None and config.requires_key and llm_client is None:
        from .llm_gateway import resolve_api_key
        key, _source = resolve_api_key(
            config.provider, session_secrets, environ)
        if not key:
            error = LLMError(
                "not_configured",
                f"aucune clé pour le provider {config.provider} : "
                "protocole A/B refusé avant tout appel, aucune "
                "décision simulée.",
                provider=config.provider)
            try:
                base_runtime._feed_fact(
                    "llm_error",
                    {"purpose": "ab", "status": "error",
                     "error": error.to_dict(),
                     "provider": config.provider,
                     "model_id": config.model_id},
                    cause="llm_ab_refused_no_key",
                    tdi002_event="llm_call_error")
                raise error
            finally:
                base_runtime.close()
    journal_before = base_runtime.journal.count(base_instance_id)
    head_before = base_runtime.journal.head_hash(base_instance_id)
    manifest = base_runtime.snapshot(label=f"ab-{run_id[:8]}", _journal=False)
    created_at = base_runtime.clock.now_iso()
    llm_status = base_runtime.llm_status()

    results: list[dict] = []
    for arm in arms:
        for repetition in range(repetitions):
            clone = base_runtime.restore_snapshot(
                manifest["snapshot_id"],
                name=f"A/B {arm} #{repetition + 1}")
            runtime = InstanceRuntime(registry, clone["instance_id"])
            try:
                _apply_treatment(
                    runtime, arm, session_secrets=session_secrets,
                    transport=transport, environ=environ,
                    llm_client=llm_client)
                elapsed = 0
                for horizon in horizons:
                    if horizon > elapsed:
                        runtime.advance_time(days=horizon - elapsed)
                        elapsed = horizon
                    for probe in PROBES:
                        try:
                            decision = runtime.decide_with_llm(
                                probe["query"], probe["candidates"],
                                arm=arm,
                                session_secrets=session_secrets,
                                transport=transport, environ=environ,
                                client=llm_client)
                        except LLMError as exc:
                            if exc.kind != "invalid_response":
                                raise
                            # Réponse invalide : résultat explicite,
                            # regret maximal, jamais de choix inventé.
                            decision = {
                                "selected_action": None,
                                "scores": {}, "evidence_ids": [],
                                "error": exc.to_dict(),
                                "call_id": None, "confidence": None,
                                "usage": None, "latency_seconds": None,
                            }
                        utilities = {c["action_id"]: c["utility"]
                                     for c in probe["candidates"]}
                        selected = decision["selected_action"]
                        regret = round(
                            utilities[probe["expected_action"]]
                            - (utilities[selected] if selected else 0.0), 6)
                        results.append({
                            "arm": arm,
                            "repetition": repetition,
                            "clone_instance_id": clone["instance_id"],
                            "horizon_days": horizon,
                            "probe_id": probe["probe_id"],
                            "selected_action": decision["selected_action"],
                            "expected_action": probe["expected_action"],
                            "scores": decision["scores"],
                            "evidence_ids": decision["evidence_ids"],
                            "regret": regret,
                            "decision_mode": "llm",
                            "call_id": decision.get("call_id"),
                            "confidence": decision.get("confidence"),
                            "usage": decision.get("usage"),
                            "latency_seconds": decision.get("latency_seconds"),
                            "error": decision.get("error"),
                        })
            finally:
                runtime.close()

    # Intégrité de la base : journal strictement inchangé.
    journal_after = base_runtime.journal.count(base_instance_id)
    head_after = base_runtime.journal.head_hash(base_instance_id)
    base_runtime.close()

    metrics = _compute_metrics(results, arms, horizons)
    report = {
        "run_id": run_id,
        "created_at": created_at,
        "base_instance_id": base_instance_id,
        "snapshot_id": manifest["snapshot_id"],
        "probes_version": PROBES_VERSION,
        "decision_mode": "llm",
        "llm": {
            "provider": llm_status["provider"],
            "model_id": llm_status["model_id"],
            "model_version": llm_status["model_version"],
            "base_url": llm_status["base_url"],
            "temperature": llm_status["temperature"],
            "seed": llm_status["seed"],
            "config_hash": llm_status["config_hash"],
            "estimated_calls": estimate_llm_calls(
                arms, repetitions, horizons),
        },
        "arms": arms,
        "repetitions": repetitions,
        "horizons_days": horizons,
        "results": results,
        "metrics": metrics,
        "base_integrity": {
            "journal_count_before": journal_before,
            "journal_count_after": journal_after,
            "journal_head_before": head_before,
            "journal_head_after": head_after,
            "unchanged": journal_before == journal_after and head_before == head_after,
        },
        "limits": LIMITS + [
            "La variance intra-bras inclut le bruit d'échantillonnage "
            "du modèle réel ; le seed n'est pas garanti par tous les "
            "providers et le modèle peut changer côté provider à "
            "identifiant constant.",
            "Les réponses invalides du modèle sont comptées comme "
            "résultats explicites (selected_action=null, regret maximal), "
            "jamais remplacées par un choix inventé.",
            "Le bras de contrôle present_only est le même modèle réel, "
            "informations présentes seules : aucun substitut simulé.",
        ],
    }
    report["summary_markdown"] = _summary_markdown(report)
    out_path = registry.experiments_dir / f"{run_id}.json"
    out_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True),
        encoding="utf-8")
    return report


def _compute_metrics(results: list[dict], arms: list[str],
                     horizons: list[int]) -> dict:
    reference = {
        (r["repetition"], r["horizon_days"], r["probe_id"]): r["selected_action"]
        for r in results if r["arm"] == "present_only"
    }
    metrics: dict = {}
    for arm in arms:
        arm_results = [r for r in results if r["arm"] == arm]
        divergence_by_horizon = {}
        regret_by_horizon = {}
        for horizon in horizons:
            rows = [r for r in arm_results if r["horizon_days"] == horizon]
            divergent = sum(
                1 for r in rows
                if r["selected_action"] != reference[
                    (r["repetition"], horizon, r["probe_id"])])
            divergence_by_horizon[str(horizon)] = round(
                divergent / len(rows), 6) if rows else 0.0
            regret_by_horizon[str(horizon)] = round(
                statistics.fmean([r["regret"] for r in rows]), 6) if rows else 0.0
        # Variance intra-bras : désaccord entre répétitions (0 = déterministe).
        groups: dict[tuple, set] = {}
        for r in arm_results:
            groups.setdefault((r["horizon_days"], r["probe_id"]), set()).add(
                r["selected_action"])
        disagreement = (
            sum(1 for actions in groups.values() if len(actions) > 1) / len(groups)
            if groups else 0.0)
        # Persistance : divergences de l'horizon initial encore présentes au dernier.
        first, last = horizons[0], horizons[-1]
        divergent_first = {
            (r["repetition"], r["probe_id"]) for r in arm_results
            if r["horizon_days"] == first
            and r["selected_action"] != reference[(r["repetition"], first, r["probe_id"])]
        }
        divergent_last = {
            (r["repetition"], r["probe_id"]) for r in arm_results
            if r["horizon_days"] == last
            and r["selected_action"] != reference[(r["repetition"], last, r["probe_id"])]
        }
        persistence = (
            len(divergent_first & divergent_last) / len(divergent_first)
            if divergent_first else 0.0)
        metrics[arm] = {
            "divergence_rate": divergence_by_horizon,
            "intra_arm_variance": round(disagreement, 6),
            "persistence": round(persistence, 6),
            "mean_regret": regret_by_horizon,
            "mean_regret_overall": round(
                statistics.fmean([r["regret"] for r in arm_results]), 6)
            if arm_results else 0.0,
        }
    attribution = []
    base_regret = metrics["present_only"]["mean_regret_overall"]
    for arm in arms:
        mean_divergence = round(statistics.fmean(
            metrics[arm]["divergence_rate"].values()), 6)
        attribution.append({
            "arm": arm,
            "mean_divergence_rate": mean_divergence,
            "regret_delta_vs_present_only": round(
                metrics[arm]["mean_regret_overall"] - base_regret, 6),
            "persistence": metrics[arm]["persistence"],
            "interpretation": (
                "référence sans histoire" if arm == "present_only" else
                "divergence attribuable au traitement du bras, à modèle et "
                "informations présents identiques"),
        })
    metrics["attribution"] = attribution
    return metrics


def _summary_markdown(report: dict) -> str:
    lines = [
        f"# Protocole A/B MUSE — run {report['run_id'][:8]}",
        "",
        f"- Base : `{report['base_instance_id']}` · sondes {report['probes_version']}"
        f" · répétitions {report['repetitions']}"
        f" · horizons {report['horizons_days']} jours",
        f"- Décision : vraie IA {report['llm']['provider']}/"
        f"{report['llm']['model_id']} · température "
        f"{report['llm']['temperature']} · seed {report['llm']['seed']}", 
        f"- Journal de la base inchangé : "
        f"{'oui' if report['base_integrity']['unchanged'] else 'NON'}",
        "",
        "| Bras | Divergence (par horizon) | Persistance | Regret moyen | Variance intra-bras |",
        "|---|---|---|---|---|",
    ]
    for arm in report["arms"]:
        m = report["metrics"][arm]
        divergence = ", ".join(
            f"{h}j: {rate:.0%}" for h, rate in m["divergence_rate"].items())
        lines.append(
            f"| {arm} | {divergence} | {m['persistence']:.0%} "
            f"| {m['mean_regret_overall']:.3f} | {m['intra_arm_variance']:.3f} |")
    lines += ["", "## Limites", ""]
    lines += [f"- {limit}" for limit in report["limits"]]
    return "\n".join(lines)


def list_runs(registry: InstanceRegistry) -> list[dict]:
    runs = []
    for path in sorted(registry.experiments_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        runs.append({
            "run_id": data.get("run_id", path.stem),
            "created_at": data.get("created_at"),
            "base_instance_id": data.get("base_instance_id"),
            "probes_version": data.get("probes_version"),
            "arms": data.get("arms"),
            "repetitions": data.get("repetitions"),
            "horizons_days": data.get("horizons_days"),
            "decision_mode": data.get("decision_mode", "llm"),
            "llm": data.get("llm"),
        })
    runs.sort(key=lambda r: (r["created_at"] or "", r["run_id"]))
    return runs


def get_run(registry: InstanceRegistry, run_id: str) -> dict | None:
    if "/" in run_id or "\\" in run_id or ".." in run_id:
        raise ValueError("run_id invalide")
    path = registry.experiments_dir / f"{run_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))
