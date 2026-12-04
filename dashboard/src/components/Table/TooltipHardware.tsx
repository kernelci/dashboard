import { useMemo, type JSX } from 'react';
import { useIntl } from 'react-intl';

import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/Tooltip';
import { TouchDetails } from '@/components/Tooltip/TouchDetails';

import { sanitizeTableValue } from '@/components/Table/tableUtils';

const tooltipStartIdx = 1;

const TooltipHardware = ({
  hardwares,
}: {
  hardwares: string[] | undefined;
}): JSX.Element => {
  const shouldHaveTooltip = hardwares && hardwares.length > 1;

  const hardwaresTooltip = useMemo(() => {
    return shouldHaveTooltip
      ? hardwares.slice(tooltipStartIdx).map(hardware => (
          <div key={hardware} className="text-center">
            <span>{hardware}</span>
            <br />
          </div>
        ))
      : '-';
  }, [hardwares, shouldHaveTooltip]);

  const hardwareTrigger = sanitizeTableValue(hardwares?.[0], false);
  const { formatMessage } = useIntl();

  if (!shouldHaveTooltip) {
    return <span>{hardwareTrigger}</span>;
  }

  return (
    <TouchDetails
      label={<span>{hardwareTrigger}</span>}
      details={hardwaresTooltip}
      buttonLabel={formatMessage({ id: 'globalTable.showHardwareNames' })}
    >
      <Tooltip>
        <TooltipTrigger>{hardwareTrigger}</TooltipTrigger>
        <TooltipContent>{hardwaresTooltip}</TooltipContent>
      </Tooltip>
    </TouchDetails>
  );
};

export default TooltipHardware;
