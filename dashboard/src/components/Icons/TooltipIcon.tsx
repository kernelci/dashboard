import type { JSX } from 'react';

import { LiaQuestionCircle } from 'react-icons/lia';
import { FormattedMessage, useIntl } from 'react-intl';

import { formattedBreakLineValue, type MessagesKey } from '@/locales/messages';

import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/Tooltip';
import { cn } from '@/lib/utils';

export const TooltipIcon = ({
  triggerClassName,
  iconClassName,
  contentClassName,
  tooltipId,
  tooltipValues,
  labelId,
  icon,
}: {
  triggerClassName?: string;
  iconClassName?: string;
  contentClassName?: string;
  tooltipId: MessagesKey;
  tooltipValues?: Record<string, unknown>;
  labelId?: MessagesKey;
  icon?: JSX.Element;
}): JSX.Element => {
  const { formatMessage } = useIntl();

  return (
    <Tooltip>
      <TooltipTrigger
        className={triggerClassName}
        aria-label={labelId ? formatMessage({ id: labelId }) : undefined}
      >
        {icon ?? <LiaQuestionCircle className={iconClassName} />}
      </TooltipTrigger>
      <TooltipContent className={cn('whitespace-pre-line', contentClassName)}>
        <FormattedMessage
          id={tooltipId}
          values={{ ...formattedBreakLineValue, ...tooltipValues }}
        />
      </TooltipContent>
    </Tooltip>
  );
};
