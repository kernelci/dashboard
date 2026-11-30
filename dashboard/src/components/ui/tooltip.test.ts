import { describe, expect, it, vi } from 'vitest';

import { cancelsAncestorActivation, prefersHoverPointer } from './tooltip';

describe('prefersHoverPointer', () => {
  it('asks for hover and a fine pointer', () => {
    const matchMedia = vi.fn(() => ({ matches: true }));

    expect(prefersHoverPointer(matchMedia)).toBe(true);
    expect(matchMedia).toHaveBeenCalledWith(
      '(hover: hover) and (pointer: fine)',
    );
  });

  it('uses a popover when that query does not match', () => {
    expect(prefersHoverPointer(() => ({ matches: false }))).toBe(false);
  });

  it('keeps the hover tooltip when matchMedia is unavailable', () => {
    expect(prefersHoverPointer(undefined)).toBe(true);
  });
});

describe('cancelsAncestorActivation', () => {
  type Box = { contains: (node: Box) => boolean };

  it('cancels a click whose link sits outside the trigger', () => {
    const trigger: Box = { contains: () => false };
    const link: Box = { contains: () => false };
    expect(cancelsAncestorActivation(link, trigger)).toBe(true);
  });

  it('keeps a click when the trigger is the link or button', () => {
    const link: Box = { contains: () => true };
    expect(cancelsAncestorActivation(link, link)).toBe(false);
  });

  it('keeps a click on a child of the trigger control', () => {
    const child: Box = { contains: () => false };
    const button: Box = { contains: node => node === child };
    expect(cancelsAncestorActivation(button, button)).toBe(false);
    expect(cancelsAncestorActivation(child, button)).toBe(false);
  });
});
