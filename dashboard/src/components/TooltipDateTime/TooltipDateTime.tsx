import { format, formatDistanceToNow, isValid } from 'date-fns';

import { FormattedMessage, useIntl } from 'react-intl';

import { useLayoutEffect, useRef, useState, type JSX } from 'react';

import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/Tooltip';
import { TouchDetails } from '@/components/Tooltip/TouchDetails';
import { getDateOffset } from '@/utils/utils';

type TooltipDateTimeProps = {
  dateTime: string | Date;
  dateFormat?: string;
  timeFormat?: string;
  lineBreak?: boolean;
  showLabelTime?: boolean;
  showLabelTZ?: boolean;
  showTooltip?: boolean;
  showRelative?: boolean;
  message?: string;
};

const getTooltipDateTimeParts = ({
  dateTime,
  dateFormat,
  timeFormat,
}: Pick<TooltipDateTimeProps, 'dateTime' | 'dateFormat' | 'timeFormat'>): {
  date: string;
  time: string;
  tz: string;
  relative: string;
} | null => {
  const dateObj = typeof dateTime === 'string' ? new Date(dateTime) : dateTime;
  if (!isValid(dateObj)) {
    return null;
  }

  return {
    date: dateFormat
      ? format(dateObj, dateFormat)
      : dateObj.toLocaleDateString(),
    time: timeFormat
      ? format(dateObj, timeFormat)
      : dateObj.toLocaleTimeString(),
    tz: getDateOffset(dateObj),
    relative: formatDistanceToNow(dateObj),
  };
};

const TooltipDateTime = ({
  dateTime,
  dateFormat,
  timeFormat,
  lineBreak = true,
  showLabelTime,
  showLabelTZ = false,
  showTooltip = true,
  showRelative = false,
  message,
}: TooltipDateTimeProps): JSX.Element => {
  const { formatMessage } = useIntl();
  const rootRef = useRef<HTMLElement | null>(null);
  const [inLink, setInLink] = useState(false);
  const [linkFocused, setLinkFocused] = useState(false);
  const parts = getTooltipDateTimeParts({ dateTime, dateFormat, timeFormat });
  const tooltipAddsDetail = showRelative || !showLabelTime || !showLabelTZ;

  useLayoutEffect(() => {
    const link = rootRef.current?.closest('a') ?? null;
    setInLink(link !== null);
    if (!link || !showTooltip || !tooltipAddsDetail) {
      setLinkFocused(false);
      return;
    }
    const sync = (): void => setLinkFocused(document.activeElement === link);
    sync();
    link.addEventListener('focus', sync);
    link.addEventListener('blur', sync);
    return (): void => {
      link.removeEventListener('focus', sync);
      link.removeEventListener('blur', sync);
    };
  }, [dateTime, showTooltip, tooltipAddsDetail]);

  if (!parts) {
    return <div>-</div>;
  }

  const { date, time, tz, relative } = parts;
  const setRoot = (node: HTMLElement | null): void => {
    rootRef.current = node;
  };
  const label = showRelative ? (
    <div
      ref={setRoot}
      className="text-start focus-visible:outline-2 focus-visible:outline-offset-2"
    >
      {message && <span className="pl-2">{message}</span>}
      <FormattedMessage id="global.timeAgo" values={{ time: relative }} />
    </div>
  ) : (
    <span
      ref={setRoot}
      className="text-center focus-visible:outline-2 focus-visible:outline-offset-2"
    >
      {date} {showLabelTime ? time : ''} {showLabelTZ ? tz : ''}
    </span>
  );
  const details = (
    <div className="text-center">
      {date}
      {lineBreak ? <br /> : ' '}
      {time} {tz}
    </div>
  );
  const tooltip = (
    <Tooltip open={linkFocused ? true : undefined}>
      <TooltipTrigger
        asChild
        tabIndex={showTooltip && tooltipAddsDetail && !inLink ? 0 : undefined}
      >
        {label}
      </TooltipTrigger>
      {showTooltip && <TooltipContent>{details}</TooltipContent>}
    </Tooltip>
  );
  if (!showTooltip || !tooltipAddsDetail) {
    return tooltip;
  }

  return (
    <TouchDetails
      label={label}
      details={details}
      buttonLabel={formatMessage({ id: 'globalTable.showDate' })}
    >
      {tooltip}
    </TouchDetails>
  );
};

export default TooltipDateTime;
