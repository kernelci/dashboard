// @vitest-environment happy-dom
import { act, type JSX, type ReactNode } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { IntlProvider } from 'react-intl';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { TooltipProvider } from '@/components/Tooltip/Tooltip';
import { messages } from '@/locales/messages';
import { LOCALES } from '@/locales/constants';

import IssueSection from './IssueSection';

vi.mock('@tanstack/react-router', () => ({
  Link: ({ children }: { children: ReactNode }): JSX.Element => (
    <a>{children}</a>
  ),
}));

const roots: Root[] = [];

afterEach(async () => {
  await act(async () => {
    roots.forEach(root => root.unmount());
  });
  roots.length = 0;
  document.body.replaceChildren();
});

async function render(node: ReactNode): Promise<HTMLDivElement> {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  roots.push(root);
  await act(async () => {
    root.render(
      <IntlProvider messages={messages[LOCALES.EN_US]} locale={LOCALES.EN_US}>
        <TooltipProvider>{node}</TooltipProvider>
      </IntlProvider>,
    );
  });
  return container;
}

describe('IssueSection', () => {
  it('shows that no issues were found when the list is empty', async () => {
    const container = await render(<IssueSection data={[]} status="success" />);

    expect(container.textContent).toContain(
      'No issues found for this tree/branch/commit',
    );
  });
});
