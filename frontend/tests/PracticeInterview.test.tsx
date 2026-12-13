import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import App from '../src/App';

interface Deferred<T> {
  promise: Promise<T>;
  resolve: (value: T) => void;
}

function createDeferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

function buildResumeFixtures() {
  const resumeId = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
  const revisionId = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb';
  const interviewId = 'cccccccc-cccc-4ccc-8ccc-cccccccccccc';

  const resume = {
    id: resumeId,
    title: 'Synthetic Two-Page Resume',
    status: 'confirmed',
    page_count: 2,
    warnings: [],
    pages: [
      {
        page_number: 1,
        extracted_text: 'Built FastAPI backends and PostgreSQL schemas',
        draft_text: 'Built FastAPI backends and PostgreSQL schemas',
        is_blank: false,
        is_modified: false,
      },
      {
        page_number: 2,
        extracted_text: 'Maintained 2 release verification scripts',
        draft_text: 'Maintained 2 release verification scripts',
        is_blank: false,
        is_modified: false,
      },
    ],
    latest_revision_number: 1,
    revisions: [
      {
        id: revisionId,
        revision_number: 1,
        reviewed_text:
          'Built FastAPI backends and PostgreSQL schemas\n\nMaintained 2 release verification scripts',
        review_notes: null,
        pages: [
          { page_number: 1, text: 'Built FastAPI backends and PostgreSQL schemas' },
          { page_number: 2, text: 'Maintained 2 release verification scripts' },
        ],
        created_at: '2026-12-13T12:00:00Z',
      },
    ],
    created_at: '2026-12-13T12:00:00Z',
    updated_at: '2026-12-13T12:00:00Z',
  };

  return { resumeId, revisionId, interviewId, resume, revision: resume.revisions[0] };
}

describe('Practice interview UI (issue #11)', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('completes a three-question interview from synthetic upload with expandable source quote, double-click guard, and final feedback', async () => {
    const { resumeId, revisionId, interviewId, resume, revision } = buildResumeFixtures();
    const deferredStart = createDeferred<Response>();
    const deferredA1 = createDeferred<Response>();

    let startCalls = 0;
    const answerCalls: Array<{ question_id?: string; answer_text: string; idempotency_key?: string }> = [];
    let currentSessionState: Record<string, unknown> | null = null;

    const q1 = {
      id: '11111111-1111-4111-8111-000000000001',
      turn_number: 1,
      prompt_text: 'How did you structure your FastAPI backends?',
      source_quote: 'Built FastAPI backends and PostgreSQL schemas',
      page: 1,
      model: 'qwen2.5:3b',
      created_at: '2026-12-13T12:01:00Z',
      answer: null,
    };
    const q2 = {
      id: '11111111-1111-4111-8111-000000000002',
      turn_number: 2,
      prompt_text: 'How did you test your PostgreSQL schemas?',
      source_quote: 'Built FastAPI backends and PostgreSQL schemas',
      page: 1,
      model: 'qwen2.5:3b',
      created_at: '2026-12-13T12:02:00Z',
      answer: null,
    };
    const q3 = {
      id: '11111111-1111-4111-8111-000000000003',
      turn_number: 3,
      prompt_text: 'What did your 2 release verification scripts check?',
      source_quote: 'Maintained 2 release verification scripts',
      page: 2,
      model: 'qwen2.5:3b',
      created_at: '2026-12-13T12:03:00Z',
      answer: null,
    };

    const baseSession = {
      id: interviewId,
      resume_id: resumeId,
      resume_revision_id: revisionId,
      revision_number: 1,
      job_title: 'Backend Engineer',
      job_description: null,
      target_role: 'Backend Engineer',
      status: 'in_progress',
      total_questions: 3,
      answered_count: 0,
      current_question: q1,
      needs_retry: false,
      turns: [q1],
      feedback: null,
      started_at: '2026-12-13T12:01:00Z',
      completed_at: null,
    };

    let hasUploaded = false;
    let isConfirmed = false;

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        expect(init?.credentials).toBe('include');
        const url = String(input);
        const method = init?.method ?? 'GET';

        if (url === '/api/resumes' && method === 'GET') {
          return jsonResponse({
            resumes: hasUploaded
              ? [
                  {
                    id: resumeId,
                    title: resume.title,
                    status: isConfirmed ? 'confirmed' : 'draft',
                    page_count: 2,
                    latest_revision_number: isConfirmed ? 1 : null,
                    created_at: resume.created_at,
                    updated_at: resume.updated_at,
                  },
                ]
              : [],
          });
        }
        if (url === '/api/sessions' && method === 'POST') {
          return jsonResponse({ session_active: true }, 201);
        }
        if (url === '/api/resumes' && method === 'POST') {
          hasUploaded = true;
          return jsonResponse({ ...resume, status: 'draft', latest_revision_number: null, revisions: [] }, 201);
        }
        if (url === `/api/resumes/${resumeId}/confirm` && method === 'POST') {
          isConfirmed = true;
          return jsonResponse({
            resume_id: resumeId,
            status: 'confirmed',
            created_new_revision: true,
            revision,
          });
        }
        if (url === `/api/resumes/${resumeId}/revisions/1` && method === 'GET') {
          return jsonResponse(revision);
        }
        if (url === `/api/resumes/${resumeId}` && method === 'GET') {
          return jsonResponse(resume);
        }
        if (url === `/api/interviews?resume_id=${resumeId}` && method === 'GET') {
          return jsonResponse({ interviews: currentSessionState ? [currentSessionState] : [] });
        }
        if (url === '/api/interviews' && method === 'POST') {
          startCalls += 1;
          return deferredStart.promise;
        }
        if (url === `/api/interviews/${interviewId}/answers` && method === 'POST') {
          const parsed = JSON.parse(String(init?.body)) as {
            question_id?: string;
            answer_text: string;
            idempotency_key?: string;
          };
          answerCalls.push(parsed);

          if (parsed.question_id === q1.id) {
            return deferredA1.promise;
          }
          if (parsed.question_id === q2.id) {
            const a1 = { id: 'a1', answer_text: answerCalls[0].answer_text, created_at: '2026-12-13T12:01:30Z' };
            const a2 = { id: 'a2', answer_text: parsed.answer_text, created_at: '2026-12-13T12:02:30Z' };
            currentSessionState = {
              ...baseSession,
              answered_count: 2,
              current_question: q3,
              turns: [{ ...q1, answer: a1 }, { ...q2, answer: a2 }, q3],
            };
            return jsonResponse(currentSessionState);
          }
          if (parsed.question_id === q3.id) {
            const a1 = { id: 'a1', answer_text: answerCalls[0].answer_text, created_at: '2026-12-13T12:01:30Z' };
            const a2 = { id: 'a2', answer_text: answerCalls[1].answer_text, created_at: '2026-12-13T12:02:30Z' };
            const a3 = { id: 'a3', answer_text: parsed.answer_text, created_at: '2026-12-13T12:03:30Z' };
            currentSessionState = {
              ...baseSession,
              status: 'completed',
              answered_count: 3,
              current_question: null,
              turns: [{ ...q1, answer: a1 }, { ...q2, answer: a2 }, { ...q3, answer: a3 }],
              feedback: {
                strength: {
                  text: 'Clear separation of Pydantic schemas and PostgreSQL persistence in turn 1.',
                  turn_number: 1,
                  question_id: q1.id,
                  answer_id: 'a1',
                },
                suggestion: {
                  text: 'Add specific migration rollback verification checks in turn 2.',
                  turn_number: 2,
                  question_id: q2.id,
                  answer_id: 'a2',
                },
              },
              completed_at: '2026-12-13T12:03:35Z',
            };
            return jsonResponse(currentSessionState);
          }
        }
        throw new Error(`Unexpected fetch: ${method} ${url}`);
      })
    );

    render(<App practiceModeEnabled={true} />);
    await screen.findByRole('heading', { name: /Every Hire,\s*Faster and Better/i });

    // Confirm AISimulator sample is visibly scripted
    expect(screen.getByText('● Scripted Sample')).toBeInTheDocument();

    fireEvent.click(screen.getAllByRole('button', { name: 'Upload my resume' })[0]);
    fireEvent.click(await screen.findByRole('button', { name: 'Use synthetic two-page PDF' }));
    await screen.findByLabelText('Page 1 draft text');

    fireEvent.click(screen.getByRole('button', { name: 'Confirm reviewed resume' }));
    await screen.findByRole('heading', { name: 'Confirmed Revision #1' });

    const roleInput = screen.getByLabelText('Target role (optional)');
    fireEvent.change(roleInput, { target: { value: 'Backend Engineer' } });

    // Rapid double-click on Start practice interview fires only once
    const startBtn = screen.getByRole('button', { name: 'Start practice interview' });
    fireEvent.click(startBtn);
    fireEvent.click(startBtn);
    expect(startCalls).toBe(1);

    currentSessionState = baseSession;
    deferredStart.resolve(jsonResponse(baseSession, 201));

    await screen.findByText('How did you structure your FastAPI backends?');
    const progressNav = screen.getByRole('navigation', { name: 'Interview question progress' });
    expect(within(progressNav).getByText('(current)')).toBeInTheDocument();
    expect(screen.getAllByText('Question 1 of 3').length).toBeGreaterThanOrEqual(1);

    // Expand source quote and page inside the interview section
    const interviewSection = screen
      .getByRole('heading', { name: 'Practice Interview' })
      .closest('section')!;
    const sourceSummary = within(interviewSection).getByText('View resume source (Page 1)');
    fireEvent.click(sourceSummary);
    const detailsEl = sourceSummary.closest('details')!;
    expect(detailsEl).toHaveAttribute('open');
    expect(
      within(detailsEl).getByText(/Built FastAPI backends and PostgreSQL schemas/)
    ).toBeInTheDocument();

    // Empty submit validates without calling API
    fireEvent.click(screen.getByRole('button', { name: 'Submit answer' }));
    expect(await screen.findByText('Please type an answer before submitting.')).toBeInTheDocument();
    expect(answerCalls).toHaveLength(0);

    // Type Answer 1 and double-click Submit while request is in flight
    const textarea = screen.getByLabelText('Your answer for Question 1 of 3');
    fireEvent.change(textarea, { target: { value: 'Used Pydantic routers and SQLAlchemy models.' } });
    const submitBtn = screen.getByRole('button', { name: 'Submit answer' });
    fireEvent.click(submitBtn);
    fireEvent.click(submitBtn);
    fireEvent.keyDown(textarea, { key: 'Enter', ctrlKey: true });

    await waitFor(() => expect(answerCalls).toHaveLength(1));
    expect(submitBtn).toBeDisabled();

    const a1 = {
      id: 'a1',
      answer_text: 'Used Pydantic routers and SQLAlchemy models.',
      created_at: '2026-12-13T12:01:30Z',
    };
    currentSessionState = {
      ...baseSession,
      answered_count: 1,
      current_question: q2,
      turns: [{ ...q1, answer: a1 }, q2],
    };
    deferredA1.resolve(jsonResponse(currentSessionState));

    await screen.findByText('How did you test your PostgreSQL schemas?');
    expect(screen.getAllByText('Question 2 of 3').length).toBeGreaterThanOrEqual(1);

    // Submit Answer 2 via Ctrl+Enter keyboard shortcut
    const q2Textarea = screen.getByLabelText('Your answer for Question 2 of 3');
    fireEvent.change(q2Textarea, { key: undefined, target: { value: 'Ran Alembic migrations and pytest fixtures.' } });
    fireEvent.keyDown(q2Textarea, { key: 'Enter', ctrlKey: true });

    await screen.findByText('What did your 2 release verification scripts check?');
    expect(screen.getAllByText('Question 3 of 3').length).toBeGreaterThanOrEqual(1);

    // Submit Answer 3
    const q3Textarea = screen.getByLabelText('Your answer for Question 3 of 3');
    fireEvent.change(q3Textarea, { target: { value: 'Verified schema head and health endpoint.' } });
    fireEvent.click(screen.getByRole('button', { name: 'Submit final answer' }));

    const feedbackRegion = await screen.findByRole('region', { name: 'Final interview feedback' });
    expect(
      within(feedbackRegion).getByText(
        'Clear separation of Pydantic schemas and PostgreSQL persistence in turn 1.'
      )
    ).toBeInTheDocument();
    expect(
      within(feedbackRegion).getByText('Add specific migration rollback verification checks in turn 2.')
    ).toBeInTheDocument();
    expect(within(feedbackRegion).getByText('Turn 1')).toBeInTheDocument();
    expect(within(feedbackRegion).getByText('Turn 2')).toBeInTheDocument();
  });

  it('restores progress after refresh and handles timeout after answer 1 with safe retry', async () => {
    const { resumeId, revisionId, interviewId, resume, revision } = buildResumeFixtures();
    const q1 = {
      id: '22222222-2222-4222-8222-000000000001',
      turn_number: 1,
      prompt_text: 'Walk me through your FastAPI backends.',
      source_quote: 'Built FastAPI backends and PostgreSQL schemas',
      page: 1,
      model: 'qwen2.5:3b',
      created_at: '2026-12-13T12:01:00Z',
      answer: null as null | { id: string; answer_text: string; created_at: string },
    };
    const q2 = {
      id: '22222222-2222-4222-8222-000000000002',
      turn_number: 2,
      prompt_text: 'How did you maintain 2 release verification scripts?',
      source_quote: 'Maintained 2 release verification scripts',
      page: 2,
      model: 'qwen2.5:3b',
      created_at: '2026-12-13T12:02:00Z',
      answer: null,
    };

    let serverState = {
      id: interviewId,
      resume_id: resumeId,
      resume_revision_id: revisionId,
      revision_number: 1,
      job_title: 'Backend Engineer',
      job_description: null,
      target_role: 'Backend Engineer',
      status: 'in_progress',
      total_questions: 3,
      answered_count: 0,
      current_question: q1 as typeof q1 | null,
      needs_retry: false,
      turns: [q1],
      feedback: null,
      started_at: '2026-12-13T12:01:00Z',
      completed_at: null,
    };

    let answerPostCount = 0;
    let retryPostCount = 0;

    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? 'GET';

        if (url === '/api/resumes' && method === 'GET') {
          return jsonResponse({
            resumes: [
              {
                id: resumeId,
                title: resume.title,
                status: 'confirmed',
                page_count: 2,
                latest_revision_number: 1,
                created_at: resume.created_at,
                updated_at: resume.updated_at,
              },
            ],
          });
        }
        if (url === `/api/resumes/${resumeId}` && method === 'GET') {
          return jsonResponse(resume);
        }
        if (url === `/api/resumes/${resumeId}/revisions/1` && method === 'GET') {
          return jsonResponse(revision);
        }
        if (url === `/api/interviews?resume_id=${resumeId}` && method === 'GET') {
          return jsonResponse({ interviews: [serverState] });
        }
        if (url === `/api/interviews/${interviewId}` && method === 'GET') {
          return jsonResponse(serverState);
        }
        if (url === `/api/interviews/${interviewId}/answers` && method === 'POST') {
          answerPostCount += 1;
          const parsed = JSON.parse(String(init?.body)) as { answer_text: string };
          // Server saves Answer 1, then Ollama times out generating Q2.
          const savedQ1 = {
            ...q1,
            answer: {
              id: 'ans-1',
              answer_text: parsed.answer_text,
              created_at: '2026-12-13T12:01:30Z',
            },
          };
          serverState = {
            ...serverState,
            answered_count: 1,
            current_question: null,
            needs_retry: true,
            turns: [savedQ1],
          };
          return jsonResponse(
            { detail: 'Local Ollama request timed out before returning a question.' },
            504
          );
        }
        if (url === `/api/interviews/${interviewId}/retry` && method === 'POST') {
          retryPostCount += 1;
          serverState = {
            ...serverState,
            answered_count: 1,
            current_question: q2,
            needs_retry: false,
            turns: [...serverState.turns, q2],
          };
          return jsonResponse(serverState);
        }
        throw new Error(`Unexpected fetch: ${method} ${url}`);
      })
    );

    // 1. Initial mount restores Q1
    const firstRender = render(<App practiceModeEnabled={true} />);
    await screen.findByText('Walk me through your FastAPI backends.');

    // Submit Answer 1 -> Ollama times out (504) after saving Answer 1
    const textarea = screen.getByLabelText('Your answer for Question 1 of 3');
    fireEvent.change(textarea, { target: { value: 'Saved answer before Ollama timeout' } });
    fireEvent.click(screen.getByRole('button', { name: 'Submit answer' }));

    await screen.findByRole('button', { name: 'Retry Question 2' });
    expect(screen.getByText('Saved answer before Ollama timeout')).toBeInTheDocument();
    expect(answerPostCount).toBe(1);

    // 2. Simulate full browser refresh: unmount and render fresh App
    firstRender.unmount();
    render(<App practiceModeEnabled={true} />);

    // Refresh restores saved Answer 1 + retry button without losing progress
    await screen.findByRole('button', { name: 'Retry Question 2' });
    expect(screen.getByText('Saved answer before Ollama timeout')).toBeInTheDocument();

    // Retry Question 2 -> advances to Q2 once without saving Answer 1 twice
    const retryBtn = screen.getByRole('button', { name: 'Retry Question 2' });
    fireEvent.click(retryBtn);
    fireEvent.click(retryBtn);

    await screen.findByText('How did you maintain 2 release verification scripts?');
    expect(retryPostCount).toBe(1);
    expect(answerPostCount).toBe(1);
    expect(screen.getByText('Saved answer before Ollama timeout')).toBeInTheDocument();
  });

  it('provides an accessible Skip intro button when reduced motion is disabled', async () => {
    const originalMatchMedia = window.matchMedia;
    Object.defineProperty(window, 'matchMedia', {
      writable: true,
      value: vi.fn().mockImplementation((query: string) => ({
        matches: false,
        media: query,
        onchange: null,
        addListener: vi.fn(),
        removeListener: vi.fn(),
        addEventListener: vi.fn(),
        removeEventListener: vi.fn(),
        dispatchEvent: vi.fn(),
      })),
    });

    try {
      render(<App practiceModeEnabled={false} />);
      const skipButton = screen.getByRole('button', { name: 'Skip intro' });
      expect(skipButton).toBeInTheDocument();

      fireEvent.click(skipButton);
      expect(
        await screen.findByRole('heading', { name: /Every Hire,\s*Faster and Better/i })
      ).toBeInTheDocument();
    } finally {
      Object.defineProperty(window, 'matchMedia', {
        writable: true,
        value: originalMatchMedia,
      });
    }
  });
});
