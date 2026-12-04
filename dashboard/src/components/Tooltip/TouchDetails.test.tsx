// @vitest-environment happy-dom
import { act, type ReactNode } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { afterEach, describe, expect, it } from 'vitest';

import { TouchDetails } from './TouchDetails';

class PointerQuery extends EventTarget implements MediaQueryList {
  matches: boolean;
  media: string;
  onchange: ((this: MediaQueryList, ev: MediaQueryListEvent) => void) | null =
    null;

  constructor(matches: boolean, media: string) {
    super();
    this.matches = matches;
    this.media = media;
  }

  addListener(
    _callback: ((this: MediaQueryList, ev: MediaQueryListEvent) => void) | null,
  ): void {}

  removeListener(
    _callback: ((this: MediaQueryList, ev: MediaQueryListEvent) => void) | null,
  ): void {}
}

const roots: Root[] = [];

afterEach(async () => {
  await act(async () => {
    roots.forEach(root => root.unmount());
  });
  roots.length = 0;
  document.body.replaceChildren();
});

function setFinePointer(fine: boolean): void {
  window.matchMedia = (query: string): MediaQueryList =>
    new PointerQuery(fine, query);
}

async function render(node: ReactNode): Promise<HTMLDivElement> {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  roots.push(root);
  await act(async () => {
    root.render(node);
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

describe('TouchDetails', () => {
  it('keeps the touch button outside the row link', async () => {
    setFinePointer(false);
    let navigations = 0;
    const container = await render(
      <a
        href="/tree"
        onClick={event => {
          event.preventDefault();
          navigations += 1;
        }}
      >
        <TouchDetails
          label={<span>mainline</span>}
          details="abc123"
          buttonLabel="Show commit hash"
        >
          <span>hover text</span>
        </TouchDetails>
      </a>,
    );

    const anchor = requiredElement(container.querySelector('a'));
    const button = requiredElement(container.querySelector('button'));
    expect(anchor.contains(button)).toBe(false);
    expect(button.getAttribute('aria-label')).toBe('Show commit hash');

    await act(async () => {
      button.click();
    });
    expect(navigations).toBe(0);

    const label = requiredElement(
      Array.from(container.querySelectorAll('span')).find(
        span => span.textContent === 'mainline',
      ) ?? null,
    );
    await act(async () => {
      label.click();
    });
    expect(navigations).toBe(1);
  });

  it('leaves the button in place when there is no row link', async () => {
    setFinePointer(false);
    const container = await render(
      <TouchDetails
        label={<span>mainline</span>}
        details="abc123"
        buttonLabel="Show commit hash"
      >
        <span>hover text</span>
      </TouchDetails>,
    );

    const button = requiredElement(container.querySelector('button'));
    expect(button.closest('a')).toBeNull();
    expect(container.textContent).toContain('mainline');
  });

  it('keeps the hover tooltip and skips the button on a fine pointer', async () => {
    setFinePointer(true);
    const container = await render(
      <a href="/tree">
        <TouchDetails
          label={<span>mainline</span>}
          details="abc123"
          buttonLabel="Show commit hash"
        >
          <span>hover text</span>
        </TouchDetails>
      </a>,
    );

    expect(container.querySelector('button')).toBeNull();
    expect(container.textContent).toContain('hover text');
  });

  it('keeps the hover tooltip when matchMedia is unavailable', async () => {
    Object.defineProperty(window, 'matchMedia', {
      configurable: true,
      value: undefined,
    });
    const container = await render(
      <TouchDetails
        label={<span>mainline</span>}
        details="abc123"
        buttonLabel="Show commit hash"
      >
        <span>hover text</span>
      </TouchDetails>,
    );

    expect(container.querySelector('button')).toBeNull();
    expect(container.textContent).toContain('hover text');
  });
});
