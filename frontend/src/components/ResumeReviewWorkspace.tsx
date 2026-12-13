import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  FileCheck2,
  FileText,
  Loader2,
  RefreshCw,
  Sparkles,
  Trash2,
  Upload,
} from 'lucide-react';
import {
  ApiError,
  ResumeDetail,
  ResumeRevision,
  ResumeSummary,
  bootstrapPracticeSession,
  confirmResume,
  deleteResume,
  getResume,
  getResumeRevision,
  listResumes,
  updateResumePageDraft,
  uploadResumePdf,
} from '../services/resumes';
import {
  InterviewSession,
  getInterview,
  listInterviews,
} from '../services/interviews';
import PracticeInterviewPanel from './PracticeInterviewPanel';
import { createSyntheticTwoPageResumeFile } from '../utils/syntheticResumePdf';

type PageSaveState = 'idle' | 'saving' | 'error';

interface ResumeReviewWorkspaceProps {
  isOpen: boolean;
  onRequestOpen: () => void;
}

const ResumeReviewWorkspace: React.FC<ResumeReviewWorkspaceProps> = ({
  isOpen,
  onRequestOpen,
}) => {
  const [sessionReady, setSessionReady] = useState(false);
  const [isInitializing, setIsInitializing] = useState(true);
  const [backendOfflineError, setBackendOfflineError] = useState<string | null>(null);

  const [resumeSummaries, setResumeSummaries] = useState<ResumeSummary[]>([]);
  const [activeResume, setActiveResume] = useState<ResumeDetail | null>(null);
  const [confirmedRevision, setConfirmedRevision] = useState<ResumeRevision | null>(null);
  const [confirmNotice, setConfirmNotice] = useState<string | null>(null);
  const [confirmError, setConfirmError] = useState<string | null>(null);
  const [isConfirming, setIsConfirming] = useState(false);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [resumeTitle, setResumeTitle] = useState('');
  const [reviewNotes, setReviewNotes] = useState('');
  const [jobDescriptionPreview, setJobDescriptionPreview] = useState('');
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadErrorIsNetwork, setUploadErrorIsNetwork] = useState(false);

  const [localDrafts, setLocalDrafts] = useState<Record<number, string>>({});
  const [serverDrafts, setServerDrafts] = useState<Record<number, string>>({});
  const [pageSaveStates, setPageSaveStates] = useState<Record<number, PageSaveState>>({});
  const [pageSaveErrors, setPageSaveErrors] = useState<Record<number, string | null>>({});
  const [expandedOriginals, setExpandedOriginals] = useState<Record<number, boolean>>({});

  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const [activeInterview, setActiveInterview] = useState<InterviewSession | null>(null);
  const [isLoadingInterview, setIsLoadingInterview] = useState(false);

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const localDraftsRef = useRef<Record<number, string>>({});
  const serverDraftsRef = useRef<Record<number, string>>({});
  const pageSaveStatesRef = useRef<Record<number, PageSaveState>>({});
  const inFlightSavesRef = useRef<Map<number, Promise<boolean>>>(new Map());

  const applyLoadedResume = useCallback((detail: ResumeDetail, revision: ResumeRevision | null) => {
    const nextDrafts: Record<number, string> = {};
    const nextStates: Record<number, PageSaveState> = {};
    const nextErrors: Record<number, string | null> = {};
    for (const page of detail.pages) {
      nextDrafts[page.page_number] = page.draft_text;
      nextStates[page.page_number] = 'idle';
      nextErrors[page.page_number] = null;
    }

    localDraftsRef.current = nextDrafts;
    serverDraftsRef.current = { ...nextDrafts };
    pageSaveStatesRef.current = nextStates;
    inFlightSavesRef.current.clear();
    setActiveResume(detail);
    setLocalDrafts(nextDrafts);
    setServerDrafts({ ...nextDrafts });
    setPageSaveStates(nextStates);
    setPageSaveErrors(nextErrors);
    setExpandedOriginals({});
    setConfirmedRevision(revision);
    setConfirmError(null);
    setConfirmDeleteOpen(false);
    setDeleteError(null);
  }, []);

  const loadResumeWithLatestRevision = useCallback(
    async (resumeId: string) => {
      const detail = await getResume(resumeId);
      let latestRev: ResumeRevision | null = null;
      if (detail.latest_revision_number !== null) {
        latestRev = await getResumeRevision(detail.id, detail.latest_revision_number);
      }
      applyLoadedResume(detail, latestRev);

      if (detail.latest_revision_number !== null) {
        setIsLoadingInterview(true);
        try {
          const interviewList = await listInterviews(detail.id);
          if (interviewList.interviews.length > 0) {
            const restored = await getInterview(interviewList.interviews[0].id);
            setActiveInterview(restored);
          } else {
            setActiveInterview(null);
          }
        } catch {
          setActiveInterview(null);
        } finally {
          setIsLoadingInterview(false);
        }
      } else {
        setActiveInterview(null);
      }
    },
    [applyLoadedResume]
  );

  const restoreExistingSession = useCallback(async () => {
    setIsInitializing(true);
    setBackendOfflineError(null);
    try {
      const listResp = await listResumes();
      setSessionReady(true);
      setResumeSummaries(listResp.resumes);
      if (listResp.resumes.length > 0) {
        await loadResumeWithLatestRevision(listResp.resumes[0].id);
        onRequestOpen();
      }
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 401) {
          setSessionReady(false);
        } else if (err.isNetworkError) {
          setBackendOfflineError(err.detail);
        }
      }
    } finally {
      setIsInitializing(false);
    }
  }, [loadResumeWithLatestRevision, onRequestOpen]);

  const syncSessionAndResumes = useCallback(async () => {
    setIsInitializing(true);
    setBackendOfflineError(null);
    try {
      await bootstrapPracticeSession();
      setSessionReady(true);
      const listResp = await listResumes();
      setResumeSummaries(listResp.resumes);
      if (listResp.resumes.length > 0) {
        await loadResumeWithLatestRevision(listResp.resumes[0].id);
      }
    } catch (err) {
      if (err instanceof ApiError && err.isNetworkError) {
        setBackendOfflineError(err.detail);
      }
    } finally {
      setIsInitializing(false);
    }
  }, [loadResumeWithLatestRevision]);

  useEffect(() => {
    void restoreExistingSession();
  }, [restoreExistingSession]);

  useEffect(() => {
    if (isOpen && !sessionReady && !isInitializing && !backendOfflineError) {
      void syncSessionAndResumes();
    }
  }, [isOpen, sessionReady, isInitializing, backendOfflineError, syncSessionAndResumes]);

  const handleUploadFile = async (fileToUpload: File, titleOverride?: string) => {
    setIsUploading(true);
    setUploadError(null);
    setUploadErrorIsNetwork(false);
    setConfirmNotice(null);

    try {
      await bootstrapPracticeSession();
      setSessionReady(true);
      const uploaded = await uploadResumePdf(fileToUpload, titleOverride ?? resumeTitle);
      setBackendOfflineError(null);
      applyLoadedResume(uploaded, null);
      setActiveInterview(null);
      setSelectedFile(null);
      setResumeTitle('');
      setReviewNotes('');
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
      const listResp = await listResumes();
      setResumeSummaries(listResp.resumes);
    } catch (err) {
      if (err instanceof ApiError) {
        setUploadError(err.detail);
        setUploadErrorIsNetwork(err.isNetworkError);
        if (err.isNetworkError) {
          setSelectedFile(fileToUpload);
        }
      } else {
        setUploadError('Failed to upload the selected PDF. Please verify the file and try again.');
      }
    } finally {
      setIsUploading(false);
    }
  };

  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setUploadError('Choose a text-based PDF file or load the synthetic two-page PDF first.');
      setUploadErrorIsNetwork(false);
      return;
    }
    await handleUploadFile(selectedFile);
  };

  const handleSyntheticUpload = async () => {
    const syntheticFile = createSyntheticTwoPageResumeFile();
    setSelectedFile(syntheticFile);
    await handleUploadFile(syntheticFile, 'Synthetic Two-Page Resume');
  };

  const handleDraftChange = (pageNumber: number, nextValue: string) => {
    localDraftsRef.current = {
      ...localDraftsRef.current,
      [pageNumber]: nextValue,
    };
    setLocalDrafts((prev) => ({
      ...prev,
      [pageNumber]: nextValue,
    }));
    setConfirmNotice(null);
    setConfirmError(null);
    if (pageSaveStatesRef.current[pageNumber] === 'error') {
      pageSaveStatesRef.current = { ...pageSaveStatesRef.current, [pageNumber]: 'idle' };
      setPageSaveStates((prev) => ({ ...prev, [pageNumber]: 'idle' }));
      setPageSaveErrors((prev) => ({ ...prev, [pageNumber]: null }));
    }
  };

  const saveSinglePage = useCallback(
    (pageNumber: number): Promise<boolean> => {
      if (!activeResume) return Promise.resolve(false);

      const existing = inFlightSavesRef.current.get(pageNumber);
      if (existing) {
        return existing;
      }

      const textToSave = localDraftsRef.current[pageNumber] ?? '';
      pageSaveStatesRef.current = { ...pageSaveStatesRef.current, [pageNumber]: 'saving' };
      setPageSaveStates((prev) => ({ ...prev, [pageNumber]: 'saving' }));
      setPageSaveErrors((prev) => ({ ...prev, [pageNumber]: null }));

      const savePromise = (async () => {
        try {
          const updated = await updateResumePageDraft(activeResume.id, pageNumber, textToSave);
          serverDraftsRef.current = {
            ...serverDraftsRef.current,
            [pageNumber]: updated.page.draft_text,
          };
          pageSaveStatesRef.current = { ...pageSaveStatesRef.current, [pageNumber]: 'idle' };
          setServerDrafts((prev) => ({ ...prev, [pageNumber]: updated.page.draft_text }));
          setActiveResume((prev) => {
            if (!prev || prev.id !== activeResume.id) return prev;
            return {
              ...prev,
              status: updated.status,
              pages: prev.pages.map((p) => (p.page_number === pageNumber ? updated.page : p)),
            };
          });
          setPageSaveStates((prev) => ({ ...prev, [pageNumber]: 'idle' }));
          setPageSaveErrors((prev) => ({ ...prev, [pageNumber]: null }));
          return true;
        } catch (err) {
          const detail =
            err instanceof ApiError
              ? err.detail
              : `Could not save Page ${pageNumber}. Your edits are preserved—please retry.`;
          pageSaveStatesRef.current = { ...pageSaveStatesRef.current, [pageNumber]: 'error' };
          setPageSaveStates((prev) => ({ ...prev, [pageNumber]: 'error' }));
          setPageSaveErrors((prev) => ({ ...prev, [pageNumber]: detail }));
          return false;
        } finally {
          inFlightSavesRef.current.delete(pageNumber);
        }
      })();

      inFlightSavesRef.current.set(pageNumber, savePromise);
      return savePromise;
    },
    [activeResume]
  );

  const handleConfirm = async () => {
    if (!activeResume) return;

    setIsConfirming(true);
    setConfirmError(null);
    setConfirmNotice(null);

    try {
      // Wait for any in-flight page saves first.
      const inFlightEntries = Array.from(inFlightSavesRef.current.entries());
      if (inFlightEntries.length > 0) {
        const inFlightResults = await Promise.all(
          inFlightEntries.map(async ([pageNum, promise]) => ({
            pageNum,
            ok: await promise,
          }))
        );
        const failedInFlight = inFlightResults.filter((r) => !r.ok).map((r) => r.pageNum);
        if (failedInFlight.length > 0) {
          setConfirmError(
            `Cannot confirm yet: Page ${failedInFlight.join(', ')} failed to save. Your edits are preserved—retry saving the failed page and confirm again.`
          );
          return;
        }
      }

      // Trigger saves for any remaining dirty or previously failed pages.
      const pagesNeedingSave = activeResume.pages
        .map((p) => p.page_number)
        .filter(
          (pageNum) =>
            (localDraftsRef.current[pageNum] ?? '') !== (serverDraftsRef.current[pageNum] ?? '') ||
            pageSaveStatesRef.current[pageNum] === 'error'
        );

      if (pagesNeedingSave.length > 0) {
        const results = await Promise.all(
          pagesNeedingSave.map(async (pageNum) => ({
            pageNum,
            ok: await saveSinglePage(pageNum),
          }))
        );
        const failedPages = results.filter((r) => !r.ok).map((r) => r.pageNum);
        if (failedPages.length > 0) {
          setConfirmError(
            `Cannot confirm yet: Page ${failedPages.join(', ')} failed to save. Your edits are preserved—retry saving the failed page and confirm again.`
          );
          return;
        }
      }

      // Double-check no page changed mid-flight or remains in error state.
      const stillDirty = activeResume.pages
        .map((p) => p.page_number)
        .filter((pageNum) => inFlightSavesRef.current.has(pageNum));
      if (stillDirty.length > 0) {
        await Promise.all(stillDirty.map((pageNum) => inFlightSavesRef.current.get(pageNum)!));
      }

      const confirmed = await confirmResume(activeResume.id, reviewNotes);
      const savedRevision = await getResumeRevision(
        activeResume.id,
        confirmed.revision.revision_number
      );
      const refreshed = await getResume(activeResume.id);
      applyLoadedResume(refreshed, savedRevision);
      setConfirmNotice(
        confirmed.created_new_revision
          ? `Confirmed Revision #${savedRevision.revision_number} saved to PostgreSQL.`
          : `No new edits since Revision #${savedRevision.revision_number}; keeping existing confirmed revision.`
      );
      const listResp = await listResumes();
      setResumeSummaries(listResp.resumes);
    } catch (err) {
      if (err instanceof ApiError) {
        setConfirmError(err.detail);
      } else {
        setConfirmError('Could not confirm the resume. Please retry.');
      }
    } finally {
      setIsConfirming(false);
    }
  };

  const handleDeleteResume = async () => {
    if (!activeResume) return;
    setIsDeleting(true);
    setDeleteError(null);
    try {
      await deleteResume(activeResume.id);
      const listResp = await listResumes();
      setResumeSummaries(listResp.resumes);
      if (listResp.resumes.length > 0) {
        await loadResumeWithLatestRevision(listResp.resumes[0].id);
      } else {
        localDraftsRef.current = {};
        inFlightSavesRef.current.clear();
        setActiveResume(null);
        setLocalDrafts({});
        setServerDrafts({});
        setConfirmedRevision(null);
        setConfirmNotice(null);
        setConfirmError(null);
        setConfirmDeleteOpen(false);
        setActiveInterview(null);
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setDeleteError(err.detail);
      } else {
        setDeleteError('Failed to delete the resume. Please retry.');
      }
    } finally {
      setIsDeleting(false);
    }
  };

  if (!isOpen) {
    return null;
  }

  return (
    <section
      id="practice-review"
      aria-labelledby="practice-review-heading"
      className="py-16 sm:py-24 px-4 sm:px-6 border-t border-white/10 bg-[#05070c]"
    >
      <div className="max-w-5xl mx-auto space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/15 border border-blue-400/30 text-blue-300 text-xs font-bold uppercase tracking-wider mb-3">
              <Sparkles className="w-3.5 h-3.5" />
              Local Practice Mode • FastAPI + PostgreSQL
            </div>
            <h2
              id="practice-review-heading"
              className="text-2xl sm:text-4xl font-black tracking-tight text-white"
            >
              Upload &amp; Review Your Resume
            </h2>
            <p className="text-sm sm:text-base text-gray-400 mt-1">
              Extract numbered pages from a text-based PDF, verify or correct each page, and save an immutable revision for local interview practice.
            </p>
          </div>
          {sessionReady && (
            <span className="self-start sm:self-auto text-xs font-semibold px-3 py-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
              Anonymous browser session active
            </span>
          )}
        </div>

        {backendOfflineError && (
          <div
            role="alert"
            className="rounded-2xl border border-amber-500/40 bg-amber-500/10 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-amber-100"
          >
            <div className="flex items-start gap-3">
              <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
              <div>
                <p className="text-sm font-bold">Local FastAPI backend unreachable</p>
                <p className="text-xs text-amber-200/90 mt-0.5">{backendOfflineError}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => void syncSessionAndResumes()}
              className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-full bg-amber-400 text-black text-xs font-bold hover:bg-amber-300 transition-colors shrink-0"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              Retry connection
            </button>
          </div>
        )}

        {/* Upload & Synthetic Option */}
        <div className="rounded-3xl border border-white/10 bg-white/[0.03] p-5 sm:p-6 space-y-5">
          <form onSubmit={handleUploadSubmit} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label
                  htmlFor="resume-title-input"
                  className="block text-xs font-bold uppercase tracking-wider text-gray-300 mb-2"
                >
                  Resume title (optional)
                </label>
                <input
                  id="resume-title-input"
                  type="text"
                  value={resumeTitle}
                  onChange={(e) => setResumeTitle(e.target.value)}
                  placeholder="e.g. Backend Engineer Resume"
                  maxLength={255}
                  className="w-full rounded-xl border border-white/15 bg-black/50 px-3.5 py-2.5 text-sm text-white placeholder:text-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-400"
                />
              </div>

              <div>
                <label
                  htmlFor="resume-pdf-input"
                  className="block text-xs font-bold uppercase tracking-wider text-gray-300 mb-2"
                >
                  Resume PDF file
                </label>
                <input
                  ref={fileInputRef}
                  id="resume-pdf-input"
                  type="file"
                  accept="application/pdf,.pdf"
                  onChange={(e) => {
                    const nextFile = e.target.files?.[0] ?? null;
                    setSelectedFile(nextFile);
                    setUploadError(null);
                    setUploadErrorIsNetwork(false);
                  }}
                  className="block w-full text-xs sm:text-sm text-gray-300 file:mr-3 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-xs file:font-bold file:bg-white file:text-black hover:file:bg-gray-200 cursor-pointer"
                />
                <p className="text-xs text-gray-400 mt-1.5">
                  PDF only • Max 5 MiB • Max 15 pages • Raw PDF bytes are discarded after parsing
                </p>
              </div>
            </div>

            <div className="flex flex-col sm:flex-row flex-wrap items-stretch sm:items-center gap-3 pt-1">
              <button
                type="submit"
                disabled={isUploading}
                className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full bg-blue-600 hover:bg-blue-500 disabled:opacity-60 text-white text-sm font-bold transition-colors"
              >
                {isUploading ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    Uploading &amp; parsing...
                  </>
                ) : (
                  <>
                    <Upload className="w-4 h-4" />
                    Upload selected PDF
                  </>
                )}
              </button>

              <button
                type="button"
                disabled={isUploading}
                onClick={() => void handleSyntheticUpload()}
                className="inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-full border border-white/20 bg-white/5 hover:bg-white/10 disabled:opacity-60 text-white text-sm font-bold transition-colors"
              >
                <FileText className="w-4 h-4 text-blue-300" />
                Use synthetic two-page PDF
              </button>
            </div>
          </form>

          {uploadError && (
            <div
              role="alert"
              className="rounded-2xl border border-red-500/40 bg-red-500/10 p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-red-100"
            >
              <p className="text-sm">{uploadError}</p>
              {uploadErrorIsNetwork && selectedFile && (
                <button
                  type="button"
                  onClick={() => void handleUploadFile(selectedFile)}
                  className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-full bg-red-400 text-black text-xs font-bold hover:bg-red-300 transition-colors shrink-0"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                  Retry upload
                </button>
              )}
            </div>
          )}

          {/* Optional job description (explicitly local-only, not persisted by current API) */}
          <div className="pt-4 border-t border-white/10">
            <label
              htmlFor="job-description-input"
              className="block text-xs font-bold uppercase tracking-wider text-gray-300 mb-1.5"
            >
              Target job description (optional — local preview only)
            </label>
            <textarea
              id="job-description-input"
              rows={2}
              value={jobDescriptionPreview}
              onChange={(e) => setJobDescriptionPreview(e.target.value)}
              placeholder="Paste role expectations here to cross-check your resume edits..."
              className="w-full rounded-xl border border-white/15 bg-black/40 px-3.5 py-2.5 text-sm text-white placeholder:text-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-400"
            />
            <p className="text-xs text-gray-400 mt-1">
              Note: This field stays in memory for your review session only — the current resume API has no field for persisting job descriptions.
            </p>
          </div>
        </div>

        {/* Saved Resume Selector (if multiple) */}
        {resumeSummaries.length > 1 && (
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-bold uppercase tracking-wider text-gray-400 mr-1">
              Your session resumes:
            </span>
            {resumeSummaries.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => void loadResumeWithLatestRevision(item.id)}
                className={`px-3.5 py-1.5 rounded-full text-xs font-bold border transition-colors ${
                  activeResume?.id === item.id
                    ? 'bg-white text-black border-white'
                    : 'bg-white/5 text-gray-300 border-white/15 hover:bg-white/10'
                }`}
              >
                {item.title} ({item.page_count}p)
              </button>
            ))}
          </div>
        )}

        {isInitializing && !activeResume && (
          <div className="rounded-2xl border border-white/10 bg-white/[0.02] p-6 text-sm text-gray-300 flex items-center gap-2.5">
            <Loader2 className="w-4 h-4 animate-spin text-blue-400" />
            Checking anonymous browser session for saved resumes...
          </div>
        )}

        {/* Active Resume Page-by-Page Review */}
        {activeResume && (
          <div className="rounded-3xl border border-white/15 bg-white/[0.03] p-5 sm:p-6 space-y-6">
            <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-4 pb-4 border-b border-white/10">
              <div>
                <div className="flex flex-wrap items-center gap-2 mb-1.5">
                  <span
                    className={`text-xs font-bold px-2.5 py-1 rounded-full border ${
                      activeResume.status === 'confirmed'
                        ? 'bg-emerald-500/15 border-emerald-400/30 text-emerald-300'
                        : 'bg-blue-500/15 border-blue-400/30 text-blue-300'
                    }`}
                  >
                    {activeResume.status === 'confirmed' ? 'Confirmed' : 'Draft'}
                  </span>
                  <span className="text-xs text-gray-400">
                    {activeResume.page_count} {activeResume.page_count === 1 ? 'page' : 'pages'}
                  </span>
                  {activeResume.latest_revision_number !== null && (
                    <span className="text-xs font-mono text-gray-300 px-2.5 py-0.5 rounded-full bg-white/5 border border-white/10">
                      Revision #{activeResume.latest_revision_number}
                    </span>
                  )}
                </div>
                <h3 className="text-xl sm:text-2xl font-black text-white">{activeResume.title}</h3>
              </div>

              <button
                type="button"
                onClick={() => {
                  setConfirmDeleteOpen(true);
                  setDeleteError(null);
                }}
                className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-full border border-red-400/30 bg-red-500/10 hover:bg-red-500/20 text-red-200 text-xs font-bold transition-colors self-start"
              >
                <Trash2 className="w-3.5 h-3.5" />
                Delete resume
              </button>
            </div>

            {confirmDeleteOpen && (
              <div
                role="region"
                aria-label="Confirm resume deletion"
                className="rounded-2xl border border-red-500/40 bg-red-950/40 p-4 space-y-3"
              >
                <p className="text-sm font-bold text-red-100">Delete &ldquo;{activeResume.title}&rdquo;?</p>
                <p className="text-xs sm:text-sm text-red-200/90">
                  Deleting this resume permanently removes its extracted pages, all saved revisions, and any linked interview history from PostgreSQL.
                </p>
                {deleteError && <p className="text-xs text-red-300 font-semibold">{deleteError}</p>}
                <div className="flex flex-wrap gap-3">
                  <button
                    type="button"
                    disabled={isDeleting}
                    onClick={() => void handleDeleteResume()}
                    className="px-4 py-2 rounded-full bg-red-500 hover:bg-red-400 disabled:opacity-60 text-white text-xs font-bold transition-colors"
                  >
                    {isDeleting ? 'Deleting...' : 'Confirm delete'}
                  </button>
                  <button
                    type="button"
                    disabled={isDeleting}
                    onClick={() => setConfirmDeleteOpen(false)}
                    className="px-4 py-2 rounded-full border border-white/20 text-gray-200 hover:bg-white/10 text-xs font-semibold transition-colors"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            )}

            {activeResume.warnings.length > 0 && (
              <div
                role="status"
                className="rounded-2xl border border-amber-500/40 bg-amber-500/10 p-4 space-y-1 text-amber-100"
              >
                <div className="flex items-center gap-2 text-sm font-bold">
                  <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
                  Blank page warning
                </div>
                <ul className="list-disc list-inside text-xs sm:text-sm text-amber-200/90">
                  {activeResume.warnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              </div>
            )}

            {/* Page Editors */}
            <div className="space-y-4">
              {activeResume.pages.map((page) => {
                const currentText = localDrafts[page.page_number] ?? page.draft_text;
                const savedText = serverDrafts[page.page_number] ?? page.draft_text;
                const isDirty = currentText !== savedText;
                const saveState = pageSaveStates[page.page_number] ?? 'idle';
                const saveError = pageSaveErrors[page.page_number];
                const isCompareOpen = Boolean(expandedOriginals[page.page_number]);

                return (
                  <article
                    key={page.page_number}
                    aria-label={`Page ${page.page_number} review`}
                    className="rounded-2xl border border-white/10 bg-black/40 p-4 sm:p-5 space-y-3"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <h4 className="text-sm sm:text-base font-bold text-white">
                          Page {page.page_number}
                        </h4>
                        {page.is_blank && (
                          <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-amber-500/15 border border-amber-400/30 text-amber-300">
                            Blank page
                          </span>
                        )}
                        {isDirty && (
                          <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-yellow-500/15 border border-yellow-400/30 text-yellow-200">
                            Unsaved changes
                          </span>
                        )}
                        {!isDirty && currentText !== page.extracted_text && (
                          <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-blue-500/15 border border-blue-400/30 text-blue-200">
                            Edited from original
                          </span>
                        )}
                        {saveState === 'saving' && (
                          <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-blue-300">
                            <Loader2 className="w-3 h-3 animate-spin" />
                            Saving...
                          </span>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          aria-expanded={isCompareOpen}
                          onClick={() =>
                            setExpandedOriginals((prev) => ({
                              ...prev,
                              [page.page_number]: !prev[page.page_number],
                            }))
                          }
                          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-white/15 bg-white/5 hover:bg-white/10 text-xs font-semibold text-gray-200 transition-colors"
                        >
                          {isCompareOpen ? (
                            <>
                              <ChevronUp className="w-3.5 h-3.5" />
                              Hide original
                            </>
                          ) : (
                            <>
                              <ChevronDown className="w-3.5 h-3.5" />
                              Compare original
                            </>
                          )}
                        </button>

                        <button
                          type="button"
                          disabled={saveState === 'saving' || (!isDirty && saveState !== 'error')}
                          onClick={() => void saveSinglePage(page.page_number)}
                          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-white text-black hover:bg-gray-200 disabled:opacity-40 text-xs font-bold transition-colors"
                        >
                          {saveState === 'error'
                            ? `Retry save page ${page.page_number}`
                            : `Save page ${page.page_number}`}
                        </button>
                      </div>
                    </div>

                    <div>
                      <label
                        htmlFor={`page-draft-${page.page_number}`}
                        className="sr-only"
                      >
                        Page {page.page_number} draft text
                      </label>
                      <textarea
                        id={`page-draft-${page.page_number}`}
                        aria-label={`Page ${page.page_number} draft text`}
                        rows={4}
                        value={currentText}
                        onChange={(e) => handleDraftChange(page.page_number, e.target.value)}
                        onBlur={() => {
                          if (
                            (localDraftsRef.current[page.page_number] ?? '') !==
                            (serverDrafts[page.page_number] ?? '')
                          ) {
                            void saveSinglePage(page.page_number);
                          }
                        }}
                        className="w-full rounded-xl border border-white/15 bg-[#0a0c12] px-3.5 py-2.5 text-sm text-white font-mono leading-relaxed focus:outline-none focus:ring-2 focus:ring-blue-400"
                      />
                    </div>

                    {saveState === 'error' && saveError && (
                      <div
                        role="alert"
                        className="rounded-xl border border-red-500/40 bg-red-500/10 p-3 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs text-red-100"
                      >
                        <span>
                          Page {page.page_number} failed to save: {saveError}
                        </span>
                        <button
                          type="button"
                          onClick={() => void saveSinglePage(page.page_number)}
                          className="inline-flex items-center justify-center gap-1.5 px-3 py-1.5 rounded-full bg-red-400 text-black font-bold hover:bg-red-300 transition-colors shrink-0"
                        >
                          <RefreshCw className="w-3 h-3" />
                          Retry page {page.page_number}
                        </button>
                      </div>
                    )}

                    {isCompareOpen && (
                      <div className="rounded-xl border border-white/10 bg-white/[0.02] p-3 space-y-1">
                        <p className="text-[11px] font-bold uppercase tracking-wider text-gray-400">
                          Original PDF extraction (Page {page.page_number})
                        </p>
                        <pre className="text-xs text-gray-300 font-mono whitespace-pre-wrap break-words">
                          {page.extracted_text || 'No extractable text on this page.'}
                        </pre>
                      </div>
                    )}
                  </article>
                );
              })}
            </div>

            {/* Confirmation Controls */}
            <div className="pt-4 border-t border-white/10 space-y-4">
              <div className="flex flex-col sm:flex-row gap-3 sm:items-end">
                <div className="flex-1">
                  <label
                    htmlFor="review-notes-input"
                    className="block text-xs font-bold uppercase tracking-wider text-gray-300 mb-1.5"
                  >
                    Revision notes (optional)
                  </label>
                  <input
                    id="review-notes-input"
                    type="text"
                    value={reviewNotes}
                    onChange={(e) => setReviewNotes(e.target.value)}
                    placeholder="e.g. Verified project counts on page 2"
                    maxLength={2000}
                    className="w-full rounded-xl border border-white/15 bg-black/50 px-3.5 py-2.5 text-sm text-white placeholder:text-gray-500 focus:outline-none focus:ring-2 focus:ring-blue-400"
                  />
                </div>

                <button
                  type="button"
                  disabled={isConfirming}
                  onClick={() => void handleConfirm()}
                  className="inline-flex items-center justify-center gap-2 px-6 py-3 rounded-full bg-emerald-500 hover:bg-emerald-400 disabled:opacity-60 text-black text-sm font-black transition-colors shrink-0"
                >
                  {isConfirming ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      Saving &amp; confirming...
                    </>
                  ) : (
                    <>
                      <FileCheck2 className="w-4 h-4" />
                      Confirm reviewed resume
                    </>
                  )}
                </button>
              </div>

              {confirmError && (
                <div
                  role="alert"
                  className="rounded-2xl border border-red-500/40 bg-red-500/10 p-4 text-sm text-red-100"
                >
                  {confirmError}
                </div>
              )}

              {confirmNotice && (
                <div
                  role="status"
                  aria-live="polite"
                  className="rounded-2xl border border-emerald-500/40 bg-emerald-500/10 p-4 text-sm text-emerald-100 flex items-center gap-2.5"
                >
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span>{confirmNotice}</span>
                </div>
              )}

              {confirmedRevision && !confirmError && (
                <div
                  aria-label={`Confirmed revision ${confirmedRevision.revision_number}`}
                  className="rounded-2xl border border-emerald-500/30 bg-black/50 p-4 sm:p-5 space-y-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                      <h4 className="text-sm sm:text-base font-bold text-white">
                        Confirmed Revision #{confirmedRevision.revision_number}
                      </h4>
                    </div>
                    {confirmedRevision.review_notes && (
                      <span className="text-xs text-gray-400">
                        Notes: {confirmedRevision.review_notes}
                      </span>
                    )}
                  </div>

                  <div className="space-y-2">
                    {confirmedRevision.pages.map((revPage) => (
                      <div
                        key={revPage.page_number}
                        className="rounded-xl border border-white/10 bg-white/[0.02] p-3"
                      >
                        <p className="text-[11px] font-bold uppercase tracking-wider text-emerald-300 mb-1">
                          Confirmed Page {revPage.page_number}
                        </p>
                        <pre className="text-xs sm:text-sm text-gray-200 font-mono whitespace-pre-wrap break-words">
                          {revPage.text || '(blank page)'}
                        </pre>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {(confirmedRevision !== null || activeInterview !== null) && !confirmError && (
              <PracticeInterviewPanel
                resumeId={activeResume.id}
                confirmedRevision={confirmedRevision}
                initialJobDescription={jobDescriptionPreview}
                interviewSession={activeInterview}
                isLoadingSession={isLoadingInterview}
                onSessionChange={setActiveInterview}
              />
            )}
          </div>
        )}
      </div>
    </section>
  );
};

export default ResumeReviewWorkspace;
