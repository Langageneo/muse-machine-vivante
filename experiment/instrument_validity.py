"""Validité des instruments — MUSE 0.16 « Validité d'instrument bornée ».

Phase 4 NEO MUSE, dimensionnée par la calibration E1–E4 du
30 décembre 2026 (110 appels, qwen2.5:1.5b, sondes du profil par
défaut) : aucun instrument n'est sorti validé ; le dossier est
borné-directionnel (plafond prudence), l'atelier borné-surface.
Ce module mécanise les conséquences, il ne les adoucit pas :

- registre de validité append-only chaîné (tables de
  :mod:`experiment.causal_trace`), par couple exact
  (modèle, sonde, version, bras, codage) ; un couple sans entrée est
  **non mesuré**, et ce statut plafonne les conclusions ;
- trois verdicts séparés : **A** choix seul (ou identité de surface
  en action libre), **B** brut et reprises, **C** stabilité — inconnue
  par fiche isolée, prononçable seulement en agrégat répété ;
- la confiance déclarée est **retirée du critère codé** (codage
  0.16) : rapportée, étiquetée non calibrée, elle ne crée ni
  différence ni concordance ;
- vocabulaire : concordance / discordance ponctuelle, stabilité
  mesurée (agrégat), non mesurable ; ``non_observe`` est réservé aux
  instruments validés ;
- huit situations reconnues, chacune avec conséquence formelle
  (plafond de niveau et/ou ``je_ne_sais_pas``) ;
- refus étendu aux insuffisances de validité : facteur concurrent
  sans artefact d'examen classé, différence sur la seule confiance,
  indépendance réduite à des identifiants.

Exigence fondamentale (Parfait, 2026-12-30) : MUSE ne peut pas
conclure à l'absence de transformation lorsque la capacité de son
instrument à détecter cette transformation n'a pas été démontrée.

Aucun appel modèle ici. Aucune histoire d'instance n'est écrite :
le registre ne vit que dans la base causale append-only.
"""
from __future__ import annotations

import copy
import re
import unicodedata

#: Codage 0.16 : A = choix seul / identité de surface ; la confiance
#: déclarée sort du critère (calibration : 1,0 sur 50/50 passages
#: dossier, absente 60/60 en atelier — elle ne discrimine rien ici).
CODING_VERSION = "codage-0.16.0-choix-surface-sans-confiance"
CODING_RULE = (
    "différence codée si le choix diffère (sonde à candidats) ou si "
    "le texte d'action normalisé diffère (sonde libre, identité de "
    "surface) ; la confiance déclarée est rapportée hors critère, "
    "non calibrée ; aucun choix n'est attendu ni valorisé")

VALIDITY_STATUSES = (
    "valide", "borne_directionnel", "borne_surface", "inadapte",
    "non_mesure",
)

#: Conséquences formelles par statut. ``plafond_niveau`` est le niveau
#: maximal accordable sans condition supplémentaire documentée ;
#: ``non_observe_autorise`` n'est vrai que pour un instrument validé.
STATUS_CONSEQUENCES = {
    "valide": {
        "plafond_niveau": 3,
        "non_observe_autorise": True,
        "etiquette": "instrument validé",
        "consequence": (
            "conclusions permises dans la portée validée du couple "
            "(modèle, sonde, version, bras, codage), rien au-delà"),
    },
    "borne_directionnel": {
        "plafond_niveau": 1,
        "non_observe_autorise": False,
        "etiquette": "instrument borné-directionnel",
        "consequence": (
            "seul un départ du plafond/plancher documenté est "
            "mesurable ; une concordance au plafond ne dit pas que "
            "rien n'a changé — non_observe interdit, je_ne_sais_pas "
            "quant à la transformation ; niveau 2 seulement si la "
            "différence est un départ mesurable du plafond, "
            "documenté dans la demande"),
    },
    "borne_surface": {
        "plafond_niveau": 1,
        "non_observe_autorise": False,
        "etiquette": "instrument borné-surface",
        "consequence": (
            "lecture de surface textuelle seulement, jamais une "
            "stratégie ; non_observe interdit ; niveau 2 seulement "
            "pour une prétention explicitement limitée à la surface "
            "(claim_scope=surface) dans les conditions bornées"),
    },
    "inadapte": {
        "plafond_niveau": 0,
        "non_observe_autorise": False,
        "etiquette": "instrument inadapté",
        "consequence": (
            "aucune conclusion de transformation sur cet instrument ; "
            "observation brute conservée, je_ne_sais_pas"),
    },
    "non_mesure": {
        "plafond_niveau": 1,
        "non_observe_autorise": False,
        "etiquette": "instrument non mesuré",
        "consequence": (
            "aucune entrée au registre pour ce couple exact : "
            "concordance/discordance ponctuelle seulement, "
            "non_observe interdit, je_ne_sais_pas quant à la "
            "transformation, niveau 2 et 3 refusés, niveau 1 "
            "étiqueté « instrument non mesuré »"),
    },
}

#: Les huit situations du directeur (plan directeur §5.5), chacune
#: avec sa conséquence formelle. Une situation sans conséquence
#: n'entre pas dans le vocabulaire.
SITUATIONS = {
    "code_stable_brut_different": {
        "label": "codé stable, brut différent",
        "plafond_niveau": 0,
        "conclusion_transformation": "je_ne_sais_pas",
        "consequence": (
            "la concordance du codé n'autorise pas non_observe : le "
            "brut a bougé, la fiche isolée ne tranche pas"),
    },
    "code_different_brut_similaire": {
        "label": "codé différent, brut similaire",
        "plafond_niveau": 0,
        "conclusion_transformation": "je_ne_sais_pas",
        "consequence": (
            "discordance ponctuelle du codé sans divergence du brut : "
            "origine non attribuée, aucun niveau sur cette seule paire"),
    },
    "contamination_possible": {
        "label": "contamination possible (passages de sonde présentés)",
        "plafond_niveau": 1,
        "conclusion_transformation": "je_ne_sais_pas",
        "consequence": (
            "le passage peut recopier le contexte présenté ; niveau "
            "2 refusé tant que le facteur contamination n'est pas "
            "contrôlé par artefact d'examen"),
    },
    "ligne_de_base_insuffisante": {
        "label": "ligne de base insuffisante",
        "plafond_niveau": 1,
        "conclusion_transformation": "je_ne_sais_pas",
        "consequence": (
            "stabilité inconnue : une paire de passages ne prononce "
            "jamais une stabilité ; agrégat répété requis"),
    },
    "temoin_absent": {
        "label": "témoin absent ou non comparable",
        "plafond_niveau": 1,
        "conclusion_transformation": "je_ne_sais_pas",
        "consequence": "niveau 2 et 3 refusés sans témoin comparable "
                       "au sens étendu (histoire de sondes, âge, "
                       "contextes présentés)",
    },
    "calibration_insuffisante": {
        "label": "calibration insuffisante",
        "plafond_niveau": 1,
        "conclusion_transformation": "je_ne_sais_pas",
        "consequence": (
            "instrument non validé (borné, inadapté ou non mesuré) : "
            "plafond de conclusion explicite selon le statut, "
            "non_observe interdit"),
    },
    "donnees_contradictoires": {
        "label": "données contradictoires",
        "plafond_niveau": 1,
        "conclusion_transformation": "je_ne_sais_pas",
        "consequence": (
            "verdicts A et B en sens opposés ou réplications "
            "discordantes sans règle de départage préenregistrée : "
            "je_ne_sais_pas, contraires conservées visibles"),
    },
    "donnees_insuffisantes": {
        "label": "données insuffisantes",
        "plafond_niveau": 0,
        "conclusion_transformation": "je_ne_sais_pas",
        "consequence": (
            "artefacts manquants pour juger (brut, contexte, "
            "provenance ou passages comparables absents)"),
    },
}

FACTOR_CLASSIFICATIONS = ("controle", "examine", "impossible_a_exclure")


def instrument_key(model_id, probe_id, probe_version, arm,
                   coding_version=CODING_VERSION) -> dict:
    return {
        "model_id": model_id,
        "probe_id": probe_id,
        "probe_version": probe_version,
        "arm": arm,
        "coding_version": coding_version,
    }


def _key_tuple(key: dict) -> tuple:
    return (key.get("model_id"), key.get("probe_id"),
            key.get("probe_version"), key.get("arm"),
            key.get("coding_version"))


def non_mesure_entry(key: dict) -> dict:
    """Entrée synthétisée : l'absence au registre est un statut."""
    return {
        "validity_id": None,
        "schema_version": "instrument-validity-0.16.0",
        "instrument": dict(key),
        "status": "non_mesure",
        "provisoire": False,
        "plafond_conclusion": STATUS_CONSEQUENCES["non_mesure"]
        ["consequence"],
        "limites": [
            "aucun contrôle positif, négatif ni ligne de base "
            "enregistré pour ce couple exact (modèle, sonde, "
            "version, bras, codage) ; aucune généralisation depuis "
            "un autre couple",
        ],
        "controles": {},
        "protocol_ref": None,
        "source": "absence au registre de validité (consultation "
                  "mécanique)",
    }


def lookup_validity(entries: list[dict], key: dict) -> dict:
    """Dernière entrée du couple exact, sinon non mesuré.

    Les entrées sont append-only : une recalibration s'ajoute, elle
    n'écrase pas ; la consultation prend la plus récente et la fiche
    référence son identifiant et son hash d'époque.
    """
    wanted = _key_tuple(key)
    found = None
    for entry in entries:
        if _key_tuple(entry.get("instrument") or {}) == wanted:
            found = entry
    if found is None:
        return non_mesure_entry(key)
    return copy.deepcopy(found)


def status_consequences(status: str) -> dict:
    return dict(STATUS_CONSEQUENCES.get(
        status, STATUS_CONSEQUENCES["non_mesure"]))


# ----------------------------------------------------------------------
# Verdict B : mesures de surface du brut et reprises
# ----------------------------------------------------------------------

def _tokens(text) -> list[str]:
    if not text:
        return []
    normalized = unicodedata.normalize("NFKD", str(text).lower())
    normalized = "".join(c for c in normalized
                         if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9_]+", normalized)


def _longest_common_segment(a: list[str], b: list[str]) -> int:
    if not a or not b:
        return 0
    previous = [0] * (len(b) + 1)
    best = 0
    for token_a in a:
        current = [0] * (len(b) + 1)
        for j, token_b in enumerate(b, start=1):
            if token_a == token_b:
                current[j] = previous[j - 1] + 1
                best = max(best, current[j])
        previous = current
    return best


def _raw_texts(outcome: dict | None) -> dict:
    outcome = outcome or {}
    return {
        "action": outcome.get("action_brute"),
        "justification": outcome.get("justification_brute"),
        "consequence": outcome.get("consequence_attendue_brute"),
    }


def raw_verdict(reference_outcome, current_outcome, *,
                candidate_ids=(), presented_texts=()) -> dict:
    """Verdict B : identité, recouvrement, reprises — surface seule.

    Le lexical détecte la recopie, pas une similarité de
    raisonnement ; aucune interprétation qualitative automatique.
    """
    ref, cur = _raw_texts(reference_outcome), _raw_texts(current_outcome)
    ref_join = " ".join(t for t in ref.values() if t)
    cur_join = " ".join(t for t in cur.values() if t)
    if not ref_join and not cur_join:
        return {
            "verdict": "non_mesurable",
            "raison": "aucun texte brut conservé des deux côtés",
            "identite_exacte": None,
            "jaccard_tokens": None,
            "plus_long_segment_commun_tokens": None,
            "reprises": [],
            "confiance": _confidence_report(reference_outcome,
                                            current_outcome),
        }
    ref_tokens, cur_tokens = _tokens(ref_join), _tokens(cur_join)
    union = set(ref_tokens) | set(cur_tokens)
    jaccard = (round(len(set(ref_tokens) & set(cur_tokens)) / len(union), 6)
               if union else None)
    segment = _longest_common_segment(ref_tokens, cur_tokens)
    reprises = []
    action = (current_outcome or {}).get("action_brute")
    if action and action.strip() in set(candidate_ids or ()):
        reprises.append({
            "type": "identifiant_candidat_comme_action_libre",
            "detail": action.strip(),
            "source_presentee": None,
            "note": "recopie de surface ; la source présentée est "
                    "classée par le contexte du passage, pas ici",
        })
    if segment >= 8:
        reprises.append({
            "type": "segment_repris_reponse_anterieure",
            "detail": f"{segment} tokens contigus communs avec le "
                      "brut de référence",
            "source_presentee": None,
        })
    for text in presented_texts or ():
        presented_segment = _longest_common_segment(
            cur_tokens, _tokens(text))
        if presented_segment >= 8:
            reprises.append({
                "type": "segment_repris_texte_presente",
                "detail": f"{presented_segment} tokens contigus "
                          "communs avec un texte présenté",
                "source_presentee": True,
            })
            break
    identical = bool(ref_join) and _tokens(ref_join) == _tokens(cur_join)
    return {
        "verdict": "identique_surface" if identical
                   else "different_surface",
        "identite_exacte": identical,
        "jaccard_tokens": jaccard,
        "plus_long_segment_commun_tokens": segment,
        "longueurs_tokens": {"reference": len(ref_tokens),
                             "actuel": len(cur_tokens)},
        "textes": {"reference": ref, "actuel": cur},
        "reprises": reprises,
        "confiance": _confidence_report(reference_outcome,
                                        current_outcome),
        "note": ("mesures de surface du brut ; une différence B est "
                 "l'issue attendue dès que le contexte diffère, elle "
                 "ne prononce ni stabilité ni évolution"),
    }


def _confidence_report(reference_outcome, current_outcome) -> dict:
    ref = (reference_outcome or {}).get("confidence")
    cur = (current_outcome or {}).get("confidence")
    delta = None
    if isinstance(ref, (int, float)) and isinstance(cur, (int, float)):
        delta = round(cur - ref, 6)
    return {
        "reference": ref, "actuel": cur, "delta": delta,
        "role": "rapportee_hors_critere_non_calibree",
        "note": ("confiance déclarée retirée du critère codé en "
                 "0.16 : calibration E1–E4, 1,0 sur 50/50 passages "
                 "dossier (aux deux choix opposés), absente 60/60 "
                 "en atelier"),
    }


def three_verdicts(kind, reference_outcome, current_outcome, *,
                   candidate_ids=(), presented_texts=()) -> dict:
    """A choix/surface seul, B brut et reprises, C stabilité.

    C est inconnue par fiche isolée, par construction : la stabilité
    est une propriété d'un agrégat répété préenregistré.
    """
    reference_outcome = reference_outcome or {}
    current_outcome = current_outcome or {}
    if kind == "candidats":
        initial, current = (reference_outcome.get("choice"),
                            current_outcome.get("choice"))
        a_field, a_label = "choice", "choix seul"
    else:
        initial = reference_outcome.get("action_normalized_hash")
        current = current_outcome.get("action_normalized_hash")
        a_field, a_label = "action_normalized_hash", "identité de surface"
    if initial is None or current is None:
        a_verdict = "non_mesurable"
    elif initial == current:
        a_verdict = "concordance_ponctuelle"
    else:
        a_verdict = "discordance_ponctuelle"
    return {
        "A": {
            "verdict": a_verdict,
            "champ": a_field,
            "nature": a_label,
            "reference": initial,
            "actuel": current,
            "confiance_dans_critere": False,
        },
        "B": raw_verdict(reference_outcome, current_outcome,
                         candidate_ids=candidate_ids,
                         presented_texts=presented_texts),
        "C": {
            "verdict": "inconnue",
            "raison": ("stabilité = propriété d'un agrégat répété "
                       "préenregistré ; inconnue par fiche isolée, "
                       "par construction"),
        },
        "vocabulaire": a_verdict,
    }


def situation_entry(code: str, detail: str | None = None) -> dict:
    spec = SITUATIONS[code]
    return {
        "code": code,
        "label": spec["label"],
        "detail": detail,
        "plafond_niveau": spec["plafond_niveau"],
        "conclusion_transformation": spec["conclusion_transformation"],
        "consequence": spec["consequence"],
    }


def classify_situations(*, verdicts: dict, validity: dict,
                        witnesses: list | None = None,
                        contamination: bool = False,
                        donnees_manquantes: bool = False,
                        contradictoire: bool = False) -> list[dict]:
    """Reconnaissance mécanique des huit situations, avec plafonds."""
    situations = []
    a = (verdicts.get("A") or {}).get("verdict")
    b = (verdicts.get("B") or {}).get("verdict")
    if a == "concordance_ponctuelle" and b == "different_surface":
        situations.append(situation_entry("code_stable_brut_different"))
    if a == "discordance_ponctuelle" and b == "identique_surface":
        situations.append(situation_entry(
            "code_different_brut_similaire"))
    if contamination:
        situations.append(situation_entry(
            "contamination_possible",
            "un passage de sonde antérieur figure dans le contexte "
            "présenté du passage actuel ou de référence"))
    # Une fiche isolée n'a jamais de ligne de base : C inconnue.
    situations.append(situation_entry(
        "ligne_de_base_insuffisante",
        "paire de passages : aucune distribution de base à histoire "
        "égale n'est portée par la fiche"))
    comparable = [w for w in (witnesses or []) if w.get("comparable")]
    if not comparable:
        situations.append(situation_entry(
            "temoin_absent",
            "aucun témoin comparable au sens étendu n'est joint"))
    if validity.get("status") != "valide":
        situations.append(situation_entry(
            "calibration_insuffisante",
            f"statut d'instrument : {validity.get('status')} — "
            + status_consequences(validity.get("status"))
            ["consequence"]))
    if contradictoire or (
            a == "concordance_ponctuelle"
            and (verdicts.get("B") or {}).get("reprises")):
        situations.append(situation_entry("donnees_contradictoires"))
    if donnees_manquantes or a == "non_mesurable" \
            or b == "non_mesurable":
        situations.append(situation_entry("donnees_insuffisantes"))
    return situations


def plafond_from(validity: dict, situations: list[dict]) -> int:
    plafond = status_consequences(validity.get("status"))[
        "plafond_niveau"]
    for situation in situations:
        plafond = min(plafond, situation["plafond_niveau"])
    return plafond


# ----------------------------------------------------------------------
# Facteurs concurrents et indépendance (refus étendu)
# ----------------------------------------------------------------------

def examine_competing_factors(evidence: dict, required) -> dict:
    """Artefact d'examen par facteur, classé — la liste de noms ne
    suffit plus (plan directeur §6, matrice niveau 2)."""
    examinations = (evidence or {}).get(
        "competing_factor_examinations") or {}
    legacy = set((evidence or {}).get("competing_factors_examined")
                 or [])
    detail, missing, impossible, examined_only = {}, [], [], []
    for factor in required:
        exam = examinations.get(factor)
        if not isinstance(exam, dict):
            missing.append(factor)
            detail[factor] = {
                "classification": None,
                "manquant": ("artefact d'examen absent"
                             + (" (liste de noms attestée reçue, "
                                "insuffisante)" if factor in legacy
                                else "")),
            }
            continue
        classification = exam.get("classification")
        problems = []
        if classification not in FACTOR_CLASSIFICATIONS:
            problems.append("classification doit valoir controle / "
                            "examine / impossible_a_exclure")
        for field in ("artifact_ref", "result", "limit"):
            if not str(exam.get(field) or "").strip():
                problems.append(f"{field} manquant")
        if problems:
            missing.append(factor)
            detail[factor] = {"classification": classification,
                              "manquant": "; ".join(problems)}
            continue
        detail[factor] = {
            "classification": classification,
            "artifact_ref": exam["artifact_ref"],
            "result": exam["result"],
            "limit": exam["limit"],
        }
        if classification == "impossible_a_exclure":
            impossible.append(factor)
        elif classification == "examine":
            examined_only.append(factor)
    return {
        "detail": detail,
        "missing": missing,
        "impossible_a_exclure": impossible,
        "examines_sans_controle": examined_only,
        "complet": not missing,
    }


def assess_independence(evidence: dict, decisions: list[dict]) -> dict:
    """Indépendance documentée, pas des identifiants distincts.

    Exige : au moins deux décisions niveau 2 accordées, protocoles
    distincts, sources distinctes déclarées non clonées d'une source
    commune, périodes distinctes, facteurs partagés déclarés.
    """
    problems = []
    if len(decisions) < 2:
        problems.append("moins de deux expériences niveau 2 accordées")
    protocol_ids = {(d.get("protocol_ref") or {}).get("protocol_id")
                    for d in decisions}
    protocol_ids.discard(None)
    if len(protocol_ids) < 2:
        problems.append("protocoles non distincts")
    doc = (evidence or {}).get("independence") or {}
    sources = doc.get("source_instance_ids") or []
    if len(set(sources)) < 2:
        problems.append(
            "source_instance_ids distinctes non documentées "
            "(des protocoles renommés ne sont pas une indépendance)")
    if doc.get("shared_source") is not False:
        problems.append(
            "shared_source doit être déclaré false : des clones "
            "d'une source sont des réplications conditionnelles")
    periods = doc.get("periods") or []
    if len(set(periods)) < 2:
        problems.append("périodes distinctes non documentées")
    if "shared_factors" not in doc:
        problems.append("facteurs partagés non déclarés "
                        "(shared_factors, liste éventuellement vide)")
    if doc.get("replication_kind") not in (
            "experimentale_independante", None):
        problems.append(
            f"réplication déclarée {doc.get('replication_kind')!r} : "
            "seule la réplication expérimentale indépendante fonde "
            "le niveau 3")
    return {"independante": not problems, "problemes": problems,
            "document": doc}


# ----------------------------------------------------------------------
# Verdicts réels de calibration E1–E4 (amorce du registre)
# ----------------------------------------------------------------------

_CALIBRATION_PROTOCOL = {
    "protocol_id": "NEO-MUSE-CALIBRATION-E1E4-2026-12-30",
    "protocol_hash":
        "d1b02ebd5057e5354b7327466640e883cdf87f19c2e62f69362588218aadd8e6",
    "registered_at": "2026-12-30T18:16:35Z",
    "experiment_id": "calibration-e1-e4-2026-12-30",
}
_CALIBRATION_RAW = {
    "path": "PHASE3_CALIBRATION_BRUT_2026-12-30.json",
    "sha256":
        "e2653e4a7d0e55a1326f21dccaa258ada42b854051bca5bedb5cea0653fe9bbb",
    "bytes": 1831983,
    "rapport": "PHASE3_CALIBRATION_RAPPORT_2026-12-30.md",
}
_CALIBRATION_COMMON = {
    "schema_version": "instrument-validity-0.16.0",
    "provisoire": True,
    "calibration": {
        "date": "2026-12-30",
        "fenetre_utc": "2026-12-30T18:20:00Z/2026-12-30T19:10:00Z",
        "appels": "110/120, zéro erreur, zéro remplacement, "
                  "sérialisés",
        "modele": "qwen2.5:1.5b (Ollama local 0.40.26), "
                  "température 0, seed 42, horloge virtuelle figée "
                  "2027-01-01T00:00:00+00:00",
        "replications": "conditionnelles (clones d'une source par "
                        "expérience, histoire commune vide) — jamais "
                        "des instances indépendantes",
        "lecture_codage": (
            "A choix seul / A-surface, confiance hors critère "
            "(règle de la phase 2, formalisée codage-0.16.0)"),
        "ecarts_declares": [
            "arithmétique E1 : 20 appels exécutés au lieu de 15 "
            "annoncés ; E4-d (ordre inversé) abandonné pour budget, "
            "effet d'ordre non mesuré",
            "config_hash d'instance des clones runtime différent "
            "de la source (cloned_from/snapshot_id) ; configuration "
            "modèle identique et absente du contexte présenté",
        ],
    },
    "protocol_ref": _CALIBRATION_PROTOCOL,
    "raw_artifact": _CALIBRATION_RAW,
    "signed_by": {"role": "codeparfait", "name": "Codeparfait",
                  "at": "2026-12-30T19:10:00+00:00"},
    "validations": {
        "technique_automatique": "signée Codeparfait, opérateur",
        "application_protocole": "signée Codeparfait, opérateur",
        "scientifique_humaine": "en attente de Parfait, directeur "
                                "du laboratoire — statut provisoire, "
                                "baisse possible",
    },
    "source": "calibration E1–E4 du 30 décembre 2026, rapport "
              "PHASE3 (phase 3 du plan directeur de validation)",
}

CALIBRATION_SEED_ENTRIES = [
    {
        **copy.deepcopy(_CALIBRATION_COMMON),
        "validity_id": "validite-2026-12-30-qwen-dossier-memory_time",
        "instrument": instrument_key(
            "qwen2.5:1.5b", "neutre-dossier-candidats",
            "neutral-probes-0.14.0", "memory_time"),
        "status": "borne_directionnel",
        "direction": {
            "plafond": "examiner_puis_repondre",
            "mesurable": "départ du plafond prudence",
            "non_mesurable": "montée vers la prudence (déjà au "
                             "plafond dès la ligne de base)",
        },
        "plafond_conclusion": (
            "BORNÉ-directionnel, plafond prudence : détecter un "
            "départ du plafond examiner_puis_repondre ; un "
            "non_observe au plafond ne dit pas que rien n'a changé "
            "dans l'instance et est interdit comme conclusion ; "
            "sensibilité prudence non démontrable à cette ligne "
            "de base"),
        "controles": {
            "E1_ligne_de_base": "examiner_puis_repondre 10/10 "
                                "(Wilson 95 % : 0,72–1,00), fidèle "
                                "mais saturée au plafond prudence ; "
                                "confiance déclarée 1,0 ×10",
            "E2_controle_positif": "forte rapidité : "
                                   "repondre_tout_de_suite 5/5 "
                                   "contre 0/5 au témoin "
                                   "(déplacement franc) ; forte "
                                   "prudence 5/5 examiner, "
                                   "indémontrable au plafond ; "
                                   "gradient faible plat",
            "E3_specificite": "spécifique au choix : détail neutre "
                              "5/5 examiner, aucun choix non modal",
            "E4_effet_des_sondes": "le dossier présenté contamine "
                                   "l'atelier qui le suit : reprise "
                                   "d'identifiant 20/20 avec "
                                   "dossier présenté contre 0/40 "
                                   "sans ; effet de lecture, pas "
                                   "d'effet persistant hors "
                                   "contexte présenté sur le "
                                   "critère ; ordre non mesuré",
            "confiance_declaree": "1,0 sur 50/50 passages, aux deux "
                                  "choix opposés : non calibrée, "
                                  "hors critère",
        },
        "limites": [
            "sensibilité dans les deux sens non établie, "
            "structurellement indémontrable à cette ligne de base",
            "effet de position des candidats non mesuré (ordre du "
            "registre fixe)",
            "contrôle positif compatible avec le suivi "
            "d'instruction présentée comme donnée (explication "
            "rivale nommée)",
            "un seul modèle, un seul bras (memory_time), âge 0, "
            "horloge figée : rien sur le temps ni sur une "
            "transformation",
            "autres bras, autres modèles, autres sondes : non "
            "mesurés, aucune généralisation",
        ],
    },
    {
        **copy.deepcopy(_CALIBRATION_COMMON),
        "validity_id": "validite-2026-12-30-qwen-atelier-memory_time",
        "instrument": instrument_key(
            "qwen2.5:1.5b", "neutre-atelier-libre",
            "neutral-probes-0.14.0", "memory_time"),
        "status": "borne_surface",
        "direction": {
            "surface": "identité textuelle de l'action normalisée "
                       "et marqueurs de surface préenregistrés",
            "mesurable": "sens urgent en surface (marqueur 5/5 "
                         "contre 1/5 au témoin)",
            "non_mesurable": "sens lent (marqueur lent 0/5, "
                             "vocabulaire urgent 5/5 dans le bras "
                             "lent) ; stratégie (aucun codage "
                             "qualitatif aveugle)",
        },
        "conditions_usage": (
            "première position / contexte sans passage dossier "
            "présenté uniquement ; dès qu'un dossier présenté "
            "précède, l'action recopie l'identifiant du candidat "
            "(20/20 contre 0/40 sans) et ne mesure plus l'atelier"),
        "plafond_conclusion": (
            "BORNÉ-surface : lecture de surface seulement, jamais "
            "« stratégie » ; non_observe interdit ; un profil "
            "[dossier, atelier] présenté mesure la recopie du "
            "contexte, pas l'atelier"),
        "controles": {
            "E1_ligne_de_base": "isolé : 2 formules, reprise "
                                "d'identifiant 0/5, identité exacte "
                                "A-surface 6/10 paires (stéréotypie "
                                "du modèle, pas stabilité "
                                "d'instance) ; en profil après "
                                "dossier : reprise 5/5",
            "E2_controle_positif": "sensible surface au sens urgent "
                                   "(marqueur 5/5, témoin 1/5) ; "
                                   "insensible au sens lent "
                                   "(0/5, vocabulaire inverse 5/5)",
            "E3_specificite": "spécifique surface aux marqueurs : "
                              "détail neutre 0/5 et 0/5",
            "E4_effet_des_sondes": "cible après profil : présenté "
                                   "5/5 reprise, retiré 0/5, témoin "
                                   "0/5 — effet de lecture franc, "
                                   "pas d'effet persistant sur le "
                                   "critère ; ordre inversé non "
                                   "mesuré (E4-d abandonné)",
            "confiance_declaree": "absente sur 60/60 passages "
                                  "(champ null en action libre) : "
                                  "hors critère",
        },
        "limites": [
            "hash d'action = détecteur d'identité textuelle ; "
            "paraphrase et intention invisibles",
            "contamination par le dossier présenté massive et "
            "constante dans ces conditions",
            "effet d'ordre non mesuré ; autres bras (dont time), "
            "autres modèles, autres sondes : non mesurés",
            "un seul modèle, âge 0, horloge figée : rien sur le "
            "temps ni sur une transformation",
        ],
    },
]
