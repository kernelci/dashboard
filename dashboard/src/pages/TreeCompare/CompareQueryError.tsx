import type { JSX, ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';

import UnexpectedError from '@/components/UnexpectedError/UnexpectedError';

import { getCompareMissing } from './compareMissing';

const Missing = ({
  resource,
  children,
}: {
  resource: 'tree' | 'branch' | 'commit';
  children: ReactNode;
}): JSX.Element => (
  <div
    className="flex flex-col items-center gap-2 px-4 py-8 text-center"
    data-test-id="compare-missing"
    role="status"
  >
    <p className="text-weak-gray text-lg">404</p>
    <h2 className="text-dim-black text-2xl font-bold">
      <FormattedMessage id={`treeDetails.missing.${resource}`} />
    </h2>
    <p className="max-w-2xl text-sm break-all">{children}</p>
  </div>
);

export const CompareQueryError = ({
  error,
  treeName,
  branch,
  origin,
  baseHash,
  compareHash,
}: {
  error: Error | null;
  treeName: string;
  branch: string;
  origin: string;
  baseHash: string;
  compareHash: string;
}): JSX.Element => {
  const missing = getCompareMissing(error);
  if (!missing) {
    return <UnexpectedError />;
  }

  const values = { tree: treeName, branch, origin };

  if (missing.side) {
    return (
      <Missing resource={missing.resource}>
        <FormattedMessage
          id={
            missing.side === 'base'
              ? 'treeCompare.missing.base'
              : 'treeCompare.missing.compare'
          }
          values={{
            ...values,
            hash: missing.side === 'base' ? baseHash : compareHash,
          }}
        />
      </Missing>
    );
  }

  return (
    <Missing resource={missing.resource}>
      <FormattedMessage
        id={`treeDetails.missing.${missing.resource}.description`}
        values={{ ...values, hash: '' }}
      />
    </Missing>
  );
};
