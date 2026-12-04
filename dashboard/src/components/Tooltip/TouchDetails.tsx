import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  type JSX,
  type MouseEvent,
  type ReactNode,
} from 'react';
import { createPortal } from 'react-dom';
import { MdOutlineMoreHoriz } from 'react-icons/md';
import { useIntl } from 'react-intl';

import { Button } from '@/components/ui/button';
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from '@/components/ui/popover';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/Tooltip';

import { cn } from '@/lib/utils';

const HOVER_FINE_POINTER_QUERY = '(hover: hover) and (pointer: fine)';

// No matchMedia (tests, old browsers) stays on the hover tooltip.
const usePrefersHover = (): boolean => {
  const [prefersHover, setPrefersHover] = useState(() => {
    if (
      typeof window === 'undefined' ||
      typeof window.matchMedia !== 'function'
    ) {
      return true;
    }
    return window.matchMedia(HOVER_FINE_POINTER_QUERY).matches;
  });

  useEffect(() => {
    if (typeof window.matchMedia !== 'function') {
      return;
    }
    const media = window.matchMedia(HOVER_FINE_POINTER_QUERY);
    const onChange = (): void => setPrefersHover(media.matches);
    media.addEventListener('change', onChange);
    return (): void => media.removeEventListener('change', onChange);
  }, []);

  return prefersHover;
};

const stopRowNavigation = (event: MouseEvent<HTMLElement>): void => {
  event.stopPropagation();
};

type ButtonSlot =
  | { kind: 'pending' }
  | { kind: 'inline' }
  | { kind: 'lifted'; host: HTMLElement; top: number; left: number };

// The row link wraps the cell. A button inside that <a> is invalid and browsers
// may reparent it. The spacer keeps the trigger beside the text; the button
// itself is rendered on the anchor's parent. React still bubbles the click
// through this component, so the handler stops it.
const DetailsPopover = ({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}): JSX.Element => {
  const markerRef = useRef<HTMLSpanElement>(null);
  const [slot, setSlot] = useState<ButtonSlot>({ kind: 'pending' });

  useLayoutEffect(() => {
    const marker = markerRef.current;
    if (!marker) {
      return;
    }
    const anchor = marker.closest('a');
    if (!anchor) {
      setSlot({ kind: 'inline' });
      return;
    }
    const parent = anchor.parentElement;
    if (!parent) {
      return;
    }
    if (getComputedStyle(parent).position === 'static') {
      parent.classList.add('relative');
    }

    const place = (): void => {
      const parentBox = parent.getBoundingClientRect();
      const markerBox = marker.getBoundingClientRect();
      const top = Math.round(markerBox.top - parentBox.top - parent.clientTop);
      const left = Math.round(
        markerBox.left - parentBox.left - parent.clientLeft,
      );
      setSlot(current =>
        current.kind === 'lifted' &&
        current.host === parent &&
        current.top === top &&
        current.left === left
          ? current
          : { kind: 'lifted', host: parent, top, left },
      );
    };

    place();
    if (typeof ResizeObserver !== 'function') {
      return;
    }
    const observer = new ResizeObserver(place);
    observer.observe(marker);
    observer.observe(parent);
    window.addEventListener('resize', place);
    return (): void => {
      observer.disconnect();
      window.removeEventListener('resize', place);
    };
  }, []);

  const trigger = (
    <Popover>
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          type="button"
          className="h-[20px] w-[20px] p-[2px] align-middle"
          aria-label={label}
        >
          <MdOutlineMoreHoriz className="size-4" />
        </Button>
      </PopoverTrigger>
      <PopoverContent
        side="top"
        align="start"
        className="w-auto max-w-[min(24rem,var(--radix-popover-content-available-width))] px-3 py-1.5 text-sm break-all"
        onOpenAutoFocus={event => event.preventDefault()}
      >
        {children}
      </PopoverContent>
    </Popover>
  );

  switch (slot.kind) {
    case 'pending':
    case 'lifted':
      return (
        <>
          <span
            ref={markerRef}
            className="ml-2 inline-block h-[20px] w-[20px] shrink-0"
          />
          {slot.kind === 'lifted' &&
            createPortal(
              <span
                className="absolute z-10"
                style={{ top: slot.top, left: slot.left }}
                onClick={stopRowNavigation}
              >
                {trigger}
              </span>,
              slot.host,
            )}
        </>
      );
    case 'inline':
      return (
        <span className="ml-2 inline-flex" onClick={stopRowNavigation}>
          {trigger}
        </span>
      );
    default: {
      const unreachable: never = slot;
      return unreachable;
    }
  }
};

export const TouchDetails = ({
  label,
  details,
  buttonLabel,
  className,
  children,
}: {
  label: ReactNode;
  details?: ReactNode;
  buttonLabel: string;
  className?: string;
  children: JSX.Element;
}): JSX.Element => {
  const prefersHover = usePrefersHover();

  if (
    prefersHover ||
    details === undefined ||
    details === null ||
    details === ''
  ) {
    return children;
  }

  return (
    <span className={cn('inline-flex min-w-0 items-center', className)}>
      {label}
      <DetailsPopover label={buttonLabel}>{details}</DetailsPopover>
    </span>
  );
};

export const RepositoryDetails = ({
  name,
  url,
}: {
  name: string;
  url?: string;
}): JSX.Element => {
  const { formatMessage } = useIntl();
  if (!url) {
    return <span>{name}</span>;
  }

  const link = (
    <a href={url} target="_blank" rel="noreferrer">
      {url}
    </a>
  );

  return (
    <TouchDetails
      label={<span>{name}</span>}
      details={link}
      buttonLabel={formatMessage({ id: 'globalTable.showRepositoryUrl' })}
    >
      <Tooltip>
        <TooltipTrigger>{name}</TooltipTrigger>
        <TooltipContent>{link}</TooltipContent>
      </Tooltip>
    </TouchDetails>
  );
};
