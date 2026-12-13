import React, { useEffect, useId, useRef, useState } from 'react';
import { useReducedMotion } from 'framer-motion';
import {
  AlertTriangle,
  CheckCircle2,
  Lightbulb,
  Loader2,
  MessageSquare,
  Play,
  RefreshCw,
  RotateCcw,
  Send,
  Sparkles,
} from 'lucide-react';
import { ApiError } from '../services/apiClient';
import {
  InterviewSession,
  getInterview,
  retryInterviewGeneration,
  startInterview,
  submitInterviewAnswer,
} from '../services/interviews';
import { ResumeRevision } from '../services/resumes';

interface PracticeInterviewPanelProps {
  resumeId: string;
  confirmedRevision: ResumeRevision | null;
  initialJobDescription?: string;
  interviewSession: InterviewSession | null;
  isLoadingSession: boolean;
  onSessionChange: (session: InterviewSession | null) => void;
}

function createTurnIdempotencyKey(questionId: string): string {
  const randomPart =
    typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function'
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
  return `q-${questionId}-${randomPart}`.slice(0, 128);
}

const PracticeInterviewPanel: React.FC<PracticeInterviewPanelProps> = ({
  resumeId,
  confirmedRevision,
  initialJobDescription = '',
  interviewSession,
  isLoadingSession,
  onSessionChange,
}) => {
  const shouldReduceMotion = useReducedMotion();
  const baseId = useId();

  const [jobTitle, setJobTitle] = useState('');
  const [jobDescription, setJobDescription] = useState(initialJobDescription);
  const [showStartForm, setShowStartForm] = useState(false);

  const [isStarting, setIsStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);

  const [answerText, setAnswerText] = useState('');
  const [answerError, setAnswerError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [isRetrying, setIsRetrying] = useState(false);
  const [statusAnnouncement, setStatusAnnouncement] = useState('');

  const startInFlightRef = useRef(false);
  const submitInFlightRef = useRef(false);
  const retryInFlightRef = useRef(false);
  const idempotencyKeysRef = useRef<Map<string, string>>(new Map());
  const answerTextareaRef = useRef<HTMLTextAreaElement | null>(null);
  const questionHeadingRef = useRef<HTMLHeadingElement | null>(null);

  useEffect(() => {
    if (!interviewSession && initialJobDescription && !jobDescription) {
      setJobDescription(initialJobDescription);
    }
  }, [initialJobDescription, interviewSession, jobDescription]);

  const activeQuestionId = interviewSession?.current_question?.id ?? null;

  useEffect(() => {
    if (!activeQuestionId) return;
    setAnswerError(null);
    setSubmitError(null);
  }, [activeQuestionId]);

  const handleStartInterview = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!confirmedRevision || startInFlightRef.current) return;

    startInFlightRef.current = true;
    setIsStarting(true);
    setStartError(null);

    try {
      const started = await startInterview({
        resume_id: resumeId,
        revision_number: confirmedRevision.revision_number,
        job_title: jobTitle.trim() || undefined,
        job_description: jobDescription.trim() || undefined,
      });
      idempotencyKeysRef.current.clear();
      setAnswerText('');
      setAnswerError(null);
      setSubmitError(null);
      setShowStartForm(false);
      onSessionChange(started);
      setStatusAnnouncement(
        `Practice interview started. Question 1 of ${started.total_questions} is ready.`
      );
      requestAnimationFrame(() => {
        questionHeadingRef.current?.focus();
      });
    } catch (err) {
      setStartError(
        err instanceof ApiError
          ? err.detail
          : 'Unable to start the practice interview right now. Please retry.'
      );
    } finally {
      startInFlightRef.current = false;
      setIsStarting(false);
    }
  };

  const syncAfterSubmitFailure = async (sessionId: string, fallbackDetail: string) => {
    try {
      const synced = await getInterview(sessionId);
      onSessionChange(synced);
      if (synced.needs_retry) {
        setAnswerText('');
        setSubmitError(
          `${fallbackDetail} Your answer is saved—retry to continue without submitting it again.`
        );
        return;
      }
      if (synced.status === 'completed' || (synced.current_question && synced.current_question.id !== activeQuestionId)) {
        setAnswerText('');
        setSubmitError(null);
        return;
      }
    } catch {
      // Keep typed answer intact so user can safely retry with the same idempotency key.
    }
    setSubmitError(fallbackDetail);
  };

  const handleSubmitAnswer = async (e?: React.FormEvent) => {
    e?.preventDefault();
    if (!interviewSession || !interviewSession.current_question || submitInFlightRef.current) {
      return;
    }

    const trimmed = answerText.trim();
    if (!trimmed) {
      setAnswerError('Please type an answer before submitting.');
      answerTextareaRef.current?.focus();
      return;
    }

    const currentQ = interviewSession.current_question;
    let idempotencyKey = idempotencyKeysRef.current.get(currentQ.id);
    if (!idempotencyKey) {
      idempotencyKey = createTurnIdempotencyKey(currentQ.id);
      idempotencyKeysRef.current.set(currentQ.id, idempotencyKey);
    }

    submitInFlightRef.current = true;
    setIsSubmitting(true);
    setAnswerError(null);
    setSubmitError(null);

    try {
      const updated = await submitInterviewAnswer(interviewSession.id, {
        question_id: currentQ.id,
        answer_text: trimmed,
        idempotency_key: idempotencyKey,
      });
      onSessionChange(updated);
      setAnswerText('');
      if (updated.status === 'completed') {
        setStatusAnnouncement('Practice interview complete. Final feedback is ready.');
      } else if (updated.current_question) {
        setStatusAnnouncement(
          `Question ${updated.current_question.turn_number} of ${updated.total_questions} is ready.`
        );
      }
    } catch (err) {
      const detail =
        err instanceof ApiError
          ? err.detail
          : 'Could not submit your answer. Your text is preserved—please retry.';
      if (err instanceof ApiError && !err.isNetworkError && err.status >= 400 && err.status !== 409) {
        await syncAfterSubmitFailure(interviewSession.id, detail);
      } else {
        setSubmitError(detail);
      }
    } finally {
      submitInFlightRef.current = false;
      setIsSubmitting(false);
    }
  };

  const handleRetryGeneration = async () => {
    if (!interviewSession || retryInFlightRef.current) return;

    retryInFlightRef.current = true;
    setIsRetrying(true);
    setSubmitError(null);

    try {
      const updated = await retryInterviewGeneration(interviewSession.id);
      onSessionChange(updated);
      if (updated.status === 'completed') {
        setStatusAnnouncement('Final feedback generated.');
      } else if (updated.current_question) {
        setStatusAnnouncement(
          `Question ${updated.current_question.turn_number} of ${updated.total_questions} is ready.`
        );
      }
    } catch (err) {
      setSubmitError(
        err instanceof ApiError
          ? err.detail
          : 'Retry failed while contacting local Ollama. Your saved answer is still preserved.'
      );
    } finally {
      retryInFlightRef.current = false;
      setIsRetrying(false);
    }
  };

  const handleAnswerKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.nativeEvent.isComposing) return;
    if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
      e.preventDefault();
      void handleSubmitAnswer();
    }
  };

  if (isLoadingSession && !interviewSession) {
    return (
      <div className="rounded-3xl border border-white/10 bg-white/[0.02] p-5 text-sm text-gray-300 flex items-center gap-2.5">
        <Loader2 className="w-4 h-4 animate-spin text-purple-300 shrink-0" />
        Checking for an active practice interview session...
      </div>
    );
  }

  if (!confirmedRevision && !interviewSession) {
    return null;
  }

  const totalQuestions = interviewSession?.total_questions ?? 3;
  const activeTurnNumber = interviewSession?.current_question?.turn_number ?? null;
  const isCompleted = interviewSession?.status === 'completed';
  const showLaunchCard = !interviewSession || showStartForm;

  return (
    <section
      id="practice-interview"
      aria-labelledby={`${baseId}-heading`}
      className="rounded-[28px] sm:rounded-[36px] border border-white/15 bg-white/[0.04] backdrop-blur-xl shadow-2xl p-4 sm:p-8 space-y-6"
    >
      {/* Header matching AISimulator style */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-5 border-b border-white/10">
        <div className="flex items-center gap-3 min-w-0">
          <div className="w-11 h-11 rounded-full bg-purple-500/20 flex items-center justify-center border border-purple-500/30 shrink-0">
            <div
              className={`w-5 h-5 bg-purple-400 rounded-full blur-[2px] ${
                shouldReduceMotion ? '' : 'animate-pulse'
              }`}
            />
          </div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h3
                id={`${baseId}-heading`}
                ref={questionHeadingRef}
                tabIndex={-1}
                className="text-lg sm:text-xl font-black text-white focus:outline-none"
              >
                Practice Interview
              </h3>
              <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-purple-500/15 border border-purple-400/30 text-purple-200">
                Local Ollama
              </span>
            </div>
            <p className="text-xs text-emerald-300 mt-0.5 break-words">
              {interviewSession
                ? isCompleted
                  ? `● Complete • Pinned to Revision #${interviewSession.revision_number}`
                  : interviewSession.needs_retry
                    ? `● Answer saved • Retry needed • Revision #${interviewSession.revision_number}`
                    : `● In Progress • Pinned to Revision #${interviewSession.revision_number}`
                : confirmedRevision
                  ? `● Ready • Grounded in Confirmed Revision #${confirmedRevision.revision_number}`
                  : ''}
            </p>
          </div>
        </div>

        {interviewSession && !showStartForm && (
          <nav aria-label="Interview question progress" className="shrink-0">
            <ol className="flex items-center gap-2">
              {Array.from({ length: totalQuestions }, (_, idx) => {
                const stepNum = idx + 1;
                const turn = interviewSession.turns.find((t) => t.turn_number === stepNum);
                const isDone = Boolean(turn?.answer);
                const isCurrent = activeTurnNumber === stepNum;
                return (
                  <li
                    key={stepNum}
                    aria-current={isCurrent ? 'step' : undefined}
                    className={`px-3 py-1 rounded-full text-xs font-bold border transition-colors ${
                      isDone
                        ? 'bg-emerald-500/15 border-emerald-400/40 text-emerald-200'
                        : isCurrent
                          ? 'bg-[#B197FC]/25 border-[#B197FC]/50 text-white'
                          : 'bg-white/5 border-white/10 text-gray-400'
                    }`}
                  >
                    Q{stepNum}
                    <span className="sr-only">
                      {isDone ? ' (answered)' : isCurrent ? ' (current)' : ' (upcoming)'}
                    </span>
                  </li>
                );
              })}
            </ol>
          </nav>
        )}
      </div>

      {/* Polite status announcer for turn transitions */}
      <div role="status" aria-live="polite" className="sr-only">
        {statusAnnouncement}
      </div>

      {/* Start Interview Form */}
      {showLaunchCard && confirmedRevision && (
        <form onSubmit={handleStartInterview} className="space-y-4">
          <div className="rounded-2xl border border-white/10 bg-black/40 p-4 sm:p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-sm font-bold text-white flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-blue-300 shrink-0" />
                Three-question grounded practice from Revision #{confirmedRevision.revision_number}
              </p>
              {interviewSession && (
                <button
                  type="button"
                  onClick={() => setShowStartForm(false)}
                  className="text-xs font-semibold text-gray-300 hover:text-white underline underline-offset-4"
                >
                  Back to current interview
                </button>
              )}
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label
                  htmlFor={`${baseId}-job-title`}
                  className="block text-xs font-bold uppercase tracking-wider text-gray-300 mb-1.5"
                >
                  Target role (optional)
                </label>
                <input
                  id={`${baseId}-job-title`}
                  name="job_title"
                  type="text"
                  value={jobTitle}
                  onChange={(e) => setJobTitle(e.target.value)}
                  placeholder="e.g. Backend Engineer"
                  maxLength={200}
                  className="w-full min-h-12 rounded-xl border border-white/15 bg-black/60 px-3.5 py-2.5 text-base sm:text-sm text-white placeholder:text-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-400"
                />
              </div>

              <div>
                <label
                  htmlFor={`${baseId}-job-description`}
                  className="block text-xs font-bold uppercase tracking-wider text-gray-300 mb-1.5"
                >
                  Job description context (optional)
                </label>
                <textarea
                  id={`${baseId}-job-description`}
                  name="job_description"
                  rows={2}
                  value={jobDescription}
                  onChange={(e) => setJobDescription(e.target.value)}
                  placeholder="Optional role context to guide topic selection..."
                  maxLength={10000}
                  className="w-full rounded-xl border border-white/15 bg-black/60 px-3.5 py-2.5 text-base sm:text-sm text-white placeholder:text-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-400"
                />
              </div>
            </div>

            {startError && (
              <div
                role="alert"
                className="rounded-2xl border border-red-500/40 bg-red-500/10 p-3.5 text-xs sm:text-sm text-red-100 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
              >
                <span>{startError}</span>
                <button
                  type="button"
                  disabled={isStarting}
                  onClick={() => void handleStartInterview()}
                  className="inline-flex items-center justify-center gap-1.5 min-h-10 px-4 py-2 rounded-full bg-red-400 text-black text-xs font-bold hover:bg-red-300 disabled:opacity-60 transition-colors shrink-0"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  Retry start
                </button>
              </div>
            )}

            <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
              <button
                type="submit"
                disabled={isStarting}
                className="inline-flex items-center justify-center gap-2 min-h-12 px-6 py-3 rounded-full bg-blue-600 hover:bg-blue-500 disabled:opacity-60 text-white text-sm font-bold transition-colors"
              >
                {isStarting ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Generating Question 1...
                  </>
                ) : (
                  <>
                    <Play className="w-4 h-4 fill-current" />
                    Start practice interview
                  </>
                )}
              </button>
              <span className="text-xs text-gray-400">
                Questions cite verbatim quotes from your confirmed resume revision.
              </span>
            </div>
          </div>
        </form>
      )}

      {/* Active / Completed Interview Conversation */}
      {interviewSession && !showStartForm && (
        <div className="space-y-5">
          {/* Progress summary banner */}
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-gray-300 bg-black/35 border border-white/10 rounded-2xl px-4 py-2.5">
            <span className="font-semibold">
              {isCompleted
                ? `All ${totalQuestions} questions completed`
                : activeTurnNumber !== null
                  ? `Question ${activeTurnNumber} of ${totalQuestions}`
                  : `${interviewSession.answered_count} of ${totalQuestions} answered`}
            </span>
            <span className="text-gray-400">
              {interviewSession.answered_count} of {totalQuestions} answered • Role:{' '}
              {interviewSession.target_role}
            </span>
          </div>

          {/* Conversation Turns */}
          <div className="flex flex-col gap-4">
            {interviewSession.turns.map((turn) => (
              <div key={turn.id} className="flex flex-col gap-3 min-w-0">
                {/* AI Question Bubble (AISimulator style) */}
                <div className="bg-[#B197FC]/20 border border-[#B197FC]/30 p-4 sm:p-5 rounded-2xl rounded-tl-none max-w-full sm:max-w-[88%] self-start min-w-0">
                  <div className="flex flex-wrap items-center gap-2 mb-2">
                    <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[#D0BCFF]">
                      <MessageSquare className="w-3.5 h-3.5" />
                      Question {turn.turn_number} of {totalQuestions}
                    </span>
                    {turn.page !== null && (
                      <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-black/40 border border-white/10 text-gray-300">
                        Page {turn.page}
                      </span>
                    )}
                  </div>

                  <p className="text-sm sm:text-base text-white leading-relaxed font-medium break-words">
                    {turn.prompt_text}
                  </p>

                  {turn.source_quote && (
                    <details className="mt-3 rounded-xl border border-white/15 bg-black/40 px-3.5 py-2.5 text-xs text-gray-200">
                      <summary className="cursor-pointer font-semibold text-blue-200 hover:text-white py-0.5 rounded focus-visible:outline-2 focus-visible:outline-blue-400 focus-visible:outline-offset-2">
                        View resume source{turn.page !== null ? ` (Page ${turn.page})` : ''}
                      </summary>
                      <div className="mt-2 pt-2 border-t border-white/10 space-y-1.5">
                        {turn.page !== null && (
                          <p className="text-[11px] font-bold uppercase tracking-wider text-blue-300">
                            Pinned Revision #{interviewSession.revision_number} • Page {turn.page}
                          </p>
                        )}
                        <blockquote className="font-mono text-xs text-gray-200 whitespace-pre-wrap break-words">
                          &ldquo;{turn.source_quote}&rdquo;
                        </blockquote>
                      </div>
                    </details>
                  )}
                </div>

                {/* Candidate Typed Answer Bubble */}
                {turn.answer && (
                  <div className="bg-white/10 border border-white/20 p-4 sm:p-5 rounded-2xl rounded-tr-none max-w-full sm:max-w-[88%] self-end ml-auto min-w-0">
                    <p className="text-[11px] font-bold uppercase tracking-wider text-gray-300 mb-1.5">
                      Your Answer (Turn {turn.turn_number})
                    </p>
                    <p className="text-sm text-gray-100 leading-relaxed whitespace-pre-wrap break-words">
                      {turn.answer.answer_text}
                    </p>
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* Timeout / Error Recovery State */}
          {interviewSession.needs_retry && (
            <div
              role="alert"
              className="rounded-2xl border border-amber-500/40 bg-amber-500/10 p-4 sm:p-5 space-y-3 text-amber-100"
            >
              <div className="flex items-start gap-3">
                <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
                <div className="space-y-1 min-w-0">
                  <p className="text-sm font-bold">
                    {interviewSession.answered_count >= totalQuestions
                      ? 'Your final answer is saved, but feedback generation did not complete.'
                      : `Your answer for Question ${interviewSession.answered_count} is saved, but generating Question ${interviewSession.answered_count + 1} did not complete.`}
                  </p>
                  <p className="text-xs text-amber-200/90 break-words">
                    {submitError ??
                      'Retry to continue from your saved progress without submitting the same answer twice.'}
                  </p>
                </div>
              </div>
              <button
                type="button"
                disabled={isRetrying}
                onClick={() => void handleRetryGeneration()}
                className="inline-flex items-center justify-center gap-2 min-h-12 px-5 py-2.5 rounded-full bg-amber-400 hover:bg-amber-300 disabled:opacity-60 text-black text-sm font-bold transition-colors w-full sm:w-auto"
              >
                {isRetrying ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Retrying...
                  </>
                ) : (
                  <>
                    <RefreshCw className="w-4 h-4" />
                    {interviewSession.answered_count >= totalQuestions
                      ? 'Retry final feedback'
                      : `Retry Question ${interviewSession.answered_count + 1}`}
                  </>
                )}
              </button>
            </div>
          )}

          {/* Typed Answer Form for Active Question */}
          {interviewSession.status === 'in_progress' &&
            interviewSession.current_question !== null &&
            !interviewSession.needs_retry && (
              <form
                onSubmit={handleSubmitAnswer}
                noValidate
                className="pt-4 border-t border-white/10 space-y-3"
              >
                <div>
                  <label
                    htmlFor={`${baseId}-answer-input`}
                    className="block text-xs font-bold uppercase tracking-wider text-gray-200 mb-1"
                  >
                    Your answer for Question {interviewSession.current_question.turn_number} of{' '}
                    {totalQuestions}
                  </label>
                  <p id={`${baseId}-answer-help`} className="text-xs text-gray-400 mb-2">
                    Share a concrete example from your experience. Press Ctrl+Enter or Cmd+Enter to
                    submit.
                  </p>
                  <textarea
                    ref={answerTextareaRef}
                    id={`${baseId}-answer-input`}
                    name="answer_text"
                    rows={4}
                    required
                    maxLength={10000}
                    enterKeyHint="send"
                    aria-invalid={answerError ? 'true' : undefined}
                    aria-describedby={
                      answerError
                        ? `${baseId}-answer-help ${baseId}-answer-error`
                        : `${baseId}-answer-help`
                    }
                    value={answerText}
                    readOnly={isSubmitting}
                    onChange={(e) => {
                      const next = e.target.value;
                      setAnswerText(next);
                      if (answerError && next.trim()) {
                        setAnswerError(null);
                      }
                    }}
                    onKeyDown={handleAnswerKeyDown}
                    placeholder="Type your response here..."
                    className="w-full rounded-2xl border border-white/15 bg-black/60 px-4 py-3 text-base sm:text-sm text-white placeholder:text-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-400 read-only:opacity-75"
                  />
                  {answerError && (
                    <p
                      id={`${baseId}-answer-error`}
                      role="alert"
                      className="text-xs font-semibold text-red-300 mt-1.5"
                    >
                      {answerError}
                    </p>
                  )}
                </div>

                {submitError && (
                  <div
                    role="alert"
                    className="rounded-2xl border border-red-500/40 bg-red-500/10 p-3.5 text-xs sm:text-sm text-red-100"
                  >
                    {submitError}
                  </div>
                )}

                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <button
                    type="submit"
                    disabled={isSubmitting}
                    className="inline-flex items-center justify-center gap-2 min-h-12 px-6 py-3 rounded-full bg-white text-black hover:bg-gray-200 disabled:opacity-60 text-sm font-black transition-colors w-full sm:w-auto"
                  >
                    {isSubmitting ? (
                      <>
                        <Loader2 className="w-4 h-4 animate-spin" />
                        {interviewSession.current_question.turn_number >= totalQuestions
                          ? 'Saving answer & generating feedback...'
                          : 'Saving answer & generating next question...'}
                      </>
                    ) : (
                      <>
                        <Send className="w-4 h-4" />
                        {interviewSession.current_question.turn_number >= totalQuestions
                          ? 'Submit final answer'
                          : 'Submit answer'}
                      </>
                    )}
                  </button>
                </div>
              </form>
            )}

          {/* Final Constructive Feedback (after Answer 3) */}
          {isCompleted && interviewSession.feedback && (
            <div
              role="region"
              aria-label="Final interview feedback"
              className="pt-5 border-t border-white/10 space-y-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="inline-flex items-center gap-2 bg-emerald-500/15 border border-emerald-500/30 px-4 py-1.5 rounded-full text-xs font-bold text-emerald-300">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  Practice Interview Complete • Constructive Feedback
                </div>

                {confirmedRevision && (
                  <button
                    type="button"
                    onClick={() => {
                      setStartError(null);
                      setShowStartForm(true);
                    }}
                    className="inline-flex items-center gap-1.5 min-h-10 px-4 py-2 rounded-full border border-white/20 bg-white/5 hover:bg-white/10 text-xs font-bold text-white transition-colors"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                    Start new practice interview
                  </button>
                )}
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="rounded-2xl border border-emerald-500/30 bg-emerald-500/10 p-4 sm:p-5 space-y-2 min-w-0">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-bold uppercase tracking-wider text-emerald-300 flex items-center gap-1.5">
                      <CheckCircle2 className="w-4 h-4 shrink-0" />
                      Specific Strength
                    </span>
                    <span className="text-[11px] font-mono px-2.5 py-0.5 rounded-full bg-black/40 border border-emerald-400/30 text-emerald-200">
                      Turn {interviewSession.feedback.strength.turn_number}
                    </span>
                  </div>
                  <p className="text-sm text-emerald-50 leading-relaxed break-words">
                    {interviewSession.feedback.strength.text}
                  </p>
                </div>

                <div className="rounded-2xl border border-blue-400/30 bg-blue-500/10 p-4 sm:p-5 space-y-2 min-w-0">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-xs font-bold uppercase tracking-wider text-blue-300 flex items-center gap-1.5">
                      <Lightbulb className="w-4 h-4 shrink-0" />
                      Actionable Suggestion
                    </span>
                    <span className="text-[11px] font-mono px-2.5 py-0.5 rounded-full bg-black/40 border border-blue-400/30 text-blue-200">
                      Turn {interviewSession.feedback.suggestion.turn_number}
                    </span>
                  </div>
                  <p className="text-sm text-blue-50 leading-relaxed break-words">
                    {interviewSession.feedback.suggestion.text}
                  </p>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
};

export default PracticeInterviewPanel;
