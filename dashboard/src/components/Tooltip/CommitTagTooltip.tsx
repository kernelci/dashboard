import type { JSX } from 'react';
import { useIntl } from 'react-intl';

import CopyButton from '@/components/Button/CopyButton';

import { Tooltip, TooltipTrigger, TooltipContent } from './Tooltip';
import { TouchDetails } from './TouchDetails';

export interface gitValues {
  commitTags?: string[];
  commitHash?: string;
  commitName?: string;
}

export const gitCommitValueSelector = ({
  commitTags,
  commitHash,
  commitName,
}: gitValues): { content: string; hover: string } => {
  let content;
  let hover;
  if (commitTags && commitTags.length > 0) {
    content = commitTags[0];
    hover = commitHash ?? commitName ?? '';
  } else {
    content = commitHash ?? commitName ?? '';
    hover = commitName ?? '';
  }
  return { content, hover };
};

interface ICommitTagTooltip {
  commitName?: string;
  commitHash?: string;
  commitTags?: string[];
  copyButton?: boolean;
}

export const CommitTagTooltip = ({
  commitName,
  commitHash,
  commitTags,
  copyButton = false,
}: ICommitTagTooltip): JSX.Element => {
  const { content, hover } = gitCommitValueSelector({
    commitTags: commitTags,
    commitHash: commitHash,
    commitName: commitName,
  });
  const { formatMessage } = useIntl();
  const tooltip = (
    <Tooltip>
      <TooltipTrigger asChild>
        <span>{content}</span>
      </TooltipTrigger>
      <TooltipContent>{hover}</TooltipContent>
    </Tooltip>
  );

  return (
    <div className="inline-flex items-center">
      <TouchDetails
        label={<span>{content}</span>}
        details={hover === content ? undefined : hover}
        buttonLabel={formatMessage({
          id:
            hover === commitHash
              ? 'globalTable.showCommitHash'
              : 'globalTable.showCommitName',
        })}
      >
        {tooltip}
      </TouchDetails>
      {copyButton && <CopyButton value={content} />}
    </div>
  );
};
