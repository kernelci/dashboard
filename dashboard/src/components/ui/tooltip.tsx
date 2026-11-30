import * as React from 'react';
import * as PopoverPrimitive from '@radix-ui/react-popover';
import * as TooltipPrimitive from '@radix-ui/react-tooltip';
import type { TooltipProps } from '@radix-ui/react-tooltip';

import { cn } from '@/lib/utils';

const HOVER_FINE_POINTER_QUERY = '(hover: hover) and (pointer: fine)';

const tooltipContentClassName =
  'animate-in fade-in-0 zoom-in-95 data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=closed]:zoom-out-95 data-[side=bottom]:slide-in-from-top-2 data-[side=left]:slide-in-from-right-2 data-[side=right]:slide-in-from-left-2 data-[side=top]:slide-in-from-bottom-2 z-50 overflow-hidden rounded-md border border-slate-200 bg-white px-3 py-1.5 text-sm text-slate-950 shadow-md dark:border-slate-800 dark:bg-slate-950 dark:text-slate-50';

// A span inside a link should show the hint. A trigger that is itself a link or
// button still activates that control.
export const cancelsAncestorActivation = <T,>(
  activator: T | null,
  trigger: (T & { contains: (node: T) => boolean }) | null,
): boolean => {
  if (activator === null || trigger === null) {
    return true;
  }
  return activator !== trigger && !trigger.contains(activator);
};

const keepAncestorActivation = (event: React.MouseEvent<HTMLElement>): void => {
  const target = event.target;
  if (!(target instanceof Element)) {
    return;
  }
  const activator = target.closest('a, button');
  const trigger = event.currentTarget.querySelector('[data-state]');
  if (!cancelsAncestorActivation(activator, trigger)) {
    return;
  }
  event.preventDefault();
  event.stopPropagation();
};

// Missing matchMedia (tests, old browsers) stays on the hover tooltip.
export const prefersHoverPointer = (
  matchMedia: ((query: string) => { matches: boolean }) | undefined,
): boolean => {
  if (matchMedia === undefined) {
    return true;
  }
  return matchMedia(HOVER_FINE_POINTER_QUERY).matches;
};

const TouchTooltipContext = React.createContext(false);

export const usePrefersHover = (): boolean => {
  const [prefersHover, setPrefersHover] = React.useState(() =>
    prefersHoverPointer(
      typeof window === 'undefined' || typeof window.matchMedia !== 'function'
        ? undefined
        : query => window.matchMedia(query),
    ),
  );

  React.useEffect(() => {
    if (typeof window.matchMedia !== 'function') {
      return;
    }
    const media = window.matchMedia(HOVER_FINE_POINTER_QUERY);
    const onChange = (): void => setPrefersHover(media.matches);
    media.addEventListener('change', onChange);
    return () => media.removeEventListener('change', onChange);
  }, []);

  return prefersHover;
};

const TooltipProvider = TooltipPrimitive.Provider;

// Touch has no hover, so those pointers get a popover that toggles on tap.
// ponytail: when the trigger itself is a link or button, that click still runs.
const Tooltip = ({
  delayDuration = 100,
  disableHoverableContent,
  open,
  defaultOpen,
  onOpenChange,
  children,
}: TooltipProps) => {
  const prefersHover = usePrefersHover();

  if (!prefersHover) {
    return (
      <TouchTooltipContext.Provider value={true}>
        <PopoverPrimitive.Root
          modal={false}
          open={open}
          defaultOpen={defaultOpen}
          onOpenChange={onOpenChange}
        >
          {children}
        </PopoverPrimitive.Root>
      </TouchTooltipContext.Provider>
    );
  }

  return (
    <TouchTooltipContext.Provider value={false}>
      <TooltipPrimitive.Root
        delayDuration={delayDuration}
        disableHoverableContent={disableHoverableContent}
        open={open}
        defaultOpen={defaultOpen}
        onOpenChange={onOpenChange}
      >
        {children}
      </TooltipPrimitive.Root>
    </TouchTooltipContext.Provider>
  );
};

const TooltipTrigger = React.forwardRef<
  React.ElementRef<typeof TooltipPrimitive.Trigger>,
  React.ComponentPropsWithoutRef<typeof TooltipPrimitive.Trigger>
>((props, ref) => {
  const touch = React.useContext(TouchTooltipContext);
  if (touch) {
    return (
      <span className="contents" onClick={keepAncestorActivation}>
        <PopoverPrimitive.Trigger ref={ref} {...props} />
      </span>
    );
  }
  return <TooltipPrimitive.Trigger ref={ref} {...props} />;
});
TooltipTrigger.displayName = TooltipPrimitive.Trigger.displayName;

const TooltipContent = React.forwardRef<
  React.ElementRef<typeof TooltipPrimitive.Content>,
  React.ComponentPropsWithoutRef<typeof TooltipPrimitive.Content>
>(({ className, sideOffset = 4, side = 'top', ...props }, ref) => {
  const touch = React.useContext(TouchTooltipContext);
  const contentClassName = cn(tooltipContentClassName, className);

  if (touch) {
    return (
      <PopoverPrimitive.Portal>
        <PopoverPrimitive.Content
          ref={ref}
          side={side}
          sideOffset={sideOffset}
          collisionPadding={8}
          className={contentClassName}
          {...props}
          role="tooltip"
          onOpenAutoFocus={event => event.preventDefault()}
          style={{
            ...props.style,
            maxWidth:
              'min(24rem, var(--radix-popover-content-available-width))',
          }}
        />
      </PopoverPrimitive.Portal>
    );
  }

  return (
    <TooltipPrimitive.Content
      ref={ref}
      side={side}
      sideOffset={sideOffset}
      className={contentClassName}
      {...props}
    />
  );
});
TooltipContent.displayName = TooltipPrimitive.Content.displayName;

export { Tooltip, TooltipTrigger, TooltipContent, TooltipProvider };
