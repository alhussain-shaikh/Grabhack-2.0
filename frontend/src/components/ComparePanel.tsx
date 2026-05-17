import { Loader2, Medal, Send, Sparkles, Trophy, XCircle } from 'lucide-react';
import { useMemo, useRef, useState } from 'react';
import { api } from '../lib/api';
import type { AnalysisRun, Candidate, CompareChatMessage, Role } from '../types/api';

interface Props {
  role?: Role;
  candidates: Candidate[];
  runsByCandidate: Record<string, AnalysisRun>;
  onClose: () => void;
}

function verdictClass(verdict: string): string {
  if (verdict === 'A-Player') return 'border-grab-green/40 bg-grab-green/10 text-grab-green';
  if (verdict === 'Strong Maybe') return 'border-amber-300/40 bg-amber-300/10 text-amber-200';
  return 'border-red-300/40 bg-red-300/10 text-red-200';
}

function firstEvidence(run: AnalysisRun, prefix: string): string {
  const normalized = prefix.toLowerCase();
  for (const dimension of run.dimensions) {
    const match = dimension.evidence.find((item) => item.toLowerCase().startsWith(normalized));
    if (match) return match;
  }
  return 'N/A';
}

export function ComparePanel({ role, candidates, runsByCandidate, onClose }: Props) {
  const [messages, setMessages] = useState<CompareChatMessage[]>([
    {
      role: 'assistant',
      content:
        'Ask me to compare these candidates by role fit, verification confidence, risk, shortlist priority, or interview recommendation.'
    }
  ]);
  const [input, setInput] = useState('');
  const [sending, setSending] = useState(false);
  const [chatError, setChatError] = useState<string | null>(null);
  const messageListRef = useRef<HTMLDivElement | null>(null);

  const compared = candidates
    .map((candidate) => ({ candidate, run: runsByCandidate[candidate.id] }))
    .filter((item) => Boolean(item.run))
    .sort((a, b) => (b.run?.final_score ?? 0) - (a.run?.final_score ?? 0));

  const comparedCandidateIds = useMemo(() => compared.map((item) => item.candidate.id), [compared]);

  const quickPrompts = [
    'Rank these candidates and explain top 3 trade-offs.',
    'Who has the lowest verification risk for this role?',
    'If we can interview only 2 candidates, which 2 and why?',
    'Compare shortlisted candidates vs non-shortlisted candidates.'
  ];

  const scrollMessagesToBottom = () => {
    if (!messageListRef.current) return;
    messageListRef.current.scrollTop = messageListRef.current.scrollHeight;
  };

  const sendMessage = async (question: string) => {
    const content = question.trim();
    if (!content || sending || !role?.id) return;

    const userMessage: CompareChatMessage = { role: 'user', content };
    const nextMessages = [...messages, userMessage];

    setChatError(null);
    setInput('');
    setSending(true);
    setMessages(nextMessages);

    requestAnimationFrame(scrollMessagesToBottom);

    try {
      const response = await api.compareChat(role.id, comparedCandidateIds, nextMessages);
      setMessages((prev) => [...prev, { role: 'assistant', content: response.answer }]);
    } catch (error) {
      const message = error instanceof Error ? error.message : 'Failed to compare candidates right now.';
      setChatError(message);
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: `I could not complete that comparison: ${message}`
        }
      ]);
    } finally {
      setSending(false);
      requestAnimationFrame(scrollMessagesToBottom);
    }
  };

  const onSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    await sendMessage(input);
  };

  if (!compared.length) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4">
        <div className="panel w-full max-w-md p-5 text-center">
          <p className="text-sm text-zinc-300">No analyzed candidates are available for this role yet.</p>
          <button
            type="button"
            onClick={onClose}
            className="mt-4 rounded border border-white/10 px-4 py-2 text-sm text-zinc-300 transition hover:border-white/20 hover:bg-white/5"
          >
            Close
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/80 p-4 backdrop-blur-sm">
      <div className="mx-auto flex h-full w-full max-w-[1320px] flex-col rounded-xl border border-white/10 bg-ink-950">
        <div className="flex items-center justify-between border-b border-white/10 px-5 py-4">
          <div>
            <p className="font-mono text-[11px] uppercase tracking-[0.2em] text-zinc-500">Candidate comparison</p>
            <p className="mt-1 text-sm text-zinc-300">
              {role?.title ?? 'Selected role'} - {compared.length} analyzed candidates
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded border border-white/10 px-3 py-1.5 text-sm text-zinc-300 transition hover:border-white/20 hover:bg-white/5"
          >
            Close
          </button>
        </div>

        <div className="flex-1 overflow-hidden p-4">
          <div className="grid h-full gap-4 xl:grid-cols-[minmax(0,2.1fr)_minmax(0,1fr)]">
            <div className="overflow-auto pr-1">
              <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-2">
                {compared.map(({ candidate, run }, index) => {
                  if (!run) return null;
                  return (
                    <article key={candidate.id} className="rounded-lg border border-white/10 bg-white/[0.03] p-4">
                      <div className="flex items-start justify-between gap-3">
                        <div>
                          <h3 className="text-base font-semibold text-zinc-100">{candidate.name}</h3>
                          <p className="text-xs text-zinc-400">{candidate.current_role}</p>
                        </div>
                        <span className="rounded border border-white/10 bg-white/5 px-2 py-1 font-mono text-xs text-zinc-200">
                          {run.final_score}
                        </span>
                      </div>

                      <div className={`mt-3 inline-flex items-center gap-1 rounded border px-2 py-1 text-xs ${verdictClass(run.verdict)}`}>
                        {run.verdict === 'A-Player' ? <Trophy className="h-3.5 w-3.5" /> : run.verdict === 'Strong Maybe' ? <Medal className="h-3.5 w-3.5" /> : <XCircle className="h-3.5 w-3.5" />}
                        {run.verdict}
                      </div>

                      {index === 0 && compared.length > 1 && (
                        <p className="mt-2 font-mono text-[10px] uppercase tracking-[0.16em] text-grab-green">Best match</p>
                      )}

                      <div className="mt-4 space-y-3">
                        {run.dimensions.map((dimension) => (
                          <div key={`${candidate.id}-${dimension.name}`}>
                            <div className="flex items-center justify-between text-xs text-zinc-400">
                              <span>{dimension.name}</span>
                              <span className="font-mono">{dimension.score}/100</span>
                            </div>
                            <div className="mt-1 h-1.5 rounded-full bg-white/10">
                              <div className="h-1.5 rounded-full bg-grab-green" style={{ width: `${Math.max(0, Math.min(100, dimension.score))}%` }} />
                            </div>
                          </div>
                        ))}
                      </div>

                      <div className="mt-4 space-y-2 rounded border border-white/10 bg-black/20 p-3 text-xs text-zinc-300">
                        <p className="font-semibold text-zinc-200">Signals</p>
                        <p>{firstEvidence(run, 'tech_stack_match:')}</p>
                        <p>{firstEvidence(run, 'experience_match:')}</p>
                      </div>

                      <div className="mt-4 flex flex-wrap gap-1.5">
                        {candidate.skills.slice(0, 8).map((skill) => (
                          <span key={`${candidate.id}-${skill}`} className="rounded border border-white/10 bg-white/5 px-2 py-0.5 text-[11px] text-zinc-300">
                            {skill}
                          </span>
                        ))}
                      </div>
                    </article>
                  );
                })}
              </div>
            </div>

            <aside className="flex min-h-0 flex-col rounded-lg border border-white/10 bg-white/[0.02]">
              <div className="border-b border-white/10 px-4 py-3">
                <p className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-[0.18em] text-zinc-400">
                  <Sparkles className="h-3.5 w-3.5 text-grab-green" />
                  Compare chat
                </p>
                <p className="mt-1 text-xs text-zinc-500">
                  Context includes role requirements, agent verdicts, shortlist state, and profile verification.
                </p>
              </div>

              <div ref={messageListRef} className="flex-1 space-y-3 overflow-auto p-4">
                {messages.map((message, index) => (
                  <div
                    key={`${message.role}-${index}`}
                    className={`rounded border px-3 py-2 text-xs leading-5 ${
                      message.role === 'assistant'
                        ? 'border-white/10 bg-black/30 text-zinc-200'
                        : 'ml-5 border-grab-green/30 bg-grab-green/10 text-emerald-100'
                    }`}
                  >
                    <p className="mb-1 font-mono text-[10px] uppercase tracking-[0.16em] text-zinc-500">
                      {message.role === 'assistant' ? 'Compare copilot' : 'You'}
                    </p>
                    <p className="whitespace-pre-wrap break-words">{message.content}</p>
                  </div>
                ))}

                {sending && (
                  <div className="flex items-center gap-2 rounded border border-white/10 bg-black/30 px-3 py-2 text-xs text-zinc-400">
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Comparing candidates...
                  </div>
                )}
              </div>

              <div className="border-t border-white/10 px-4 py-3">
                <div className="mb-2 flex flex-wrap gap-1.5">
                  {quickPrompts.map((prompt) => (
                    <button
                      key={prompt}
                      type="button"
                      onClick={() => void sendMessage(prompt)}
                      disabled={sending || !role?.id}
                      className="rounded border border-white/10 bg-white/[0.03] px-2 py-1 text-[10px] text-zinc-300 transition hover:border-white/20 hover:bg-white/5 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      {prompt}
                    </button>
                  ))}
                </div>

                <form className="space-y-2" onSubmit={onSubmit}>
                  <textarea
                    value={input}
                    onChange={(event) => setInput(event.target.value)}
                    rows={3}
                    placeholder="Ask: compare by verification risk, role fit, shortlist, or interview readiness..."
                    className="w-full resize-none rounded border border-white/10 bg-black/30 px-3 py-2 text-xs text-zinc-100 outline-none transition placeholder:text-zinc-600 focus:border-grab-green/50"
                    disabled={sending || !role?.id}
                  />
                  <button
                    type="submit"
                    disabled={sending || !input.trim() || !role?.id}
                    className="inline-flex w-full items-center justify-center gap-2 rounded bg-grab-green px-3 py-2 text-xs font-semibold text-black transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    <Send className="h-3.5 w-3.5" />
                    Ask compare copilot
                  </button>
                </form>

                {chatError && <p className="mt-2 text-[11px] text-red-300">{chatError}</p>}
                {!role?.id && <p className="mt-2 text-[11px] text-amber-300">Select a role to enable compare chat.</p>}
              </div>
            </aside>
          </div>
        </div>
      </div>
    </div>
  );
}