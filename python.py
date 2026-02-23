from __future__ import annotations

import argparse
import json
import math
import random
import shlex
from collections import Counter, deque
from dataclasses import dataclass, field
from pathlib import Path
from statistics import mean
from typing import Any


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def weighted_sample_without_replacement(
    items: list[str],
    weights: list[float],
    count: int,
    rng: random.Random,
) -> list[str]:
    pool = [(item, max(weight, 0.0001)) for item, weight in zip(items, weights)]
    chosen: list[str] = []

    for _ in range(min(count, len(pool))):
        total_weight = sum(weight for _, weight in pool)
        pick = rng.random() * total_weight
        cursor = 0.0

        for index, (item, weight) in enumerate(pool):
            cursor += weight
            if cursor >= pick:
                chosen.append(item)
                pool.pop(index)
                break

    return chosen


@dataclass
class Concept:
    id: str
    name: str
    domain: str
    novelty: float
    stability: float
    momentum: float
    links: set[str] = field(default_factory=set)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "domain": self.domain,
            "novelty": self.novelty,
            "stability": self.stability,
            "momentum": self.momentum,
            "links": sorted(self.links),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Concept":
        return cls(
            id=str(data["id"]),
            name=str(data["name"]),
            domain=str(data["domain"]),
            novelty=float(data["novelty"]),
            stability=float(data["stability"]),
            momentum=float(data["momentum"]),
            links=set(data.get("links", [])),
        )


@dataclass
class AgentState:
    name: str
    curiosity: float
    rigor: float
    appetite: float
    influence: float
    recent_scores: deque[float] = field(default_factory=lambda: deque(maxlen=10))
    successes: int = 0
    failures: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "curiosity": self.curiosity,
            "rigor": self.rigor,
            "appetite": self.appetite,
            "influence": self.influence,
            "recent_scores": list(self.recent_scores),
            "successes": self.successes,
            "failures": self.failures,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AgentState":
        agent = cls(
            name=str(data["name"]),
            curiosity=float(data["curiosity"]),
            rigor=float(data["rigor"]),
            appetite=float(data["appetite"]),
            influence=float(data["influence"]),
            successes=int(data.get("successes", 0)),
            failures=int(data.get("failures", 0)),
        )
        agent.recent_scores = deque((float(x) for x in data.get("recent_scores", [])), maxlen=10)
        return agent


@dataclass
class Project:
    id: str
    step: int
    creator: str
    concept_ids: list[str]
    novelty: float
    coherence: float
    trend: float
    risk: float
    score: float
    success: bool
    summary: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "step": self.step,
            "creator": self.creator,
            "concept_ids": self.concept_ids,
            "novelty": self.novelty,
            "coherence": self.coherence,
            "trend": self.trend,
            "risk": self.risk,
            "score": self.score,
            "success": self.success,
            "summary": self.summary,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Project":
        return cls(
            id=str(data["id"]),
            step=int(data["step"]),
            creator=str(data["creator"]),
            concept_ids=[str(x) for x in data["concept_ids"]],
            novelty=float(data["novelty"]),
            coherence=float(data["coherence"]),
            trend=float(data["trend"]),
            risk=float(data["risk"]),
            score=float(data["score"]),
            success=bool(data["success"]),
            summary=str(data["summary"]),
        )


@dataclass
class Event:
    step: int
    kind: str
    note: str
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "kind": self.kind,
            "note": self.note,
            "data": self.data,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Event":
        return cls(
            step=int(data["step"]),
            kind=str(data["kind"]),
            note=str(data["note"]),
            data=dict(data.get("data", {})),
        )


class InventionLab:
    DOMAINS: dict[str, list[str]] = {
        "ai": ["Neural Fabric", "Edge Cognition", "Agent Swarms", "Memory Weaving"],
        "bio": ["Cell Compiler", "Microbiome Lens", "Adaptive Tissue", "Genome Sketch"],
        "energy": ["Grid Chorus", "Thermal Battery", "Fusion Loop", "Kinetic Membrane"],
        "civic": ["Policy Sandbox", "Trust Ledger", "Urban Flow", "Public Signal"],
        "art": ["Generative Stage", "Haptic Poetry", "Ambient Narrative", "Code Calligraphy"],
        "finance": ["Risk Morphing", "Liquidity Mesh", "Impact Market", "Reciprocity Index"],
    }

    AGENT_ARCHETYPES: list[tuple[str, float, float, float, float]] = [
        ("Astra", 0.88, 0.42, 0.79, 0.55),
        ("Boreal", 0.46, 0.86, 0.33, 0.67),
        ("Cipher", 0.72, 0.63, 0.58, 0.61),
        ("Delta", 0.58, 0.55, 0.74, 0.52),
        ("Echo", 0.67, 0.49, 0.64, 0.78),
    ]

    FORMS = ["protocol", "interface", "engine", "mesh", "constellation", "framework", "lab"]
    MOODS = ["silent", "kinetic", "adaptive", "orbital", "fractal", "symmetric", "radical"]

    def __init__(self, rng: random.Random | None = None) -> None:
        self.rng = rng or random.Random()
        self.step = 0
        self.concepts: dict[str, Concept] = {}
        self.agents: dict[str, AgentState] = {}
        self.projects: list[Project] = []
        self.events: deque[Event] = deque(maxlen=200)
        self.market: dict[str, float] = {}
        self.domain_phase: dict[str, float] = {}
        self.volatility = 0.12
        self._next_concept_id = 1
        self._next_project_id = 1

    @classmethod
    def create(cls, seed: int | None = None) -> "InventionLab":
        rng = random.Random(seed)
        lab = cls(rng=rng)

        for domain, names in cls.DOMAINS.items():
            for name in names:
                lab._add_concept(
                    name=name,
                    domain=domain,
                    novelty=rng.uniform(0.35, 0.95),
                    stability=rng.uniform(0.20, 0.80),
                    momentum=rng.uniform(0.10, 0.70),
                )

            lab.market[domain] = rng.uniform(0.25, 0.75)
            lab.domain_phase[domain] = rng.uniform(0.0, math.tau)

        all_ids = list(lab.concepts.keys())
        for concept_id in all_ids:
            options = [cid for cid in all_ids if cid != concept_id]
            degree = rng.randint(2, 4)
            for target in rng.sample(options, k=min(degree, len(options))):
                lab.concepts[concept_id].links.add(target)
                lab.concepts[target].links.add(concept_id)

        def jitter(value: float, span: float = 0.08) -> float:
            return clamp(value + rng.uniform(-span, span), 0.05, 0.95)

        for name, curiosity, rigor, appetite, influence in cls.AGENT_ARCHETYPES:
            lab.agents[name] = AgentState(
                name=name,
                curiosity=jitter(curiosity),
                rigor=jitter(rigor),
                appetite=jitter(appetite),
                influence=jitter(influence),
            )

        lab.record_event(
            kind="boot",
            note="Innovation ecosystem initialized.",
            concepts=len(lab.concepts),
            agents=len(lab.agents),
        )
        return lab

    def _new_concept_id(self) -> str:
        value = f"C{self._next_concept_id:03d}"
        self._next_concept_id += 1
        return value

    def _new_project_id(self) -> str:
        value = f"P{self._next_project_id:04d}"
        self._next_project_id += 1
        return value

    def _add_concept(
        self,
        name: str,
        domain: str,
        novelty: float,
        stability: float,
        momentum: float,
        links: set[str] | None = None,
        concept_id: str | None = None,
    ) -> str:
        concept_key = concept_id or self._new_concept_id()
        self.concepts[concept_key] = Concept(
            id=concept_key,
            name=name,
            domain=domain,
            novelty=clamp(novelty, 0.0, 1.0),
            stability=clamp(stability, 0.0, 1.0),
            momentum=clamp(momentum, 0.0, 1.0),
            links=set(links or []),
        )

        self.market.setdefault(domain, self.rng.uniform(0.2, 0.8))
        self.domain_phase.setdefault(domain, self.rng.uniform(0.0, math.tau))
        return concept_key

    def record_event(self, kind: str, note: str, **data: Any) -> None:
        self.events.append(Event(step=self.step, kind=kind, note=note, data=data))

    def _concept_affinity(self, agent: AgentState, concept: Concept) -> float:
        exploration = agent.curiosity * concept.novelty + (1.0 - agent.curiosity) * concept.stability
        timing = 0.7 * concept.momentum + 0.3 * self.market.get(concept.domain, 0.5)
        anti_mainstream = 1.0 - concept.stability * 0.45
        noise = self.rng.uniform(0.0, 0.08)
        return max(0.01, exploration * 0.45 + timing * 0.35 + anti_mainstream * 0.20 + noise)

    def choose_concepts(self, agent: AgentState) -> list[str]:
        concept_ids = list(self.concepts.keys())
        count = 2 + (1 if self.rng.random() < agent.appetite else 0)
        count += 1 if self.rng.random() < agent.curiosity * 0.35 else 0
        count = min(count, len(concept_ids))

        weights = [self._concept_affinity(agent, self.concepts[cid]) for cid in concept_ids]
        return weighted_sample_without_replacement(concept_ids, weights, count, self.rng)

    def _compatibility(self, left: Concept, right: Concept) -> float:
        same_domain = 0.18 if left.domain == right.domain else 0.0
        linked = 0.35 if right.id in left.links or left.id in right.links else -0.05
        novelty_alignment = 1.0 - abs(left.novelty - right.novelty)
        stability_alignment = 1.0 - abs(left.stability - right.stability)
        score = 0.30 * novelty_alignment + 0.25 * stability_alignment + same_domain + linked
        return clamp(score, 0.0, 1.0)

    def _project_label(self, concepts: list[Concept], score: float, disruption: float) -> str:
        left = concepts[0].name.split()[0]
        right = concepts[-1].name.split()[0]
        mood = "radical" if score > 0.80 else "adaptive" if disruption > 0.25 else self.rng.choice(self.MOODS)
        form = self.rng.choice(self.FORMS)
        return f"{mood.title()} {left}-{right} {form}"

    def _evaluate_project(self, agent: AgentState, concept_ids: list[str]) -> tuple[float, float, float, float, float, bool, str]:
        concepts = [self.concepts[cid] for cid in concept_ids]
        novelty = mean(c.novelty for c in concepts)
        trend = mean(self.market.get(c.domain, 0.5) for c in concepts)

        if len(concepts) > 1:
            pair_scores: list[float] = []
            for i in range(len(concepts)):
                for j in range(i + 1, len(concepts)):
                    pair_scores.append(self._compatibility(concepts[i], concepts[j]))
            coherence = mean(pair_scores)
        else:
            coherence = 0.5

        risk = clamp(
            (1.0 - coherence) * 0.52 + novelty * 0.28 + agent.appetite * 0.22 - agent.rigor * 0.25,
            0.0,
            1.0,
        )

        disruption = max(0.0, novelty - coherence)
        baseline = 0.38 * novelty + 0.34 * coherence + 0.28 * trend
        upside = disruption * risk * self.rng.uniform(0.0, 0.45)
        shock = self.rng.gauss(0.0, self.volatility)
        score = clamp(baseline + upside + shock - risk * 0.18 + agent.influence * 0.05, 0.0, 1.0)

        success_chance = sigmoid((score - 0.58) * 11.0 + (agent.rigor - 0.5) * 1.2)
        success = self.rng.random() < success_chance
        summary = self._project_label(concepts, score, disruption)
        return novelty, coherence, trend, risk, score, success, summary

    def _update_agent(self, agent: AgentState, score: float, success: bool) -> None:
        agent.recent_scores.append(score)
        if success:
            agent.successes += 1
        else:
            agent.failures += 1

        if len(agent.recent_scores) < 4:
            return

        recent_avg = mean(agent.recent_scores)
        trend_shift = (recent_avg - 0.55) * 0.05
        agent.curiosity = clamp(agent.curiosity + trend_shift, 0.05, 0.95)

        if success:
            agent.appetite = clamp(agent.appetite + 0.020, 0.05, 0.95)
            agent.influence = clamp(agent.influence + 0.015, 0.05, 0.99)
            agent.rigor = clamp(agent.rigor - 0.005, 0.05, 0.95)
        else:
            agent.rigor = clamp(agent.rigor + 0.018, 0.05, 0.95)
            agent.appetite = clamp(agent.appetite - 0.015, 0.05, 0.95)

    def _apply_concept_feedback(self, project: Project, agent: AgentState) -> None:
        involved = set(project.concept_ids)

        for concept_id in involved:
            concept = self.concepts[concept_id]
            if project.success:
                concept.momentum = clamp(concept.momentum + 0.05 * agent.influence, 0.0, 1.0)
                concept.stability = clamp(concept.stability + 0.02 * agent.rigor, 0.0, 1.0)
                concept.novelty = clamp(concept.novelty - (0.01 + 0.015 * concept.stability), 0.0, 1.0)
            else:
                concept.momentum = clamp(concept.momentum - 0.03, 0.0, 1.0)
                concept.novelty = clamp(concept.novelty + 0.015 * agent.curiosity, 0.0, 1.0)
                concept.stability = clamp(concept.stability - 0.01, 0.0, 1.0)

        for concept_id, concept in self.concepts.items():
            if concept_id not in involved:
                concept.momentum = clamp(concept.momentum * 0.995 + self.rng.uniform(-0.004, 0.004), 0.0, 1.0)

    def _maybe_spawn_hybrid(self, project: Project) -> None:
        if not project.success or project.score < 0.82:
            return
        if len(project.concept_ids) < 2 or self.rng.random() > 0.28:
            return

        parent_ids = self.rng.sample(project.concept_ids, k=2)
        first = self.concepts[parent_ids[0]]
        second = self.concepts[parent_ids[1]]

        new_name = f"{first.name.split()[0]}/{second.name.split()[0]} Mesh"
        if any(existing.name == new_name for existing in self.concepts.values()):
            return

        if first.domain == second.domain:
            new_domain = first.domain
        else:
            new_domain = f"{first.domain}-{second.domain}"

        new_id = self._add_concept(
            name=new_name,
            domain=new_domain,
            novelty=mean([first.novelty, second.novelty]) + 0.12,
            stability=mean([first.stability, second.stability]) - 0.08,
            momentum=mean([first.momentum, second.momentum]) + 0.05,
            links=set(parent_ids),
        )

        for parent_id in parent_ids:
            self.concepts[parent_id].links.add(new_id)

        self.record_event(
            kind="hybrid",
            note=f"New concept spawned: {new_name}",
            concept_id=new_id,
            parents=parent_ids,
        )

    def _update_market(self) -> None:
        by_domain: dict[str, list[Concept]] = {}
        for concept in self.concepts.values():
            by_domain.setdefault(concept.domain, []).append(concept)

        for domain, concepts in by_domain.items():
            previous = self.market.get(domain, 0.5)
            domain_momentum = mean(c.momentum for c in concepts)
            phase = self.domain_phase.setdefault(domain, self.rng.uniform(0.0, math.tau))
            wave = 0.5 + 0.32 * math.sin(self.step / 3.9 + phase)
            noise = self.rng.gauss(0.0, self.volatility * 0.5)
            self.market[domain] = clamp(
                previous * 0.45 + wave * 0.30 + domain_momentum * 0.20 + noise,
                0.0,
                1.0,
            )

        if self.projects:
            recent_scores = [project.score for project in self.projects[-20:]]
            spread = max(recent_scores) - min(recent_scores) if len(recent_scores) > 1 else 0.0
            self.volatility = clamp(0.06 + spread * 0.22, 0.05, 0.28)

    def _slow_drift(self) -> None:
        for concept in self.concepts.values():
            concept.novelty = clamp(concept.novelty * 0.998 + self.rng.uniform(-0.003, 0.003), 0.0, 1.0)
            concept.stability = clamp(concept.stability * 0.999 + (0.5 - concept.novelty) * 0.001, 0.0, 1.0)

    def tick(self) -> list[Project]:
        self.step += 1
        generated: list[Project] = []

        agent_names = list(self.agents.keys())
        self.rng.shuffle(agent_names)

        for name in agent_names:
            agent = self.agents[name]
            activation = 0.78 + agent.curiosity * 0.2
            if self.rng.random() > activation:
                continue

            concept_ids = self.choose_concepts(agent)
            novelty, coherence, trend, risk, score, success, summary = self._evaluate_project(agent, concept_ids)

            project = Project(
                id=self._new_project_id(),
                step=self.step,
                creator=agent.name,
                concept_ids=concept_ids,
                novelty=novelty,
                coherence=coherence,
                trend=trend,
                risk=risk,
                score=score,
                success=success,
                summary=summary,
            )
            self.projects.append(project)
            generated.append(project)

            self._update_agent(agent, score, success)
            self._apply_concept_feedback(project, agent)
            self._maybe_spawn_hybrid(project)

            if project.success and project.score > 0.75:
                self.record_event(
                    kind="breakthrough",
                    note=f"{project.creator} launched {project.summary}",
                    project_id=project.id,
                    score=round(project.score, 3),
                )

        self._update_market()
        self._slow_drift()

        if self.step % 10 == 0:
            self.record_event(kind="pulse", note="Market pulse recalibrated.", volatility=round(self.volatility, 3))

        return generated

    def run(self, steps: int) -> list[Project]:
        output: list[Project] = []
        for _ in range(max(steps, 0)):
            output.extend(self.tick())
        return output

    def top_projects(self, count: int = 5) -> list[Project]:
        return sorted(self.projects, key=lambda project: project.score, reverse=True)[: max(1, count)]

    def status_report(self) -> str:
        recent = self.projects[-12:]
        if recent:
            recent_avg = mean(project.score for project in recent)
            recent_success = sum(1 for project in recent if project.success) / len(recent)
        else:
            recent_avg = 0.0
            recent_success = 0.0

        top_domains = sorted(self.market.items(), key=lambda item: item[1], reverse=True)[:3]
        domain_text = ", ".join(f"{domain}:{value:.2f}" for domain, value in top_domains)

        return "\n".join(
            [
                f"Step: {self.step}",
                f"Concepts: {len(self.concepts)} | Agents: {len(self.agents)} | Projects: {len(self.projects)}",
                f"Recent avg score: {recent_avg:.2f} | Recent success rate: {recent_success:.0%}",
                f"Volatility: {self.volatility:.2f} | Market leaders: {domain_text}",
            ]
        )

    def top_projects_report(self, count: int = 5) -> str:
        lines = [f"Top {max(1, count)} projects:"]
        for project in self.top_projects(count):
            concept_names = [self.concepts[cid].name for cid in project.concept_ids if cid in self.concepts]
            lines.append(
                f"- {project.id} step {project.step} | {project.summary} | "
                f"score={project.score:.2f} risk={project.risk:.2f} | "
                f"{project.creator} | concepts: {', '.join(concept_names)}"
            )
        return "\n".join(lines)

    def agent_report(self) -> str:
        lines = ["Agents:"]
        ordered = sorted(self.agents.values(), key=lambda agent: agent.influence, reverse=True)

        for agent in ordered:
            total = agent.successes + agent.failures
            success_rate = (agent.successes / total) if total else 0.0
            lines.append(
                f"- {agent.name}: C={agent.curiosity:.2f} R={agent.rigor:.2f} "
                f"A={agent.appetite:.2f} I={agent.influence:.2f} "
                f"success={success_rate:.0%} ({agent.successes}/{total})"
            )

        return "\n".join(lines)

    def concept_report(self, count: int = 12) -> str:
        lines = [f"Top {max(1, count)} concepts by momentum/novelty:"]
        ranked = sorted(
            self.concepts.values(),
            key=lambda concept: concept.momentum * 0.60 + concept.novelty * 0.40,
            reverse=True,
        )[: max(1, count)]

        for concept in ranked:
            lines.append(
                f"- {concept.id} {concept.name} [{concept.domain}] "
                f"N={concept.novelty:.2f} S={concept.stability:.2f} M={concept.momentum:.2f}"
            )

        return "\n".join(lines)

    def event_report(self, count: int = 8) -> str:
        lines = [f"Recent {max(1, count)} events:"]
        for event in list(self.events)[-max(1, count) :]:
            lines.append(f"- step {event.step} [{event.kind}] {event.note}")
        return "\n".join(lines)

    def render_concept_map(self, limit: int = 10) -> str:
        ranked = sorted(self.concepts.values(), key=lambda concept: concept.momentum, reverse=True)[: max(1, limit)]
        chosen_ids = {concept.id for concept in ranked}

        lines = ["Concept map (high-momentum slice):"]
        for concept in ranked:
            visible_links = [self.concepts[cid].name for cid in concept.links if cid in chosen_ids][:3]
            edges = ", ".join(visible_links) if visible_links else "none"
            lines.append(
                f"- {concept.name:<24} [{concept.domain:<10}] "
                f"N={concept.novelty:.2f} M={concept.momentum:.2f} -> {edges}"
            )
        return "\n".join(lines)

    def story_report(self) -> str:
        if not self.projects:
            return "No story yet. Run `tick 5` or use --auto 5 first."

        best = self.top_projects(1)[0]
        involved_domains = Counter(
            self.concepts[cid].domain for project in self.projects[-30:] for cid in project.concept_ids if cid in self.concepts
        )
        trending_domain, domain_count = involved_domains.most_common(1)[0]
        top_agent = max(self.agents.values(), key=lambda agent: agent.influence)

        lines = [
            "Narrative snapshot:",
            f"- By step {self.step}, the ecosystem shifted toward `{trending_domain}` ({domain_count} recent concept uses).",
            f"- Most influential agent: {top_agent.name} (influence {top_agent.influence:.2f}).",
            f"- Flagship project: {best.summary} by {best.creator} at step {best.step} (score {best.score:.2f}).",
            "- The system rewards weird crossovers: high disruption can outperform safe coherence when timing is right.",
        ]
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {
            "step": self.step,
            "concepts": [concept.to_dict() for concept in self.concepts.values()],
            "agents": [agent.to_dict() for agent in self.agents.values()],
            "projects": [project.to_dict() for project in self.projects],
            "events": [event.to_dict() for event in self.events],
            "market": self.market,
            "domain_phase": self.domain_phase,
            "volatility": self.volatility,
            "next_ids": {
                "concept": self._next_concept_id,
                "project": self._next_project_id,
            },
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], seed: int | None = None) -> "InventionLab":
        lab = cls(rng=random.Random(seed))
        lab.step = int(data.get("step", 0))

        for concept_data in data.get("concepts", []):
            concept = Concept.from_dict(concept_data)
            lab.concepts[concept.id] = concept

        for agent_data in data.get("agents", []):
            agent = AgentState.from_dict(agent_data)
            lab.agents[agent.name] = agent

        for project_data in data.get("projects", []):
            lab.projects.append(Project.from_dict(project_data))

        for event_data in data.get("events", []):
            lab.events.append(Event.from_dict(event_data))

        lab.market = {str(domain): float(value) for domain, value in data.get("market", {}).items()}
        lab.domain_phase = {str(domain): float(value) for domain, value in data.get("domain_phase", {}).items()}
        lab.volatility = float(data.get("volatility", 0.12))

        next_ids = data.get("next_ids", {})
        lab._next_concept_id = int(next_ids.get("concept", len(lab.concepts) + 1))
        lab._next_project_id = int(next_ids.get("project", len(lab.projects) + 1))

        for concept in lab.concepts.values():
            lab.market.setdefault(concept.domain, lab.rng.uniform(0.2, 0.8))
            lab.domain_phase.setdefault(concept.domain, lab.rng.uniform(0.0, math.tau))

        return lab

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path, seed: int | None = None) -> "InventionLab":
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
        return cls.from_dict(data, seed=seed)


HELP_TEXT = """
Commands:
  help                     Show this help
  tick [n]                 Advance simulation by n steps (default 1)
  status                   Show high-level metrics
  top [n]                  Show top-scoring projects
  agents                   Show all agent stats
  concepts [n]             Show strongest concepts
  map [n]                  Render concept-network slice
  events [n]               Show recent events
  story                    Print narrative summary
  save [path]              Save state to JSON (default: lab_state.json)
  load [path]              Load state from JSON (default: lab_state.json)
  quit                     Exit
""".strip()


def parse_positive_int(raw: str, default: int) -> int:
    try:
        value = int(raw)
    except ValueError:
        return default
    return max(1, value)


def run_repl(lab: InventionLab) -> InventionLab:
    print("HoloForge Lab: self-evolving invention simulator")
    print("Type `help` for commands.")

    while True:
        try:
            raw = input("lab> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not raw:
            continue

        parts = shlex.split(raw)
        command = parts[0].lower()
        args = parts[1:]

        if command in {"quit", "exit", "q"}:
            break

        if command in {"help", "h", "?"}:
            print(HELP_TEXT)
            continue

        if command == "tick":
            count = parse_positive_int(args[0], 1) if args else 1
            generated = lab.run(count)
            if generated:
                best = max(generated, key=lambda project: project.score)
                success_count = sum(1 for project in generated if project.success)
                print(f"Advanced {count} step(s): {len(generated)} projects, {success_count} successes.")
                print(f"Best this round: {best.summary} by {best.creator} (score {best.score:.2f})")
            else:
                print(f"Advanced {count} step(s). No projects generated.")
            continue

        if command == "status":
            print(lab.status_report())
            continue

        if command == "top":
            count = parse_positive_int(args[0], 5) if args else 5
            print(lab.top_projects_report(count))
            continue

        if command == "agents":
            print(lab.agent_report())
            continue

        if command == "concepts":
            count = parse_positive_int(args[0], 12) if args else 12
            print(lab.concept_report(count))
            continue

        if command == "map":
            count = parse_positive_int(args[0], 10) if args else 10
            print(lab.render_concept_map(count))
            continue

        if command == "events":
            count = parse_positive_int(args[0], 8) if args else 8
            print(lab.event_report(count))
            continue

        if command == "story":
            print(lab.story_report())
            continue

        if command == "save":
            path = Path(args[0]) if args else Path("lab_state.json")
            lab.save(path)
            print(f"Saved to {path}")
            continue

        if command == "load":
            path = Path(args[0]) if args else Path("lab_state.json")
            if not path.exists():
                print(f"File not found: {path}")
                continue
            lab = InventionLab.load(path)
            print(f"Loaded {path}")
            continue

        print("Unknown command. Type `help`.")

    return lab


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="HoloForge: self-evolving invention simulator")
    parser.add_argument("--seed", type=int, default=None, help="Deterministic random seed.")
    parser.add_argument("--auto", type=int, default=0, help="Run N steps and print reports.")
    parser.add_argument("--load", type=Path, default=None, help="Load simulation state from JSON.")
    parser.add_argument("--save", type=Path, default=None, help="Save simulation state to JSON.")
    parser.add_argument("--top", type=int, default=5, help="Top projects to print in auto mode.")
    parser.add_argument("--story", action="store_true", help="Include story snapshot in auto mode.")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.load and args.load.exists():
        lab = InventionLab.load(args.load, seed=args.seed)
    else:
        lab = InventionLab.create(seed=args.seed)

    if args.auto > 0:
        lab.run(args.auto)
        print(lab.status_report())
        print()
        print(lab.top_projects_report(max(1, args.top)))
        print()
        print(lab.event_report(8))
        if args.story:
            print()
            print(lab.story_report())
    else:
        lab = run_repl(lab)

    if args.save:
        lab.save(args.save)
        print(f"State saved to {args.save}")


if __name__ == "__main__":
    main()