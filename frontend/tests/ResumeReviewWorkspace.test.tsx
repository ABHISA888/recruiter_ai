import React from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import App from '../src/App';
import { isLocalPracticeMode } from '../src/utils/practiceMode';

interface Deferred<T> {
  promise: Promise<T>;
  resolve: (value: T) => void;
  reject: (reason?: unknown) => void;
}

function createDeferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  });
}

describe('Public demo isolation and save-before-confirm behavior', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('disables local practice mode on public hostnames and makes zero network requests', async () => {
    expect(isLocalPracticeMode('recruiter-ai-blue.vercel.app')).toBe(false);
    expect(isLocalPracticeMode('localhost')).toBe(true);
    expect(isLocalPracticeMode('127.0.0.1')).toBe(true);

    const fetchSpy = vi.fn();
    vi.stubGlobal('fetch', fetchSpy);

    render(<App practiceModeEnabled={false} />);
    await screen.findByRole('heading', { name: /Every Hire,\s*Faster and Better/i });

    expect(screen.queryByRole('button', { name: 'Upload my resume' })).not.toBeInTheDocument();

    const trySampleButtons = screen.getAllByRole('button', { name: 'Try a sample' });
    fireEvent.click(trySampleButtons[0]);
    expect(screen.getByRole('dialog', { name: 'Interactive Screening Sample' })).toBeInTheDocument();
    fireEvent.keyDown(window, { key: 'Escape' });

    const aboutButtons = screen.getAllByRole('button', { name: 'About demo mode' });
    fireEvent.click(aboutButtons[0]);
    expect(screen.getByRole('dialog', { name: /About Demo Mode/i })).toBeInTheDocument();

    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it('waits for a delayed page save before calling POST /confirm and uses credentials include', async () => {
    const resumeId = '11111111-1111-4111-8111-111111111111';
    const deferredPatch = createDeferred<Response>();
    let patchCount = 0;
    let confirmCount = 0;
    let hasSession = false;
    let hasUploaded = false;

    const initialResume = {
      id: resumeId,
      title: 'Synthetic Two-Page Resume',
      status: 'draft',
      page_count: 2,
      warnings: [],
      pages: [
        {
          page_number: 1,
          extracted_text: 'Page 1 original',
          draft_text: 'Page 1 original',
          is_blank: false,
          is_modified: false,
        },
        {
          page_number: 2,
          extracted_text: 'Built 2 internal tools',
          draft_text: 'Built 2 internal tools',
          is_blank: false,
          is_modified: false,
        },
      ],
      latest_revision_number: null,
      revisions: [],
      created_at: '2026-12-12T00:00:00Z',
      updated_at: '2026-12-12T00:00:00Z',
    };

    const confirmedRevision = {
      id: '22222222-2222-4222-8222-222222222222',
      revision_number: 1,
      reviewed_text: 'Page 1 original\n\nBuilt 5 distributed tools',
      review_notes: null,
      pages: [
        { page_number: 1, text: 'Page 1 original' },
        { page_number: 2, text: 'Built 5 distributed tools' },
      ],
      created_at: '2026-12-12T00:01:00Z',
    };

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      expect(init?.credentials).toBe('include');
      const url = String(input);
      const method = init?.method ?? 'GET';

      if (url === '/api/resumes' && method === 'GET') {
        if (!hasSession) {
          return jsonResponse({ detail: 'Session required' }, 401);
        }
        return jsonResponse({
          resumes: hasUploaded
            ? [
                {
                  id: resumeId,
                  title: initialResume.title,
                  status: confirmCount > 0 ? 'confirmed' : 'draft',
                  page_count: 2,
                  latest_revision_number: confirmCount > 0 ? 1 : null,
                  created_at: initialResume.created_at,
                  updated_at: initialResume.updated_at,
                },
              ]
            : [],
        });
      }
      if (url === '/api/sessions' && method === 'POST') {
        hasSession = true;
        return jsonResponse({ session_active: true }, 201);
      }
      if (url === '/api/resumes' && method === 'POST') {
        hasSession = true;
        hasUploaded = true;
        return jsonResponse(initialResume, 201);
      }
      if (url === `/api/resumes/${resumeId}/pages/2` && method === 'PATCH') {
        patchCount += 1;
        return deferredPatch.promise;
      }
      if (url === `/api/resumes/${resumeId}/confirm` && method === 'POST') {
        confirmCount += 1;
        return jsonResponse({
          resume_id: resumeId,
          status: 'confirmed',
          created_new_revision: true,
          revision: confirmedRevision,
        });
      }
      if (url === `/api/resumes/${resumeId}/revisions/1` && method === 'GET') {
        return jsonResponse(confirmedRevision);
      }
      if (url === `/api/resumes/${resumeId}` && method === 'GET') {
        return jsonResponse({
          ...initialResume,
          status: 'confirmed',
          latest_revision_number: 1,
          revisions: [confirmedRevision],
          pages: [
            initialResume.pages[0],
            {
              ...initialResume.pages[1],
              draft_text: 'Built 5 distributed tools',
              is_modified: true,
            },
          ],
        });
      }
      throw new Error(`Unexpected fetch: ${method} ${url}`);
    });

    vi.stubGlobal('fetch', fetchMock);

    render(<App practiceModeEnabled={true} />);
    await screen.findByRole('heading', { name: /Every Hire,\s*Faster and Better/i });

    const uploadEntryButtons = screen.getAllByRole('button', { name: 'Upload my resume' });
    fireEvent.click(uploadEntryButtons[0]);

    const syntheticBtn = await screen.findByRole('button', {
      name: 'Use synthetic two-page PDF',
    });
    fireEvent.click(syntheticBtn);

    const page2Textarea = await screen.findByLabelText('Page 2 draft text');
    fireEvent.change(page2Textarea, { target: { value: 'Built 5 distributed tools' } });

    // Start a delayed PATCH save on page 2, then click Confirm immediately before it resolves.
    fireEvent.click(screen.getByRole('button', { name: 'Save page 2' }));
    await waitFor(() => expect(patchCount).toBe(1));

    fireEvent.click(screen.getByRole('button', { name: 'Confirm reviewed resume' }));
    expect(confirmCount).toBe(0);

    deferredPatch.resolve(
      jsonResponse({
        resume_id: resumeId,
        status: 'draft',
        page: {
          page_number: 2,
          extracted_text: 'Built 2 internal tools',
          draft_text: 'Built 5 distributed tools',
          is_blank: false,
          is_modified: true,
        },
      })
    );

    const revHeading = await screen.findByRole('heading', { name: 'Confirmed Revision #1' });
    expect(revHeading).toBeInTheDocument();
    expect(confirmCount).toBe(1);
    const revPanel = screen.getByLabelText('Confirmed revision 1');
    expect(within(revPanel).getByText('Built 5 distributed tools')).toBeInTheDocument();
    expect(localStorage.length).toBe(0);
    expect(
      screen.getByText(/current resume API has no field for persisting job descriptions/i)
    ).toBeInTheDocument();
  });

  it('preserves edits, shows retry, and never shows stale confirmed revision when page save fails', async () => {
    const resumeId = '33333333-3333-4333-8333-333333333333';
    let patchShouldFail = true;
    let confirmCalls = 0;

    const rev1 = {
      id: '44444444-4444-4444-8444-444444444444',
      revision_number: 1,
      reviewed_text: 'Page 1 v1\n\nPage 2 v1',
      review_notes: null,
      pages: [
        { page_number: 1, text: 'Page 1 v1' },
        { page_number: 2, text: 'Page 2 v1' },
      ],
      created_at: '2026-12-12T00:00:00Z',
    };
    const rev2 = {
      id: '55555555-5555-4555-8555-555555555555',
      revision_number: 2,
      reviewed_text: 'Page 1 v1\n\nPage 2 corrected after retry',
      review_notes: null,
      pages: [
        { page_number: 1, text: 'Page 1 v1' },
        { page_number: 2, text: 'Page 2 corrected after retry' },
      ],
      created_at: '2026-12-12T00:02:00Z',
    };

    const restoredResume = {
      id: resumeId,
      title: 'Restored Resume',
      status: 'confirmed',
      page_count: 2,
      warnings: [],
      pages: [
        {
          page_number: 1,
          extracted_text: 'Page 1 v1',
          draft_text: 'Page 1 v1',
          is_blank: false,
          is_modified: false,
        },
        {
          page_number: 2,
          extracted_text: 'Page 2 v1',
          draft_text: 'Page 2 v1',
          is_blank: false,
          is_modified: false,
        },
      ],
      latest_revision_number: 1,
      revisions: [rev1],
      created_at: '2026-12-12T00:00:00Z',
      updated_at: '2026-12-12T00:00:00Z',
    };

    let currentLatestRevision = 1;

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      const method = init?.method ?? 'GET';

      if (url === '/api/resumes' && method === 'GET') {
        return jsonResponse({
          resumes: [
            {
              id: resumeId,
              title: 'Restored Resume',
              status: 'confirmed',
              page_count: 2,
              latest_revision_number: currentLatestRevision,
              created_at: '2026-12-12T00:00:00Z',
              updated_at: '2026-12-12T00:00:00Z',
            },
          ],
        });
      }
      if (url === `/api/resumes/${resumeId}` && method === 'GET') {
        return jsonResponse({
          ...restoredResume,
          latest_revision_number: currentLatestRevision,
          revisions: currentLatestRevision === 2 ? [rev1, rev2] : [rev1],
        });
      }
      if (url === `/api/resumes/${resumeId}/revisions/1` && method === 'GET') {
        return jsonResponse(rev1);
      }
      if (url === `/api/resumes/${resumeId}/revisions/2` && method === 'GET') {
        return jsonResponse(rev2);
      }
      if (url === `/api/resumes/${resumeId}/pages/2` && method === 'PATCH') {
        if (patchShouldFail) {
          return jsonResponse({ detail: 'Temporary database write timeout' }, 503);
        }
        return jsonResponse({
          resume_id: resumeId,
          status: 'draft',
          page: {
            page_number: 2,
            extracted_text: 'Page 2 v1',
            draft_text: 'Page 2 corrected after retry',
            is_blank: false,
            is_modified: true,
          },
        });
      }
      if (url === `/api/resumes/${resumeId}/confirm` && method === 'POST') {
        confirmCalls += 1;
        currentLatestRevision = 2;
        return jsonResponse({
          resume_id: resumeId,
          status: 'confirmed',
          created_new_revision: true,
          revision: rev2,
        });
      }
      if (url === `/api/resumes/${resumeId}` && method === 'DELETE') {
        return new Response(null, { status: 204 });
      }
      throw new Error(`Unexpected fetch: ${method} ${url}`);
    });

    vi.stubGlobal('fetch', fetchMock);

    render(<App practiceModeEnabled={true} />);

    // Automatically restores the session's resume and revision #1 on load.
    await screen.findByRole('heading', { name: 'Confirmed Revision #1' });

    const page2Textarea = screen.getByLabelText('Page 2 draft text') as HTMLTextAreaElement;
    fireEvent.change(page2Textarea, { target: { value: 'Page 2 corrected after retry' } });

    // Confirm while PATCH fails: must not call POST /confirm, must keep edits, must hide stale revision.
    fireEvent.click(screen.getByRole('button', { name: /Confirm reviewed resume/i }));

    await screen.findByText(/Cannot confirm yet: Page 2 failed to save/i);
    expect(confirmCalls).toBe(0);
    expect(page2Textarea.value).toBe('Page 2 corrected after retry');
    expect(screen.queryByRole('heading', { name: 'Confirmed Revision #1' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Retry page 2' })).toBeInTheDocument();

    // Retry page 2 save, then confirm successfully as Revision #2.
    patchShouldFail = false;
    fireEvent.click(screen.getByRole('button', { name: 'Retry page 2' }));
    await waitFor(() =>
      expect(screen.queryByRole('button', { name: 'Retry page 2' })).not.toBeInTheDocument()
    );

    fireEvent.click(screen.getByRole('button', { name: /Confirm reviewed resume/i }));
    await screen.findByRole('heading', { name: 'Confirmed Revision #2' });
    expect(confirmCalls).toBe(1);

    // Delete flow explains cascade deletion before calling DELETE.
    fireEvent.click(screen.getByRole('button', { name: 'Delete resume' }));
    const deleteDialog = screen.getByRole('region', { name: 'Confirm resume deletion' });
    expect(
      within(deleteDialog).getByText(/linked interview history/i)
    ).toBeInTheDocument();
  });
});
