// @vitest-environment happy-dom
import { act, type ReactNode } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { IntlProvider } from 'react-intl';
import { afterEach, describe, expect, it } from 'vitest';

import { TooltipProvider } from '@/components/Tooltip';
import { LOCALES } from '@/locales/constants';
import { messages } from '@/locales/messages';

import TooltipDateTime from './TooltipDateTime';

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
      <IntlProvider locale={LOCALES.EN_US} messages={messages[LOCALES.EN_US]}>
        <TooltipProvider delayDuration={0}>{node}</TooltipProvider>
      </IntlProvider>,
    );
  });
  return container;
}

function requiredElement<T extends Element>(value: T | null): T {
  expect(value).not.toBeNull();
  if (value === null) {
    throw new Error('missing element');
  }
  return value;
}

describe('TooltipDateTime', () => {
  it('uses the row link as the only tab stop and opens the exact time', async () => {
    const container = await render(
      <a href="/tree">
        <TooltipDateTime dateTime="2026-12-14T12:05:53Z" showRelative />
      </a>,
    );

    const link = requiredElement(container.querySelector('a'));
    const date = requiredElement(container.querySelector('[data-state]'));
    expect(date.getAttribute('tabindex')).toBeNull();

    await act(async () => {
      link.focus();
    });
    expect(document.querySelector('[role="tooltip"]')?.textContent).toContain(
      '12/14/2026',
    );

    await act(async () => {
      link.blur();
    });
    expect(document.querySelector('[role="tooltip"]')).toBeNull();
  });

  it('keeps a tab stop on the date when it is not inside a link', async () => {
    const container = await render(
      <TooltipDateTime dateTime="2026-12-14T12:05:53Z" showRelative />,
    );

    const date = requiredElement(container.querySelector('[tabindex="0"]'));
    if (!(date instanceof HTMLElement)) {
      throw new Error('date is not focusable');
    }
    await act(async () => {
      date.focus();
    });
    expect(document.querySelector('[role="tooltip"]')?.textContent).toContain(
      '12/14/2026',
    );
  });
});
