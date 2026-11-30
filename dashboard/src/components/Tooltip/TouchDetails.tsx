import type { JSX, ReactNode } from 'react';
import { MdOutlineMoreHoriz } from 'react-icons/md';
import { useIntl } from 'react-intl';

import { Button } from '@/components/ui/button';
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from '@/components/ui/popover';
import { usePrefersHover } from '@/components/ui/tooltip';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/Tooltip';

import { cn } from '@/lib/utils';

const DetailsPopover = ({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}): JSX.Element => (
  <span
    className="contents"
    onClick={event => {
      event.preventDefault();
      event.stopPropagation();
    }}
  >
    <Popover>
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          type="button"
          className="ml-2 h-[20px] w-[20px] p-[2px] align-middle"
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
  </span>
);

// Hover keeps `children`. Touch shows `label` and puts `details` on the button,
// so a tap on the text still follows the row link.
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
  const link = url ? (
    <a href={url} target="_blank" rel="noreferrer">
      {url}
    </a>
  ) : undefined;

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
