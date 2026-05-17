import mermaid from 'mermaid';
import { useEffect, useRef, useState } from 'react';
import { api } from '../lib/api';
import type { ArchitectureResponse } from '../types/api';

const FLOW_STEPS = [
  {
    title: 'Collect Signals',
    body: 'Extract resume signals + external profile stats (GitHub, LinkedIn, LeetCode).',
  },
  {
    title: 'Verification Context',
    body: 'Build verification confidence and flags before agent scoring starts.',
  },
  {
    title: 'A-Player Scoring',
    body: 'Compute weighted dimensions and pass evidence + verification to the A-Player agent.',
  },
  {
    title: 'LLM Verdict',
    body: 'Agent returns final score, verdict, rationale, risks, and next steps.',
  },
  {
    title: 'Shortlist Decision',
    body: 'Apply shortlist + verification gate; rank ties by trajectory, impact, then technical.',
  },
];

const COMPARE_FLOW_STEPS = [
  {
    title: 'Select Candidates',
    body: 'User picks two or more candidates in the compare panel for the same role.',
  },
  {
    title: 'Gather Context',
    body: 'Backend loads latest analysis run, verification, skill checks, and compact external signals.',
  },
  {
    title: 'Build Compare Prompt',
    body: 'System prompt + role context + candidate evidence + recent chat turns are composed.',
  },
  {
    title: 'Provider Chain',
    body: 'Try APlayer first, then OpenAI/Bedrock fallback, then deterministic summary if all unavailable.',
  },
  {
    title: 'Return Answer',
    body: 'Assistant responds with ranked, evidence-grounded comparison tied to the user question.',
  },
];

const PRESENTATION_SLIDES = [
  {
    title: 'A-Player Agent Orchestration',
    subtitle: 'GrabHack-inspired Architecture',
    bullets: [
      'End-to-end analysis and comparison architecture presented directly inside the app.',
      'Single experience for analysis + candidate comparison inside one platform.',
      'Evidence-first decisioning: resume parsing, role scorecard, verification, and explainable verdicts.',
    ],
  },
  {
    title: 'Analysis Pipeline',
    subtitle: 'Candidate vetting orchestration',
    bullets: [
      'Collect profile signals from resume + external sources (GitHub, LinkedIn, LeetCode).',
      'Build verification confidence and risk flags before final verdict generation.',
      'Run A-Player scoring with weighted dimensions and source-grounded evidence.',
      'Return final score, verdict, rationale, risks, next steps, and shortlist status.',
    ],
  },
  {
    title: 'Comparison Pipeline',
    subtitle: 'Role-scoped multi-candidate reasoning',
    bullets: [
      'User selects candidates for the same role and asks targeted comparison questions.',
      'Backend composes compact context: analysis, verification, skill checks, and external signals.',
      'Provider chain: APlayer first, OpenAI/Bedrock fallback, deterministic fallback last.',
      'Assistant returns ranked, evidence-grounded answers tied to the exact user prompt.',
    ],
  },
  {
    title: 'Decision Logic & Guardrails',
    subtitle: 'Safe and consistent outcomes',
    bullets: [
      'Shortlisting uses explicit gates and tie-break ranking by trajectory, impact, then technical.',
      'Low verification confidence enforces shortlist blocking and lowers confidence in outcomes.',
      'Guardrails restrict unsupported claims and keep outputs audit-friendly for recruiters.',
    ],
  },
  {
    title: 'Why This Wins',
    subtitle: 'Recruiter speed + trust',
    bullets: [
      'Fast candidate triage with transparent reasoning and reusable verdict artifacts.',
      'Role-aligned comparison chat for final decision support across shortlisted profiles.',
      'Presentation-ready architecture tab for demos without switching tools.',
    ],
  },
];

const COMPARE_PROMPT_EXAMPLES = [
  'Who is best for this role and why?',
  'Rank by verification confidence + delivery impact.',
  'Who has the strongest trajectory for 12-month scale?',
];

const DECISION_GATES = [
  {
    title: 'Score Gate',
    text: 'Final score must clear the shortlist threshold for the role.',
  },
  {
    title: 'Verification Gate',
    text: 'Low verification confidence blocks shortlist to prevent risky recommendations.',
  },
  {
    title: 'Tie-Break Logic',
    text: 'If scores tie: Trajectory > Impact > Technical understanding.',
  },
];

export function ArchitectureView() {
  const [architecture, setArchitecture] = useState<ArchitectureResponse | null>(null);
  const [error, setError] = useState('');
  const [slideIndex, setSlideIndex] = useState(0);
  const slideDiagramRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    api
      .architecture()
      .then(setArchitecture)
      .catch((err) => setError(err instanceof Error ? err.message : 'Could not load architecture.'));
  }, []);

  useEffect(() => {
    if (!architecture || !slideDiagramRef.current || slideIndex !== 1) return;
    mermaid.initialize({
      startOnLoad: false,
      theme: 'dark',
      securityLevel: 'strict',
      themeVariables: {
        primaryColor: '#111412',
        primaryTextColor: '#f4f5f1',
        primaryBorderColor: '#00B14F',
        lineColor: '#4f8ef7',
        secondaryColor: '#1f2521',
        tertiaryColor: '#2b2010'
      }
    });
    const id = `architecture-slide-${Date.now()}`;
    mermaid
      .render(id, architecture.mermaid)
      .then(({ svg }) => {
        if (slideDiagramRef.current) slideDiagramRef.current.innerHTML = svg;
      })
      .catch(() => {
        if (slideDiagramRef.current) {
          slideDiagramRef.current.textContent = architecture.mermaid;
        }
      });
  }, [architecture, slideIndex]);

  if (error) {
    return <section className="panel p-4 text-sm text-red-200">{error}</section>;
  }

  const activeSlide = PRESENTATION_SLIDES[slideIndex];

  const goPrev = () => {
    setSlideIndex((prev) => (prev === 0 ? PRESENTATION_SLIDES.length - 1 : prev - 1));
  };

  const goNext = () => {
    setSlideIndex((prev) => (prev === PRESENTATION_SLIDES.length - 1 ? 0 : prev + 1));
  };

  return (
    <div className="arch-root">
      <div>
      <section className="panel arch-panel-main p-4">
        <div className="arch-flow-card mt-4 rounded-md border border-white/10 p-4">
          <div className="flex items-center justify-between gap-3">
            <p className="font-mono text-[11px] uppercase tracking-[0.22em] text-zinc-400">
              Presentation mode
            </p>
            <span className="font-mono text-[11px] uppercase tracking-[0.18em] text-zinc-400">
              Slide {slideIndex + 1}/{PRESENTATION_SLIDES.length}
            </span>
          </div>

          <article className="ap-present ap-present-fixed mt-3">
            {slideIndex === 0 ? (
              <div className="ap-cover-image-wrap">
                <img
                  src="/presentation/slide-1-cover.png"
                  alt="GrabHack 2.0 Team Syndicate cover"
                  className="ap-cover-image"
                />
              </div>
            ) : (
              <>
                <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-zinc-500">
                  {activeSlide.subtitle}
                </p>
                <h3 className="mt-2 text-lg font-semibold text-zinc-50">{activeSlide.title}</h3>
                {slideIndex === 1 ? (
                  <div className="ap-deck-shell mt-3">
                    <div className="ap-ribbon-row">
                      <span className="ap-ribbon">Evidence-grounded</span>
                      <span className="ap-ribbon">Verification-aware</span>
                      <span className="ap-ribbon">Explainable verdicts</span>
                    </div>
                    <p className="ap-lead-text">
                      Architecture, analysis flow, and comparison flow below are presented as one connected system.
                    </p>
                  </div>
                ) : null}

                {slideIndex === 2 ? (
                  <div className="ap-deck-shell mt-3">
                    <div className="ap-stage-grid">
                      {COMPARE_FLOW_STEPS.map((step, idx) => (
                        <div key={`compare-stage-${step.title}`} className="ap-stage-card">
                          <p className="ap-stage-index">0{idx + 1}</p>
                          <h4 className="ap-stage-title">{step.title}</h4>
                          <p className="ap-stage-body">{step.body}</p>
                        </div>
                      ))}
                    </div>
                    <div className="ap-bubble-zone">
                      {COMPARE_PROMPT_EXAMPLES.map((prompt) => (
                        <div key={prompt} className="ap-prompt-bubble">
                          {prompt}
                        </div>
                      ))}
                    </div>
                  </div>
                ) : null}

                {slideIndex === 3 ? (
                  <div className="ap-deck-shell mt-3">
                    <div className="ap-gate-grid">
                      {DECISION_GATES.map((gate) => (
                        <div key={gate.title} className="ap-gate-card">
                          <h4>{gate.title}</h4>
                          <p>{gate.text}</p>
                        </div>
                      ))}
                    </div>
                    <div className="ap-risk-strip">
                      <div>
                        <p className="ap-risk-kicker">Risk posture</p>
                        <p className="ap-risk-main">Low verification leads to shortlist blocked</p>
                      </div>
                      <span className="ap-risk-tag">Safety-first decision policy</span>
                    </div>
                  </div>
                ) : null}

                {slideIndex === 4 ? (
                  <div className="ap-deck-shell mt-3">
                    <div className="ap-metric-grid">
                      <div className="ap-metric-card">
                        <p className="ap-metric-value">1 tab</p>
                        <p className="ap-metric-label">Full presentation + demo flow</p>
                      </div>
                      <div className="ap-metric-card">
                        <p className="ap-metric-value">2 pipelines</p>
                        <p className="ap-metric-label">Analysis and comparison, both explainable</p>
                      </div>
                      <div className="ap-metric-card">
                        <p className="ap-metric-value">Trust-first</p>
                        <p className="ap-metric-label">Verification-aware outcomes for recruiters</p>
                      </div>
                    </div>
                    <div className="ap-closing-banner">
                      Recruiter speed + transparent evidence + reusable verdict artifacts.
                    </div>
                  </div>
                ) : null}
              </>
            )}

            {slideIndex === 1 ? (
              <div className="mt-4 space-y-3">
                <div
                  ref={slideDiagramRef}
                  className="arch-mermaid overflow-x-auto rounded-md border border-white/10 p-3"
                />

                <div className="rounded-md border border-white/10 bg-black/25 p-3">
                  <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-zinc-500">
                    Analysis flow animation
                  </p>
                  <div className="ap-flow subtle-scrollbar mt-2">
                    <div className="ap-flow-row">
                      {FLOW_STEPS.map((step, index) => (
                        <div key={`slide-analysis-${step.title}`} className="ap-flow-item">
                          <article className="ap-flow-step" style={{ animationDelay: `${index * 110}ms` }}>
                            <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-zinc-500">
                              Step {index + 1}
                            </p>
                            <h3 className="mt-1 text-sm font-semibold text-zinc-100">{step.title}</h3>
                            <p className="mt-2 text-xs leading-5 text-zinc-400">{step.body}</p>
                          </article>
                          {index < FLOW_STEPS.length - 1 ? (
                            <div className="ap-flow-link" aria-hidden="true">
                              <span className="ap-flow-dot" />
                            </div>
                          ) : null}
                        </div>
                      ))}
                    </div>
                  </div>
                </div>

                <div className="rounded-md border border-white/10 bg-black/25 p-3">
                  <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-zinc-500">
                    Comparison flow animation
                  </p>
                  <div className="ap-flow subtle-scrollbar mt-2">
                    <div className="ap-flow-row">
                      {COMPARE_FLOW_STEPS.map((step, index) => (
                        <div key={`slide-compare-${step.title}`} className="ap-flow-item">
                          <article className="ap-flow-step" style={{ animationDelay: `${index * 110}ms` }}>
                            <p className="font-mono text-[10px] uppercase tracking-[0.18em] text-zinc-500">
                              Step {index + 1}
                            </p>
                            <h3 className="mt-1 text-sm font-semibold text-zinc-100">{step.title}</h3>
                            <p className="mt-2 text-xs leading-5 text-zinc-400">{step.body}</p>
                          </article>
                          {index < COMPARE_FLOW_STEPS.length - 1 ? (
                            <div className="ap-flow-link" aria-hidden="true">
                              <span className="ap-flow-dot" />
                            </div>
                          ) : null}
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            ) : null}
          </article>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2">
              {PRESENTATION_SLIDES.map((slide, idx) => (
                <button
                  key={slide.title}
                  type="button"
                  onClick={() => setSlideIndex(idx)}
                  className={`ap-dot ${idx === slideIndex ? 'ap-dot-active' : ''}`}
                  aria-label={`Go to slide ${idx + 1}`}
                />
              ))}
            </div>
            <div className="flex gap-2">
              <button type="button" className="ap-slide-btn" onClick={goPrev}>
                Previous
              </button>
              <button type="button" className="ap-slide-btn" onClick={goNext}>
                Next
              </button>
            </div>
          </div>
        </div>
      </section>
      </div>
    </div>
  );
}
