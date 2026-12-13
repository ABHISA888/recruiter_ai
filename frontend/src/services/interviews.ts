import { requestJson } from './apiClient';

export interface InterviewAnswer {
  id: string;
  answer_text: string;
  created_at: string;
}

export interface InterviewTurn {
  id: string;
  turn_number: number;
  prompt_text: string;
  source_quote: string | null;
  page: number | null;
  model: string | null;
  created_at: string;
  answer: InterviewAnswer | null;
}

export interface InterviewFeedbackItem {
  text: string;
  turn_number: number;
  question_id: string;
  answer_id: string;
}

export interface InterviewFeedback {
  strength: InterviewFeedbackItem;
  suggestion: InterviewFeedbackItem;
}

export interface InterviewSession {
  id: string;
  resume_id: string;
  resume_revision_id: string;
  revision_number: number;
  job_title: string | null;
  job_description: string | null;
  target_role: string;
  status: 'in_progress' | 'completed' | 'abandoned' | string;
  total_questions: number;
  answered_count: number;
  current_question: InterviewTurn | null;
  needs_retry: boolean;
  turns: InterviewTurn[];
  feedback: InterviewFeedback | null;
  started_at: string;
  completed_at: string | null;
}

export interface InterviewSummary {
  id: string;
  resume_id: string;
  resume_revision_id: string;
  revision_number: number;
  target_role: string;
  status: string;
  answered_count: number;
  total_questions: number;
  needs_retry: boolean;
  started_at: string;
  completed_at: string | null;
}

export interface InterviewListResponse {
  interviews: InterviewSummary[];
}

export interface StartInterviewPayload {
  resume_id: string;
  revision_number: number;
  job_title?: string;
  job_description?: string;
}

export interface SubmitInterviewAnswerPayload {
  answer_text: string;
  question_id?: string;
  idempotency_key?: string;
}

export function startInterview(payload: StartInterviewPayload): Promise<InterviewSession> {
  return requestJson<InterviewSession>('/api/interviews', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function listInterviews(resumeId?: string): Promise<InterviewListResponse> {
  const query = resumeId ? `?resume_id=${encodeURIComponent(resumeId)}` : '';
  return requestJson<InterviewListResponse>(`/api/interviews${query}`, {
    method: 'GET',
  });
}

export function getInterview(interviewId: string): Promise<InterviewSession> {
  return requestJson<InterviewSession>(`/api/interviews/${encodeURIComponent(interviewId)}`, {
    method: 'GET',
  });
}

export function submitInterviewAnswer(
  interviewId: string,
  payload: SubmitInterviewAnswerPayload
): Promise<InterviewSession> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
  };
  if (payload.idempotency_key) {
    headers['Idempotency-Key'] = payload.idempotency_key;
  }

  return requestJson<InterviewSession>(
    `/api/interviews/${encodeURIComponent(interviewId)}/answers`,
    {
      method: 'POST',
      headers,
      body: JSON.stringify(payload),
    }
  );
}

export function retryInterviewGeneration(interviewId: string): Promise<InterviewSession> {
  return requestJson<InterviewSession>(
    `/api/interviews/${encodeURIComponent(interviewId)}/retry`,
    {
      method: 'POST',
    }
  );
}
