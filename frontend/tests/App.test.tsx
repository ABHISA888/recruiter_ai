import React from 'react';
import { describe, expect, it } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import App from '../src/App';

async function renderLandingPage() {
  render(<App />);
  return screen.findByRole('heading', { name: /Every Hire,\s*Faster and Better/i });
}

describe('RecruiterAI landing page flows', () => {
  it('opens the synthetic sample dialog from Try a sample and dismisses it with Escape while restoring focus', async () => {
    const heroHeadline = await renderLandingPage();
    expect(heroHeadline).toBeInTheDocument();

    const trySampleButtons = screen.getAllByRole('button', { name: 'Try a sample' });
    const heroTrySample = trySampleButtons[trySampleButtons.length - 2];
    heroTrySample.focus();
    expect(heroTrySample).toHaveFocus();

    fireEvent.click(heroTrySample);

    const dialog = screen.getByRole('dialog', { name: 'Interactive Screening Sample' });
    expect(dialog).toBeInTheDocument();
    expect(
      within(dialog).getByText(/Synthetic Sample • Simulated Preview/i)
    ).toBeInTheDocument();
    expect(within(dialog).getByRole('button', { name: 'Replay sample' })).toBeInTheDocument();

    fireEvent.keyDown(window, { key: 'Escape' });

    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(heroTrySample).toHaveFocus();
  });

  it('opens About demo mode without collecting personal data and closes via Back to showcase', async () => {
    await renderLandingPage();

    const aboutButtons = screen.getAllByRole('button', { name: 'About demo mode' });
    const navAboutButton = aboutButtons[0];
    navAboutButton.focus();
    fireEvent.click(navAboutButton);

    const dialog = screen.getByRole('dialog', { name: /About Demo Mode/i });
    expect(dialog).toBeInTheDocument();
    expect(
      within(dialog).getByText(/No personal details or bookings are collected here/i)
    ).toBeInTheDocument();

    fireEvent.click(within(dialog).getByRole('button', { name: 'Back to showcase' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(navAboutButton).toHaveFocus();
  });

  it('toggles FAQ items with aria-expanded', async () => {
    await renderLandingPage();

    const faqButton = screen.getByRole('button', { name: /How does AI screening work\?/i });
    expect(faqButton).toHaveAttribute('aria-expanded', 'false');

    fireEvent.click(faqButton);
    expect(faqButton).toHaveAttribute('aria-expanded', 'true');
    expect(
      screen.getByText(/Our AI uses advanced Large Language Models/i)
    ).toBeInTheDocument();
  });
});
