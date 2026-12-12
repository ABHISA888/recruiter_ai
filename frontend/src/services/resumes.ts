export interface SessionStatus {
  session_active: boolean;
}

export interface ResumePage {
  page_number: number;
  extracted_text: string;
  draft_text: string;
  is_blank: boolean;
  is_modified: boolean;
}

export interface RevisionPage {
  page_number: number;
  text: string;
}

export interface ResumeRevision {
  id: string;
  revision_number: number;
  reviewed_text: string;
  review_notes: string | null;
  pages: RevisionPage[];
  created_at: string;
}

export interface ResumeSummary {
  id: string;
  title: string;
  status: 'draft' | 'confirmed' | string;
  page_count: number;
  latest_revision_number: number | null;
  created_at: string;
  updated_at: string;
}

export interface ResumeListResponse {
  resumes: ResumeSummary[];
}

export interface ResumeDetail {
  id: string;
  title: string;
  status: 'draft' | 'confirmed' | string;
  page_count: number;
  warnings: string[];
  pages: ResumePage[];
  latest_revision_number: number | null;
  revisions: ResumeRevision[];
  created_at: string;
  updated_at: string;
}

export interface UpdatePageDraftResponse {
  resume_id: string;
  status: 'draft' | 'confirmed' | string;
  page: ResumePage;
}

export interface ConfirmResumeResponse {
  resume_id: string;
  status: 'confirmed' | string;
  created_new_revision: boolean;
  revision: ResumeRevision;
}

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;
  readonly isNetworkError: boolean;

  constructor(status: number, detail: string, isNetworkError = false) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
    this.isNetworkError = isNetworkError;
  }
}

async function extractErrorDetail(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: unknown };
    if (typeof payload.detail === 'string' && payload.detail.trim()) {
      return payload.detail;
    }
    if (Array.isArray(payload.detail) && payload.detail.length > 0) {
      const first = payload.detail[0] as { msg?: unknown };
      if (typeof first?.msg === 'string' && first.msg.trim()) {
        return first.msg;
      }
    }
  } catch {
    // Ignore non-JSON error bodies and fall back to status text.
  }
  return response.statusText || `Request failed with status ${response.status}.`;
}

async function requestJson<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      ...init,
      credentials: 'include',
    });
  } catch {
    throw new ApiError(
      0,
      'Unable to connect to the local FastAPI backend. Make sure the backend server is running and retry.',
      true
    );
  }

  if (!response.ok) {
    const detail = await extractErrorDetail(response);
    throw new ApiError(response.status, detail, false);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export function bootstrapPracticeSession(): Promise<SessionStatus> {
  return requestJson<SessionStatus>('/api/sessions', {
    method: 'POST',
  });
}

export function listResumes(): Promise<ResumeListResponse> {
  return requestJson<ResumeListResponse>('/api/resumes', {
    method: 'GET',
  });
}

export function uploadResumePdf(file: File, title?: string): Promise<ResumeDetail> {
  const formData = new FormData();
  formData.append('file', file);
  const trimmedTitle = title?.trim();
  if (trimmedTitle) {
    formData.append('title', trimmedTitle);
  }

  return requestJson<ResumeDetail>('/api/resumes', {
    method: 'POST',
    body: formData,
  });
}

export function getResume(resumeId: string): Promise<ResumeDetail> {
  return requestJson<ResumeDetail>(`/api/resumes/${encodeURIComponent(resumeId)}`, {
    method: 'GET',
  });
}

export function updateResumePageDraft(
  resumeId: string,
  pageNumber: number,
  draftText: string
): Promise<UpdatePageDraftResponse> {
  return requestJson<UpdatePageDraftResponse>(
    `/api/resumes/${encodeURIComponent(resumeId)}/pages/${pageNumber}`,
    {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ draft_text: draftText }),
    }
  );
}

export function confirmResume(
  resumeId: string,
  reviewNotes?: string | null
): Promise<ConfirmResumeResponse> {
  const trimmedNotes = reviewNotes?.trim();
  const hasBody = trimmedNotes !== undefined && trimmedNotes.length > 0;

  return requestJson<ConfirmResumeResponse>(
    `/api/resumes/${encodeURIComponent(resumeId)}/confirm`,
    {
      method: 'POST',
      headers: hasBody ? { 'Content-Type': 'application/json' } : undefined,
      body: hasBody ? JSON.stringify({ review_notes: trimmedNotes }) : undefined,
    }
  );
}

export function getResumeRevision(
  resumeId: string,
  revisionNumber: number
): Promise<ResumeRevision> {
  return requestJson<ResumeRevision>(
    `/api/resumes/${encodeURIComponent(resumeId)}/revisions/${revisionNumber}`,
    {
      method: 'GET',
    }
  );
}

export function deleteResume(resumeId: string): Promise<void> {
  return requestJson<void>(`/api/resumes/${encodeURIComponent(resumeId)}`, {
    method: 'DELETE',
  });
}
