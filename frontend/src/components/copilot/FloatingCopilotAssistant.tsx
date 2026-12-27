import { useCallback, useEffect, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useNavigate } from "react-router-dom";
import { Badge, Button, LoadingSpinner } from "../ui";
import { useAuth } from "../../context/AuthContext";
import {
  archiveCopilotConversation,
  createCopilotConversation,
  fetchCopilotConversationDetail,
  fetchCopilotConversations,
  fetchCopilotSuggestions,
  generateCopilotSummary,
  sendCopilotMessage,
} from "../../services/copilotService";
import type {
  CopilotCitation,
  CopilotConversationItem,
  CopilotMessageItem,
  CopilotStructuredResponse,
} from "../../types/copilot";

interface FloatingCopilotAssistantProps {
  claimId: number;
  claimNumber: string;
}

export function FloatingCopilotAssistant({
  claimId,
  claimNumber,
}: FloatingCopilotAssistantProps) {
  const { token } = useAuth();
  const navigate = useNavigate();
  const prefersReducedMotion = useReducedMotion();

  const [isOpen, setIsOpen] = useState(false);
  const [conversations, setConversations] = useState<CopilotConversationItem[]>([]);
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [messages, setMessages] = useState<CopilotMessageItem[]>([]);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [summaryData, setSummaryData] = useState<CopilotStructuredResponse | null>(null);

  const [inputText, setInputText] = useState("");
  const [loading, setLoading] = useState(false);
  const [sending, setSending] = useState(false);
  const [summarizing, setSummarizing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadWorkspace = useCallback(async () => {
    if (!token || !isOpen) return;
    setLoading(true);
    setError(null);
    try {
      const [convRes, sugRes] = await Promise.all([
        fetchCopilotConversations(token, claimId),
        fetchCopilotSuggestions(token, claimId),
      ]);
      const items = convRes.items ?? [];
      setConversations(items);
      setSuggestions(sugRes.questions ?? []);
      if (items.length > 0) {
        const targetId = items[0]!.id;
        setActiveConvId(targetId);
        const detail = await fetchCopilotConversationDetail(token, claimId, targetId);
        setMessages(detail.messages ?? []);
      } else {
        setActiveConvId(null);
        setMessages([]);
      }
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Unable to load AI Investigation Copilot."
      );
    } finally {
      setLoading(false);
    }
  }, [token, claimId, isOpen]);

  useEffect(() => {
    void loadWorkspace();
  }, [loadWorkspace]);

  const handleNewConversation = async () => {
    if (!token) return;
    setError(null);
    try {
      const created = await createCopilotConversation(token, claimId);
      setConversations((prev) => [created, ...prev]);
      setActiveConvId(created.id);
      setMessages([]);
      setSummaryData(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create conversation.");
    }
  };

  const handleSelectConversation = async (convId: number) => {
    if (!token) return;
    setActiveConvId(convId);
    setError(null);
    try {
      const detail = await fetchCopilotConversationDetail(token, claimId, convId);
      setMessages(detail.messages ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load conversation.");
    }
  };

  const handleClearConversation = async () => {
    if (!token || !activeConvId) return;
    setError(null);
    try {
      await archiveCopilotConversation(token, claimId, activeConvId);
      const remaining = conversations.filter((c) => c.id !== activeConvId);
      setConversations(remaining);
      if (remaining.length > 0) {
        await handleSelectConversation(remaining[0]!.id);
      } else {
        setActiveConvId(null);
        setMessages([]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to archive conversation.");
    }
  };

  const handleSend = async (questionOverride?: string) => {
    const q = (questionOverride ?? inputText).trim();
    if (!token || !q) return;
    setSending(true);
    setError(null);
    try {
      let convId = activeConvId;
      if (!convId) {
        const created = await createCopilotConversation(token, claimId);
        setConversations((prev) => [created, ...prev]);
        convId = created.id;
        setActiveConvId(convId);
      }
      const res = await sendCopilotMessage(token, claimId, convId, q);
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      if (!questionOverride) setInputText("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Copilot request failed.");
    } finally {
      setSending(false);
    }
  };

  const handleGenerateSummary = async () => {
    if (!token) return;
    setSummarizing(true);
    setError(null);
    try {
      const res = await generateCopilotSummary(token, claimId);
      setSummaryData(res.summary);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Summary generation failed.");
    } finally {
      setSummarizing(false);
    }
  };

  const handleCitationClick = (cite: CopilotCitation) => {
    if (cite.source_type === "graph_finding") {
      navigate("/network");
      return;
    }
    const anchor = cite.section_anchor;
    if (anchor) {
      const el = document.getElementById(anchor);
      if (el && typeof el.scrollIntoView === "function") {
        el.scrollIntoView({ behavior: prefersReducedMotion ? "auto" : "smooth", block: "start" });
      }
    }
  };

  const renderStructuredResponse = (sr: CopilotStructuredResponse) => (
    <div className="space-y-3 text-xs">
      <p className="font-semibold text-navy-900">{sr.summary_headline}</p>

      {sr.insufficient_evidence && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-2 text-amber-900">
          Insufficient verified evidence for complete conclusions. See Evidence Gaps below.
        </div>
      )}

      {/* A. Verified Facts */}
      <div className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-2.5 space-y-1.5">
        <p className="font-semibold text-emerald-900 uppercase tracking-wider text-[11px]">
          Verified Facts
        </p>
        {sr.verified_facts.length === 0 ? (
          <p className="text-ink-secondary">No citation-verified facts available.</p>
        ) : (
          <ul className="space-y-1.5">
            {sr.verified_facts.map((fact, idx) => (
              <li key={idx} className="space-y-1">
                <p className="text-ink-primary">{fact.statement}</p>
                <div className="flex flex-wrap gap-1">
                  {fact.citations.map((c, cidx) => (
                    <button
                      key={cidx}
                      type="button"
                      onClick={() => handleCitationClick(c)}
                      className="rounded border border-emerald-300 bg-white px-1.5 py-0.5 text-[10px] font-medium text-navy-900 hover:bg-emerald-100"
                    >
                      [{c.label}]
                    </button>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      {/* B. AI-Generated Hypotheses */}
      {sr.hypotheses.length > 0 && (
        <div className="rounded-lg border border-gold-400/50 bg-amber-50/40 p-2.5 space-y-1.5">
          <p className="font-semibold text-navy-900 uppercase tracking-wider text-[11px]">
            AI-Generated Hypotheses
          </p>
          <ul className="space-y-2">
            {sr.hypotheses.map((h, idx) => (
              <li key={idx} className="space-y-0.5">
                <p className="font-medium text-navy-900">{h.hypothesis}</p>
                <p className="text-ink-secondary">{h.rationale}</p>
                <p className="text-[11px] italic text-ink-muted">
                  Uncertainty: {h.uncertainty_note}
                </p>
              </li>
            ))}
          </ul>
        </div>
      )}

      {/* C. Recommendations */}
      {sr.recommendations.length > 0 && (
        <div className="rounded-lg border border-blue-200 bg-blue-50/40 p-2.5 space-y-1.5">
          <p className="font-semibold text-horizon-600 uppercase tracking-wider text-[11px]">
            Recommendations (Advisory Only)
          </p>
          <ul className="space-y-1.5">
            {sr.recommendations.map((rec, idx) => (
              <li key={idx} className="space-y-0.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium text-navy-900">{rec.action}</span>
                  <Badge variant="neutral">{rec.priority}</Badge>
                </div>
                <p className="text-[11px] text-ink-secondary">
                  Addresses: {rec.addresses_gap}
                </p>
              </li>
            ))}
          </ul>
        </div>
      )}

      {sr.evidence_gaps.length > 0 && (
        <div className="rounded-lg border border-line-subtle bg-surface-muted p-2 text-[11px] text-ink-secondary">
          <span className="font-semibold text-navy-900">Evidence Gaps: </span>
          {sr.evidence_gaps.join(" · ")}
        </div>
      )}

      <p className="text-[10px] text-ink-muted">{sr.integrity_notice}</p>
    </div>
  );

  return (
    <div className="fixed bottom-5 right-5 z-40">
      <AnimatePresence>
        {isOpen && (
          <motion.section
            role="dialog"
            aria-label="AI Investigation Copilot"
            initial={prefersReducedMotion ? false : { opacity: 0, y: 16, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, y: 12, scale: 0.98 }}
            transition={{ duration: 0.18 }}
            className="mb-3 flex h-[560px] w-[min(94vw,430px)] flex-col overflow-hidden rounded-2xl border border-navy-900/20 bg-white shadow-2xl"
          >
            {/* Header */}
            <div className="flex items-center justify-between bg-navy-900 px-4 py-3 text-white">
              <div>
                <p className="font-display text-sm font-semibold">
                  AI Investigation Copilot
                </p>
                <p className="text-[11px] text-gold-300">
                  Claim {claimNumber} · Evidence-Grounded
                </p>
              </div>
              <button
                type="button"
                aria-label="Close AI Copilot"
                onClick={() => setIsOpen(false)}
                className="rounded-lg px-2 py-1 text-xs text-white/80 hover:bg-white/10 hover:text-white"
              >
                Close
              </button>
            </div>

            {/* Toolbar */}
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line-subtle bg-surface-muted/60 px-3 py-2">
              <div className="flex items-center gap-1.5">
                {conversations.length > 0 && (
                  <select
                    aria-label="Select Copilot conversation"
                    value={activeConvId ?? ""}
                    onChange={(e) => void handleSelectConversation(Number(e.target.value))}
                    className="max-w-[140px] rounded border border-line-subtle bg-white px-2 py-1 text-xs text-navy-900"
                  >
                    {conversations.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.conversation_uid}
                      </option>
                    ))}
                  </select>
                )}
                <Button type="button" size="sm" variant="secondary" onClick={() => void handleNewConversation()}>
                  New Chat
                </Button>
                {activeConvId && (
                  <Button type="button" size="sm" variant="ghost" onClick={() => void handleClearConversation()}>
                    Clear
                  </Button>
                )}
              </div>
              <Button
                type="button"
                size="sm"
                variant="gold"
                disabled={summarizing}
                onClick={() => void handleGenerateSummary()}
              >
                {summarizing ? "Summarizing..." : "Summary"}
              </Button>
            </div>

            {/* Body */}
            <div className="flex-1 overflow-y-auto p-3 space-y-3">
              {error && (
                <div role="alert" className="rounded-lg border border-red-200 bg-red-50 p-2.5 text-xs text-red-800">
                  {error}
                </div>
              )}

              {loading ? (
                <div className="py-10 flex justify-center">
                  <LoadingSpinner label="Loading Copilot context..." />
                </div>
              ) : (
                <>
                  {summaryData && (
                    <div className="rounded-xl border border-gold-400 bg-amber-50/30 p-3">
                      <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-navy-900">
                        Structured Investigation Summary
                      </p>
                      {renderStructuredResponse(summaryData)}
                    </div>
                  )}

                  {messages.length === 0 ? (
                    <div className="space-y-2.5">
                      <p className="text-xs text-ink-secondary">
                        Ask a question about this claim. Responses separate Verified Facts, AI-Generated Hypotheses, and Recommendations.
                      </p>
                      {suggestions.length > 0 && (
                        <div className="space-y-1.5">
                          <p className="text-[11px] font-semibold uppercase tracking-wider text-ink-muted">
                            Suggested Questions
                          </p>
                          {suggestions.map((q, idx) => (
                            <button
                              key={idx}
                              type="button"
                              onClick={() => void handleSend(q)}
                              className="block w-full rounded-lg border border-line-subtle bg-surface-muted/50 px-2.5 py-2 text-left text-xs text-navy-900 hover:border-navy-900/40 hover:bg-navy-50"
                            >
                              {q}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  ) : (
                    messages.map((m) => (
                      <div
                        key={m.id}
                        className={`rounded-xl p-3 ${
                          m.role === "user"
                            ? "ml-6 bg-navy-900 text-white text-xs"
                            : "mr-2 border border-line-subtle bg-white"
                        }`}
                      >
                        {m.role === "user" ? (
                          <p>{m.content}</p>
                        ) : m.structured_response ? (
                          renderStructuredResponse(m.structured_response)
                        ) : (
                          <p className="text-xs text-ink-primary">{m.content}</p>
                        )}
                      </div>
                    ))
                  )}
                </>
              )}
            </div>

            {/* Input */}
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void handleSend();
              }}
              className="flex items-center gap-2 border-t border-line-subtle bg-white p-3"
            >
              <input
                type="text"
                aria-label="Ask AI Copilot"
                placeholder="Ask about signals, documents, or gaps..."
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                disabled={sending}
                className="flex-1 rounded-lg border border-line-subtle px-3 py-2 text-xs text-ink-primary focus:border-horizon-600 focus:outline-none"
              />
              <Button type="submit" size="sm" variant="primary" disabled={sending || !inputText.trim()}>
                {sending ? "Sending..." : "Send"}
              </Button>
            </form>
          </motion.section>
        )}
      </AnimatePresence>

      <Button
        type="button"
        variant="primary"
        onClick={() => setIsOpen((prev) => !prev)}
        className="rounded-full border border-gold-400/60 shadow-xl px-5 py-3"
      >
        {isOpen ? "Hide AI Copilot" : "AI Copilot"}
      </Button>
    </div>
  );
}
